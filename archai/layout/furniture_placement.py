"""CP-SAT furniture placement over discrete architectural candidates."""
from math import isfinite, floor
from ortools.sat.python import cp_model
from time import monotonic
from archai.layout.opening_geometry import intersection
from archai.layout.door_collision import swing_polygons, overlaps
from shapely.geometry import box

KINDS = {'bed', 'sofa', 'table', 'wardrobe', 'counter', 'toilet', 'basin', 'shower', 'kitchen_counter', 'fridge'}

def place_furniture(rooms, requests, *, openings=(), clearance_ft=0.5, grid_ft=0.5, placement_bias=0, passage_ft=2.5, circulation_grid_ft=.25):
    """Return symbol arguments and unplaced IDs; reserve conservative door zones.

    Requests contain id, room_id, kind, width, length. Sanitary fixtures support four orientations.
    CP-SAT selects positions jointly per room; independent circulation checks
    reject disconnected candidates. Search is bounded, not exhaustive.
    """
    if not all(isfinite(v) and v>0 for v in (clearance_ft,grid_ft)):
        raise ValueError('Invalid spacing')
    rects={r['id']:(r['x'],r['z'],r['x']+r['width'],r['z']+r['length']) for r in rooms}
    if len(rects)!=len(rooms) or any(not all(map(isfinite,b)) or b[2]<=b[0] or b[3]<=b[1] for b in rects.values()):
        raise ValueError('Invalid rooms')
    reserved=[]
    swept=[]
    for o in openings:
        if o['kind'] != 'door':
            continue
        x,z,X,Z=o['bounds']
        # Keep the doorway approach clear on both sides, and reserve the
        # actual conservative swing envelope only on the swinging side.
        d=o['width_ft']
        # Bounds-only callers lack swing metadata; reserve both sides.
        if not all(k in o for k in ('rotation','origin','wall_thickness')):
            reserved.append((x-d-clearance_ft,z-d-clearance_ft,X+d+clearance_ft,Z+d+clearance_ft))
            continue
        if o['rotation']==90:
            reserved.append((x-d,z-clearance_ft,X+d,Z+clearance_ft))
        else:
            reserved.append((x-clearance_ft,z-d,X+clearance_ft,Z+d))
        swept.extend(p.buffer(clearance_ft, join_style=2) for p in swing_polygons(o))
    from archai.layout.circulation_analysis import analyze_circulation
    placed=[]; unplaced=[]; seen=set(); groups={}
    for f in requests:
        rid=f['room_id']; w,l=float(f['width']),float(f['length'])
        if f['id'] in seen or rid not in rects or f['kind'] not in KINDS or not all(isfinite(v) and v>0 for v in (w,l)):
            raise ValueError('Invalid furniture request')
        seen.add(f['id']); groups.setdefault(rid, []).append(f)
    statuses={}
    for rid, items in groups.items():
        a,b,A,B=rects[rid]
        model=cp_model.CpModel()
        choices=[]; xs_intervals=[]; zs_intervals=[]; penalties=[]
        access_zones=[]
        # Integer interval coordinates conservatively enclose the actual
        # candidate rectangles plus the required inter-object clearance.
        scale=10000
        from math import ceil
        for f in items:
            w,l=float(f['width']),float(f['length'])
            options=[]; coordinates=[]
            for rot,u,v in (((0,w,l),(90,l,w),(180,w,l),(270,l,w)) if f['kind'] in ('toilet','basin','shower') else ((0,w,l),(90,l,w))):
                nx=floor((A-a-u-2*clearance_ft)/grid_ft+1e-9)
                nz=floor((B-b-v-2*clearance_ft)/grid_ft+1e-9)
                if nx<0 or nz<0: continue
                xs=sorted({a+clearance_ft+i*grid_ft for i in range(nx+1)} | {A-u-clearance_ft})
                zs=sorted({b+clearance_ft+j*grid_ft for j in range(nz+1)} | {B-v-clearance_ft})
                for x in xs:
                    for z in zs:
                        bounds=(x,z,x+u,z+v)
                        if any(intersection(bounds,p) for p in reserved): continue
                        if any(overlaps(box(*bounds),p) for p in swept): continue
                        if len(options)>=20000:
                            raise ValueError('Furniture candidate limit exceeded')
                        # Conceptual front-use zones, not statutory minima.
                        # Local -z is the use side, matching the procedural toilet tank at +z.
                        depth={'toilet':2.0,'basin':1.5,'shower':2.0}.get(f['kind'])
                        access=None
                        if depth is not None:
                            access={0:(x,z-depth,x+u,z),90:(x+u,z,x+u+depth,z+v),180:(x,z+v,x+u,z+v+depth),270:(x-depth,z,x,z+v)}[rot]
                            if access[0]<a-1e-8 or access[1]<b-1e-8 or access[2]>A+1e-8 or access[3]>B+1e-8: continue
                        # Match the independent circulation check's standing
                        # footprint before solving, rather than rejecting many
                        # otherwise identical candidates after optimization.
                        standing=None
                        if access is not None:
                            half=passage_ft/2
                            tx,tz={0:(x+u/2,z-half),90:(x+u+half,z+v/2),
                                   180:(x+u/2,z+v+half),270:(x-half,z+v/2)}[rot]
                            standing=(tx-half,tz-half,tx+half,tz+half)
                            if standing[0]<a-1e-8 or standing[1]<b-1e-8 or standing[2]>A+1e-8 or standing[3]>B+1e-8:
                                continue
                        p=model.new_bool_var('candidate')
                        access_zones.append((f['id'],p,bounds,access,standing))
                        x0=floor((x-a)*scale+1e-7); x1=ceil((x+u+clearance_ft-a)*scale-1e-7)
                        z0=floor((z-b)*scale+1e-7); z1=ceil((z+v+clearance_ft-b)*scale-1e-7)
                        coordinates.append((p,x0,z0,x1,z1))
                        # Link candidate selection to one rectangle per item below.
                        gap=min(x-a,z-b,A-x-u,B-z-v)
                        # Adapt the wall-furniture relationship from Infinigen
                        # home.py (BSD-3-Clause, Princeton University), without
                        # importing its Blender constraint runtime. Prefer the
                        # back edge of sanitary fixtures near a wall, rather
                        # than rewarding any arbitrary edge equally.
                        if f['kind'] in ('toilet','basin'):
                            back_gap={0:B-z-v,90:x-a,180:z-b,270:A-x-u}[rot]
                            cost=max(0,round(back_gap*100))
                        else:
                            cost=max(0,round(gap*100))
                        penalties.append(cost*p)
                        options.append((p,dict(id=f['id'],room_id=rid,bounds=bounds,
                            symbol=dict(origin={0:(x,z),90:(x+u,z),180:(x+u,z+v),270:(x,z+v)}[rot],width=w,length=l,rotation=rot,kind=f['kind']))))
            missing=model.new_bool_var('missing')
            model.add_exactly_one([p for p,_ in options]+[missing])
            choices.append((f['id'],options,missing))
            if coordinates:
                # One optional rectangle per item, not one per grid position.
                # ExactlyOne above makes these weighted sums exact coordinates.
                present=missing.Not()
                for axis,intervals in ((1,xs_intervals),(2,zs_intervals)):
                    starts=[c[axis] for c in coordinates]
                    ends=[c[axis+2] for c in coordinates]
                    start=model.new_int_var(0,max(starts),'start')
                    end=model.new_int_var(0,max(ends),'end')
                    size=model.new_int_var(0,max(e-v for v,e in zip(starts,ends)),'size')
                    model.add(start==sum(c[axis]*c[0] for c in coordinates))
                    model.add(end==sum(c[axis+2]*c[0] for c in coordinates))
                    model.add(size==end-start)
                    intervals.append(model.new_optional_interval_var(start,size,end,present,'item_axis'))
        model.add_no_overlap_2d(xs_intervals,zs_intervals)
        # Use zones may share free floor but cannot contain another fixture.
        if any(zone is not None for _,_,_,zone,_ in access_zones):
            for i,(fid,p,bounds,zone,standing) in enumerate(access_zones):
                for other,q,other_bounds,other_zone,other_standing in access_zones[:i]:
                    if fid==other: continue
                    if ((zone is not None and intersection(zone,other_bounds))
                        or (other_zone is not None and intersection(other_zone,bounds))
                        or (standing is not None and intersection(standing,other_bounds))
                        or (other_standing is not None and intersection(other_standing,bounds))):
                        model.add_bool_or([p.Not(),q.Not()])
        # Completeness dominates the sum of all wall-alignment preferences.
        weight=1+sum(max(0,round(max(A-a,B-b)*100)) for _ in items)
        model.minimize(weight*sum(m for _,_,m in choices)+sum(penalties))
        room=next(r for r in rooms if r['id']==rid)
        doors=[dict(o) for o in openings if o['kind']=='door' and
               ((abs(o['bounds'][2]-a)<1e-8 or abs(o['bounds'][0]-A)<1e-8)
                and min(o['bounds'][3],B)-max(o['bounds'][1],b)>0
                or (abs(o['bounds'][3]-b)<1e-8 or abs(o['bounds'][1]-B)<1e-8)
                and min(o['bounds'][2],A)-max(o['bounds'][0],a)>0)]
        deadline=monotonic()+5
        accepted=None; fallback=None
        for _ in range(12):
            remaining=deadline-monotonic()
            if remaining<=0: break
            solver=cp_model.CpSolver()
            solver.parameters.max_time_in_seconds=remaining
            solver.parameters.num_search_workers=1
            status=solver.solve(model)
            statuses[rid]=solver.status_name(status)
            if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE): break
            selected=[]; missing_ids=[]; literals=[]
            for fid,options,m in choices:
                if solver.value(m):
                    missing_ids.append(fid); literals.append(m)
                else:
                    p,item=next((p,item) for p,item in options if solver.value(p))
                    selected.append(item); literals.append(p)
            if fallback is None: fallback=(selected,missing_ids)
            # Each portal must be reachable from every other portal within
            # this room, without using adjacent rooms as a bypass.
            valid=True
            if doors:
                local=[dict(o,id='main_entrance' if i==0 else 'portal_'+str(i)) for i,o in enumerate(doors)]
                check=analyze_circulation(dict(rooms=[room],openings=local,furniture=dict(placed=selected)),
                    passage_ft=passage_ft,grid_ft=circulation_grid_ft)
                valid=not check['unreachable_rooms'] and len(check['rooms'][rid]['doorways_with_clear_approach'])==len(local)
                # The analyzer exposes component connectivity for local checks.
                valid=valid and check['rooms'][rid]['all_doorways_connected'] and not check['rooms'][rid]['inaccessible_fixtures']
            if valid:
                if accepted is None or len(missing_ids)<len(accepted[1]):
                    accepted=(selected,missing_ids)
                if not missing_ids or status==cp_model.OPTIMAL:
                    break
            model.add_bool_or([p.Not() for p in literals])
        if accepted is None and fallback is not None:
            statuses[rid]='circulation_unresolved'
        elif accepted is None:
            statuses.setdefault(rid, 'UNKNOWN')
        selected,missing_ids=accepted or fallback or ([],[f['id'] for f in items])
        placed.extend(selected); unplaced.extend(missing_ids)
    return dict(placed=placed,unplaced=unplaced,solver='cp_sat',room_statuses=statuses)
