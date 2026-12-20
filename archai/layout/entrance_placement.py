"""Place a road-facing entrance on original wall geometry (feet)."""
from math import isfinite
from archai.layout.opening_geometry import cut_openings, intersection


def place_entrance(rooms, walls_data, entrance_room, road_side, plot_width, plot_length, *, width_ft=3.5, end_clearance_ft=0.5, existing_openings=()):
    """Require a straight unobstructed approach to the selected plot edge.

    Returns one opening specification; no grading or accessibility certification.
    """
    if road_side not in ('north','south','east','west'):
        raise ValueError('Invalid road side')
    if not all(isfinite(v) and v>0 for v in (plot_width,plot_length,width_ft,end_clearance_ft)):
        raise ValueError('Invalid dimensions')
    rects={r['id']:(r['x'],r['z'],r['x']+r['width'],r['z']+r['length']) for r in rooms}
    if entrance_room not in rects or len(rects)!=len(rooms): raise ValueError('Invalid entrance room')
    a,b,A,B=rects[entrance_room]; existing=list(existing_openings)
    occupied=cut_openings(walls_data,existing)['openings']; candidates=[]
    vertical=road_side in ('east','west'); axis=int(vertical); eps=1e-7
    for wall in walls_data['walls']:
        if wall['kind']!='exterior' or wall['room_ids']!=[entrance_room]: continue
        x,z,X,Z=wall['bounds']; t=wall['thickness_ft']
        if vertical:
            if abs(X-x-t)>eps or abs(Z-z-t)<eps: continue
            if road_side=='west' and abs(X-a)>eps or road_side=='east' and abs(x-A)>eps: continue
            start,end,lo,hi=z,Z,b,B
            probe=(0,z,x,Z) if road_side=='west' else (X,z,plot_width,Z)
        else:
            if abs(Z-z-t)>eps or abs(X-x-t)<eps: continue
            if road_side=='south' and abs(Z-b)>eps or road_side=='north' and abs(z-B)>eps: continue
            start,end,lo,hi=x,X,a,A
            probe=(x,0,X,z) if road_side=='south' else (x,Z,X,plot_length)
        if not (0<=x<X<=plot_width and 0<=z<Z<=plot_length): continue
        intervals=[(max(start,lo)+end_clearance_ft,min(end,hi)-end_clearance_ft)]
        blockers=[q['bounds'] for q in walls_data['walls'] if q['id']!=wall['id']]+list(rects.values())
        blocked=[(p[axis],p[axis+2]) for p in blockers if intersection(probe,p)]
        for o in occupied:
            p=o['bounds']; c=end_clearance_ft; expanded=(p[0]-c,p[1]-c,p[2]+c,p[3]+c)
            if intersection(wall['bounds'],expanded): blocked.append((expanded[axis],expanded[axis+2]))
        for u,v in blocked:
            intervals=[piece for l,h in intervals for piece in ((l,min(h,u)),(max(l,v),h)) if piece[1]-piece[0]>=width_ft-eps]
        for l,h in intervals:
            if h-l>=width_ft-eps: candidates.append((h-l,wall['id'],(l+h-width_ft)/2-start))
    if not candidates: raise ValueError('No unobstructed road-facing entrance span')
    _,wid,offset=sorted(candidates,key=lambda p:(-p[0],p[1],p[2]))[0]
    spec=dict(id='main_entrance',wall_id=wid,kind='door',offset_ft=offset,width_ft=width_ft,style='single',swing=1 if road_side in ('south','east') else -1,room_id=entrance_room,side=road_side)
    cut_openings(walls_data,existing+[spec])
    return spec
