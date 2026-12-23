"""Compose the architectural drawing stages from solved clear room rectangles."""
import json
from pathlib import Path
import ezdxf
from archai.layout.wall_generator import generate_walls
from archai.layout.door_placement import place_doors
from archai.layout.entrance_placement import place_entrance
from archai.layout.window_placement import place_windows
from archai.layout.opening_geometry import cut_openings
from archai.layout.door_collision import swing_bounds, detect_collisions
from archai.layout.drawing_quality import evaluate_drawing
from archai.layout.rule_verification import verify_architectural_rules
from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry
from archai.layout.svg_export import export_layout_html, export_layout_svg
from archai.layout.architectural_symbols import draw_door, draw_window
from archai.layout.furniture_assets import render_furniture



def _optimize_joint(rooms, walls, specs, requests, *, max_attempts, passage_ft, grid_ft):
    """Bounded coordinate search over doors and furnished circulation.

    Keep the entrance, hosts, widths and room geometry fixed. Every evaluated
    candidate uses the same collision and circulation checks as the final drawing.
    """
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
        raise ValueError('max_attempts must be between 1 and 100')
    from archai.layout.furniture_placement import place_furniture
    from archai.layout.circulation_analysis import analyze_circulation
    specs = [dict(s) for s in specs]
    requests = list(requests)
    targets = {w['id']: w for w in walls['walls'] + walls.get('partitions', [])}
    history = []
    best = None
    seen = set()

    def evaluate(candidate, bias, order):
        nonlocal best
        key = (tuple((s['id'], s['offset_ft'], s.get('swing', 1)) for s in candidate),
               bias, tuple(f['id'] for f in order))
        if key in seen or len(history) >= max_attempts:
            return
        seen.add(key)
        try:
            cut = cut_openings(walls, candidate)
        except ValueError:
            history.append(dict(status='invalid_openings'))
            return
        furniture = place_furniture(rooms, order, openings=cut['openings'], placement_bias=bias)
        circulation = analyze_circulation(dict(rooms=rooms, openings=cut['openings'], furniture=furniture),
                                          passage_ft=passage_ft, grid_ft=grid_ft)
        collisions = detect_collisions(cut, furniture['placed'])
        score = (len(circulation['unreachable_rooms']), len(collisions), len(furniture['unplaced']))
        history.append(dict(score=score, placement_bias=bias, order=[f['id'] for f in order],
                            doors=[dict(s) for s in candidate]))
        if best is None or score < best['score']:
            best = dict(specs=[dict(s) for s in candidate], furniture=furniture,
                        circulation=circulation, collisions=collisions, score=score)

    evaluate(specs, 0, requests)
    if best is None:
        raise ValueError('Initial door geometry invalid')
    # Prioritize doors implicated in collisions and inaccessible rooms.
    # Interleave spatial alternatives and door changes, rather than exhausting
    # the entire budget on one door or one furniture ordering.
    for step in range(1, max_attempts):
        if best['score'] == (0, 0, 0) or len(history) >= max_attempts:
            break
        base = best['specs']
        implicated = {h['door_id'] for h in best['collisions']}
        implicated.update(h['obstacle_id'] for h in best['collisions'] if h['obstacle_type'] == 'door')
        unreachable = set(best['circulation']['unreachable_rooms'])
        for s in base:
            if unreachable.intersection(targets[s['wall_id']].get('room_ids', [])):
                implicated.add(s['id'])
        movable = sorted((i for i,s in enumerate(base) if s['id'] != 'main_entrance'),
                         key=lambda i: (base[i]['id'] not in implicated, i))
        if not movable or step % 3 == 0:
            evaluate(base, step % 8, requests if step % 2 else list(reversed(requests)))
            continue
        k = step - 1 - (step - 1)//3
        i = movable[k % len(movable)]
        original = base[i]
        x,z,X,Z = targets[original['wall_id']]['bounds']
        limit = max(X-x, Z-z) - original['width_ft'] - .5
        if limit < .5:
            continue
        offsets = [.5, limit, (.5+limit)/2, max(.5, original['offset_ft']-.5),
                   min(limit, original['offset_ft']+.5)]
        variant = k // len(movable)
        candidate = list(base)
        candidate[i] = dict(original, offset_ft=offsets[variant % len(offsets)],
                            swing=original.get('swing',1) * (-1 if variant % 2 == 0 else 1))
        evaluate(candidate, step % 8, requests)
    selected = best.pop('specs')
    initial = history[0]['score']
    best.update(attempts=history, improved=best['score'] < initial,
                requires_review=any(best['score']))
    return selected, best


def build_drawing(plot_width, plot_length, rooms, output_dir, *, entrance_room, road_side, connections, window_requests, furniture_requests=(), private_rooms=(), ensuite_owners=None, allowed_bounds=None, max_attempts=12, passage_ft=2.5, grid_ft=.25, site_polygon=None, blocked_window_sides=(), opening_details=None):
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
        max_attempts=max_attempts, passage_ft=passage_ft, grid_ft=grid_ft)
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
    optimized['score'] = (len(optimized['circulation']['unreachable_rooms']),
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
        if o['kind']=='door': draw_door(m,**args,kind=o.get('style','single'),swing=o.get('swing',1))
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
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
