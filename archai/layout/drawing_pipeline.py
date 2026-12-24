"""Compose the architectural drawing stages from solved clear room rectangles."""
import json
from pathlib import Path
import ezdxf
from archai.layout.wall_generator import generate_walls
from archai.layout.door_placement import place_doors
from archai.layout.entrance_placement import place_entrance
from archai.layout.window_placement import place_windows
from archai.layout.opening_geometry import cut_openings
from archai.layout.door_collision import swing_bounds, swing_polygons, overlaps, detect_collisions
from archai.layout.drawing_quality import evaluate_drawing
from archai.layout.rule_verification import verify_architectural_rules
from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry
from archai.layout.svg_export import export_layout_html, export_layout_svg
from archai.layout.architectural_symbols import draw_door, draw_window
from archai.layout.furniture_assets import render_furniture



def _optimize_joint(rooms, walls, specs, requests, *, max_attempts, passage_ft, grid_ft, reuse=None):
    """CP-SAT door candidate selection with independently validated furniture."""
    from ortools.sat.python import cp_model
    from archai.layout.opening_geometry import intersection
    from archai.layout.furniture_optimizer import optimize_furniture
    from time import monotonic
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
        raise ValueError('max_attempts must be between 1 and 100')
    requests=list(requests)
    specs=[dict(s) for s in specs]
    targets={w['id']:w for w in walls['walls']+walls.get('partitions',[])}
    model=cp_model.CpModel()
    groups=[]; costs=[]; history=[]
    best=None
    def evaluate(candidate):
        nonlocal best
        cut=cut_openings(walls,candidate)
        result=optimize_furniture(rooms,cut,requests,passage_ft=passage_ft,grid_ft=grid_ft)
        history.append(dict(score=result['score'],doors=[dict(s) for s in candidate],solver='cp_sat'))
        if best is None or result['score']<best['score']:
            best=dict(result,specs=[dict(s) for s in candidate])
        return result['score']
    reused = bool(reuse and all(reuse.get(k) == v for k,v in (
        ('rooms', rooms), ('walls', walls), ('specs', specs), ('requests', requests),
        ('passage_ft', passage_ft), ('grid_ft', grid_ft)))
        and reuse.get('optimized') and not any(reuse['optimized']['score']))
    if reused:
        from copy import deepcopy
        best = dict(deepcopy(reuse['optimized']), specs=[dict(s) for s in specs])
        initial = best['score']
        history.append(dict(score=initial, doors=[dict(s) for s in specs], solver='reused_candidate'))
    else:
        initial=evaluate(specs)
    if any(initial):
        # Prioritize doors serving rooms with missing fixtures or failed access.
        missing=set(best['furniture']['unplaced'])
        affected={f['room_id'] for f in requests if f['id'] in missing}
        affected.update(best['circulation']['unreachable_rooms'])
        affected.update(rid for rid, detail in best['circulation'].get('rooms', {}).items()
                        if detail.get('inaccessible_fixtures') or not detail.get('all_doorways_connected', True))
        affected.update(rid for rid,status in best['furniture'].get('room_statuses',{}).items()
                        if status=='circulation_unresolved')
        initial_cut=cut_openings(walls,specs)
        incident=set()
        for o in initial_cut['openings']:
            x,z,X,Z=o['bounds']
            for room in rooms:
                if room['id'] not in affected: continue
                a,b=room['x'],room['z']
                A,B=a+room['width'],b+room['length']
                if ((abs(X-a)<1e-8 or abs(x-A)<1e-8) and min(Z,B)>max(z,b)
                    or (abs(Z-b)<1e-8 or abs(z-B)<1e-8) and min(X,A)>max(x,a)):
                    incident.add(o['id'])
        changed_affected=[]; moved_affected=[]; meaningful_offsets=[]
        for spec in specs:
            x,z,X,Z=targets[spec['wall_id']]['bounds']
            limit=max(X-x,Z-z)-spec['width_ft']-.5
            offsets={spec['offset_ft']}
            swings={spec.get('swing',1)}
            if spec['id']!='main_entrance':
                offsets.update(.5+i*.25 for i in range(max(0,int((limit-.5)*4)+1)))
                if limit>=.5: offsets.add(limit)
                swings.update((-1,1))
            options=[]
            for offset in sorted(offsets):
                for swing,hinge in [(v,h) for v in sorted(swings) for h in (('left','right') if spec['id']!='main_entrance' and spec.get('style','single')=='single' else (spec.get('hinge','left'),))]:
                    candidate=dict(spec,offset_ft=offset,swing=swing,hinge=hinge)
                    try:
                        cut=cut_openings(walls,[candidate])
                    except ValueError:
                        continue
                    if detect_collisions(cut): continue
                    opening=cut['openings'][0]
                    p=model.new_bool_var('door_candidate')
                    options.append((p,candidate,opening['bounds'],swing_polygons(opening)))
                    if spec['id'] in incident:
                        if (offset,swing,hinge)!=(spec['offset_ft'],spec.get('swing',1),spec.get('hinge','left')):
                            changed_affected.append(p)
                        if abs(offset-spec['offset_ft'])>1e-8:
                            moved_affected.append(p)
                            if abs(offset-spec["offset_ft"])>=1.0 or abs(offset-.5)<1e-8 or abs(offset-limit)<1e-8:
                                meaningful_offsets.append(p)
                    inward_penalty=0
                    for room in rooms:
                        if room.get('type','').lower() not in ('bedroom','master_bedroom','kitchen','bathroom','toilet','washroom','attached_bathroom','common_bathroom') and not any(f['room_id']==room['id'] and f['kind'] in ('toilet','basin','shower') for f in requests): continue
                        a,b=room['x'],room['z']; A,B=a+room['width'],b+room['length']
                        x,z,X,Z=opening['bounds']
                        if opening['rotation']==90 and min(Z,B)>max(z,b):
                            if abs(X-a)<1e-8: inward_penalty=100*(swing!= -1)
                            elif abs(x-A)<1e-8: inward_penalty=100*(swing!=1)
                        elif opening['rotation']==0 and min(X,A)>max(x,a):
                            if abs(Z-b)<1e-8: inward_penalty=100*(swing!=1)
                            elif abs(z-B)<1e-8: inward_penalty=100*(swing!= -1)
                    changed=(offset,swing,hinge)!=(spec['offset_ft'],spec.get('swing',1),spec.get('hinge','left'))
                    costs.append((round(abs(offset-spec['offset_ft'])*100)+25*(swing!=spec.get('swing',1))+5*(hinge!=spec.get('hinge','left'))+inward_penalty+100*(changed and spec['id'] not in incident))*p)
            model.add_exactly_one([p for p,*_ in options])
            groups.append(options)
        for i,group in enumerate(groups):
            for other in groups[:i]:
                for p,_,bounds,boxes in group:
                    for q,_,other_bounds,other_boxes in other:
                        if intersection(bounds,other_bounds) or any(overlaps(a,b) for a in boxes for b in other_boxes):
                            model.add_bool_or([p.Not(),q.Not()])
        # First explore a change relevant to the observed failure, rather than
        # spending the entire candidate budget on unrelated cheap changes.
        if changed_affected:
            model.minimize(sum(costs))
            model.add_bool_or(changed_affected)
        else:
            model.minimize(sum(costs))
        # Reserve the first search for a meaningful affected-door offset change.
        if moved_affected:
            move_first = model.new_bool_var('move_first')
            model.add_bool_or(meaningful_offsets or moved_affected).only_enforce_if(move_first)
            model.add_assumption(move_first)
        deadline=monotonic()+30
        for _ in range(max_attempts-1):
            remaining=deadline-monotonic()
            if remaining<=0 or not any(best['score']): break
            solver=cp_model.CpSolver()
            solver.parameters.num_search_workers=1
            solver.parameters.max_time_in_seconds=min(5,remaining)
            status=solver.solve(model)
            if moved_affected:
                model.clear_assumptions()
                moved_affected = []
                if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE):
                    continue
            if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE): break
            chosen=[next(o for o in group if solver.value(o[0])) for group in groups]
            model.add_bool_or([o[0].Not() for o in chosen])
            candidate=[o[1] for o in chosen]
            if candidate==specs: continue
            evaluate(candidate)
            # Avoid spending successive expensive furniture solves on the
            # same affected-door geometry with unrelated door variations.
            relevant=[o[0] for o in chosen if o[1]['id'] in incident]
            if relevant:
                model.add_bool_or([p.Not() for p in relevant])
    # A zero failure score is not a reason to skip swing preferences.
    # Try same-position inward swings, retaining the validated incumbent
    # unless the complete furniture/circulation score remains zero.
    preference_deadline = monotonic() + 10
    preferred_types = {'bedroom','master_bedroom','kitchen','bathroom','toilet',
                       'washroom','attached_bathroom','common_bathroom'}
    if not any(best['score']):
        for opening in cut_openings(walls, best['specs'])['openings']:
            if len(history) >= max_attempts or monotonic() >= preference_deadline:
                break
            if opening['id'] == 'main_entrance' or opening.get('style','single') != 'single':
                continue
            x,z,X,Z = opening['bounds']
            preferred = set()
            for room in rooms:
                if room.get('type','').lower() not in preferred_types and not any(
                    f['room_id']==room['id'] and f['kind'] in ('toilet','basin','shower') for f in requests):
                    continue
                a,b=room['x'],room['z']; A,B=a+room['width'],b+room['length']
                if opening['rotation']==90 and min(Z,B)>max(z,b):
                    if abs(X-a)<1e-8: preferred.add(-1)
                    elif abs(x-A)<1e-8: preferred.add(1)
                elif opening['rotation']==0 and min(X,A)>max(x,a):
                    if abs(Z-b)<1e-8: preferred.add(1)
                    elif abs(z-B)<1e-8: preferred.add(-1)
            if len(preferred)!=1 or opening.get('swing',1) in preferred:
                continue
            swing=next(iter(preferred))
            for hinge in (opening.get('hinge','left'), 'right' if opening.get('hinge','left')=='left' else 'left'):
                if len(history)>=max_attempts or monotonic()>=preference_deadline:
                    break
                trial=[dict(s,swing=swing,hinge=hinge) if s['id']==opening['id'] else dict(s)
                       for s in best['specs']]
                cut=cut_openings(walls,trial)
                if detect_collisions(cut):
                    continue
                result=optimize_furniture(rooms,cut,requests,passage_ft=passage_ft,grid_ft=grid_ft)
                history.append(dict(score=result['score'],doors=trial,solver='inward_preference'))
                if not any(result['score']):
                    best=dict(result,specs=trial)
                    break
    selected=best.pop('specs')
    best.update(attempts=history,improved=best['score']<initial,requires_review=any(best['score']))
    return selected,best


def build_drawing(plot_width, plot_length, rooms, output_dir, *, entrance_room, road_side, connections, window_requests, furniture_requests=(), private_rooms=(), ensuite_owners=None, allowed_bounds=None, max_attempts=12, passage_ft=2.5, grid_ft=.25, site_polygon=None, blocked_window_sides=(), opening_details=None, optimization_reuse=None):
    """Generate a conceptual drawing; report unresolved collisions and furniture.

    The solver supplies room rectangles and explicit access connections.
    No building-code or continuous circulation certification is implied.
    """
    rooms=list(rooms)
    connections=list(connections)
    from archai.homeai.planning_rules import validate_access_graph
    errors=validate_access_graph(rooms,connections,entrance_room,ensuite_owners)
    if errors: raise ValueError('; '.join(errors))
    walls=generate_walls(rooms,plot_width,plot_length,allowed_bounds=allowed_bounds)
    if site_polygon is not None and any(not site_polygon.contains_rectangle(w['bounds']) for w in walls['walls']):
        raise ValueError('Physical wall outside survey buildable region')
    doors=place_doors(walls,connections,entrance_room=entrance_room,room_ids=[r['id'] for r in rooms],private_rooms=private_rooms,ensuite_owners=ensuite_owners)
    entrance=None
    for side in ([road_side] if road_side else ['south','west','east','north']):
        try:
            entrance=place_entrance(rooms,walls,entrance_room,side,plot_width,plot_length,existing_openings=doors)
            break
        except ValueError:
            if road_side: raise
    if entrance is None: raise ValueError('No feasible exterior entrance')
    specs, optimized = _optimize_joint(rooms, walls, doors+[entrance], furniture_requests,
        max_attempts=max_attempts, passage_ft=passage_ft, grid_ft=grid_ft, reuse=optimization_reuse)
    door_optimization = dict(attempts=len(optimized['attempts']),
        remaining_potential_collisions=len(optimized['collisions']), joint=True)
    missing_windows=[]
    for rid,width in sorted(window_requests.items()):
        try:
            specs+=place_windows(rooms,walls,{rid:width},existing_openings=specs,blocked_sides=blocked_window_sides)
        except ValueError as exc:
            missing_windows.append(dict(room_id=rid,error=str(exc)))
    cut=cut_openings(walls,specs)
    # Windows do not change the selected door or furniture geometry.
    optimized['collisions'] = detect_collisions(cut, optimized['furniture']['placed'])
    unresolved = {rid for rid,status in optimized['furniture'].get('room_statuses',{}).items() if status=='circulation_unresolved'}
    unresolved.update(rid for rid, detail in optimized['circulation'].get('rooms', {}).items()
                      if detail.get('inaccessible_fixtures') or not detail.get('all_doorways_connected', True))
    optimized['score'] = (len(set(optimized['circulation']['unreachable_rooms']) | unresolved),
                          len(optimized['collisions']), len(optimized['furniture']['unplaced']))
    optimized['requires_review'] = any(optimized['score'])
    furniture=optimized['furniture']
    symbols=[f['symbol'] for f in furniture['placed']]
    collisions=optimized['collisions']
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    dxf=out/'floorplan.dxf'
    annotation_obstacles=[f['bounds'] for f in furniture['placed']]
    for opening in cut['openings']:
        annotation_obstacles.append(opening['bounds'])
        if opening['kind']=='door':
            annotation_obstacles.extend(swing_bounds(opening))
    if not export_layout_dxf(plot_width,plot_length,rooms,dxf,walls_data=cut,annotation_obstacles=annotation_obstacles,site_polygon=site_polygon):
        raise ValueError('DXF export failed')
    # Existing DXF exporter draws walls and rooms only. Add the same symbols
    # used by the SVG renderer without changing its public interface.
    doc=ezdxf.readfile(dxf); m=doc.modelspace()
    for o in cut['openings']:
        args=dict(origin=o['origin'],width=o['width_ft'],wall_thickness=o['wall_thickness'],rotation=o['rotation'])
        if o['kind']=='door': draw_door(m,**args,kind=o.get('style','single'),swing=o.get('swing',1),hinge=o.get('hinge','left'))
        else: draw_window(m,**args,kind=o.get('style','fixed'))
    furniture_rendering = render_furniture(doc, furniture['placed'])
    doc.saveas(dxf)
    check=verify_dxf_geometry(dxf,rooms)
    if not check['valid']: raise ValueError(f'DXF verification failed: {check}')
    export_layout_svg(plot_width,plot_length,rooms,cut,out/'floorplan.svg',furniture=symbols)
    export_layout_html(plot_width,plot_length,rooms,cut,out/'floorplan.html',furniture=symbols)
    report=dict(rooms=rooms,openings=cut['openings'],furniture=furniture,collisions=collisions,dxf_check=check,conceptual=True,requires_review=bool(collisions or furniture['unplaced']))
    if site_polygon is not None:
        report['survey_plot']=site_polygon.describe()
        report['preview_limitation']='SVG/HTML show bounding rectangle only; DXF shows survey boundary'
    report['door_optimization']=door_optimization
    report['furniture_rendering']=furniture_rendering
    report['missing_windows']=missing_windows
    report['entrance_side']=entrance['side']
    report['circulation']=optimized['circulation']
    report['optimization']={k:optimized[k] for k in ('score','attempts','improved','requires_review')}
    report['quality']=evaluate_drawing(report,plot_width,plot_length,window_required=window_requests)
    report['requires_review']=bool(missing_windows or optimized['requires_review'] or report['quality']['requires_review'])
    report['architectural_rules']=verify_architectural_rules(report,walls,cut,entrance_room=entrance_room,private_rooms=private_rooms,ensuite_owners=ensuite_owners,window_required=window_requests)
    report['requires_review']=bool(report['requires_review'] or report['architectural_rules']['known_violations'])
    from archai.layout.ventilation_analysis import assess_ventilation
    report['ventilation']=assess_ventilation(rooms,cut['openings'],blocked_sides=blocked_window_sides,opening_details=opening_details)
    report['requires_review']=bool(report['requires_review'] or report['ventilation']['requires_review'])
    # Advisory audit of the actual pre/post-cut geometry. Existing hard
    # validation remains authoritative; audit failures request review.
    try:
        from archai.layout.shapely_validation import audit_geometry
        geometry_audit = audit_geometry(
            rooms, cut,
            allowed_bounds=allowed_bounds if allowed_bounds is not None else
                (0, 0, plot_width, plot_length),
            plot_geometry=site_polygon, original_walls=walls)
    except Exception as exc:
        # An unavailable diagnostic must not masquerade as a successful check
        # or prevent an otherwise valid existing drawing from being exported.
        geometry_audit = dict(status="unknown", checks={}, issues=[
            dict(code="audit_execution_error", ids=[], detail=str(exc))],
            advisory=True, construction_approval=False)
    report['geometry_audit'] = geometry_audit
    report['requires_review'] = bool(report['requires_review'] or
        geometry_audit['status'] == 'fail' or geometry_audit['issues'])
    try:
        from archai.layout.furniture_geometry import audit_furniture
        furniture_audit = audit_furniture(rooms, cut, furniture['placed'])
    except Exception as exc:
        furniture_audit = dict(status="unknown", issues=[
            dict(code="furniture_audit_execution_error", ids=[], detail=str(exc))],
            advisory=True, construction_approval=False)
    report['furniture_geometry_audit'] = furniture_audit
    report['requires_review'] = bool(report['requires_review'] or furniture_audit['issues'])
    from ..homeai.candidate_quality import evaluate_spatial_composition
    report['spatial_composition'] = evaluate_spatial_composition(rooms)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
