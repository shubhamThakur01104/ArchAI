"""Place one window per requested room on a verified exposed wall, in feet."""
from math import isfinite
from archai.layout.opening_geometry import cut_openings, intersection

EPS=1e-7

def place_windows(rooms, walls_data, requests, *, existing_openings=(), end_clearance_ft=0.5, separation_ft=0.5, exterior_clearance_ft=1.0, blocked_sides=()):
    """Requests map room IDs to widths in feet. Return new opening specs only.

    Uses original uncut walls. Exterior clearance is a geometric screening
    distance, not a regulatory setback or ventilation certification.
    """
    if not all(isfinite(v) and v>0 for v in (end_clearance_ft,separation_ft,exterior_clearance_ft)):
        raise ValueError('Invalid clearances')
    blocked_sides=set(blocked_sides)
    if blocked_sides-{'north','south','east','west'}: raise ValueError('Unknown blocked facade')
    rects={str(r['id']):(float(r['x']),float(r['z']),float(r['x'])+float(r['width']),float(r['z'])+float(r['length'])) for r in rooms}
    if len(rects)!=len(rooms) or any(not all(map(isfinite,b)) or b[2]<=b[0] or b[3]<=b[1] for b in rects.values()): raise ValueError('Invalid rooms')
    existing=list(existing_openings); specs=[]
    occupied=cut_openings(walls_data,existing)['openings']
    for rid,width in sorted(requests.items()):
        width=float(width)
        if rid not in rects or not isfinite(width) or width<=0: raise ValueError('Invalid window request')
        a,b,A,B=rects[rid]; candidates=[]
        for wall in walls_data['walls']:
            if wall['kind']!='exterior' or wall['room_ids']!=[rid]: continue
            x,z,X,Z=wall['bounds']; t=wall['thickness_ft']; c=exterior_clearance_ft
            sides=[]
            if abs(X-x-t)<EPS and abs(Z-z-t)>EPS:
                if abs(X-a)<EPS: sides.append((z,Z,b,B,(x-c,z,x,Z),'west'))
                if abs(x-A)<EPS: sides.append((z,Z,b,B,(X,z,X+c,Z),'east'))
            if abs(Z-z-t)<EPS and abs(X-x-t)>EPS:
                if abs(Z-b)<EPS: sides.append((x,X,a,A,(x,z-c,X,z),'south'))
                if abs(z-B)<EPS: sides.append((x,X,a,A,(x,Z,X,Z+c),'north'))
            for start,end,lo,hi,probe,side in sides:
                if side in blocked_sides: continue
                vertical=side in ('west','east'); axis=1 if vertical else 0
                intervals=[(max(start,lo)+end_clearance_ft,min(end,hi)-end_clearance_ft)]
                blockers=[q['bounds'] for q in walls_data['walls'] if q['id']!=wall['id']]+list(rects.values())
                blocked=[(p[axis],p[axis+2]) for p in blockers if intersection(probe,p)]
                for o in occupied:
                    p=o['bounds']; expanded=(p[0]-separation_ft,p[1]-separation_ft,p[2]+separation_ft,p[3]+separation_ft)
                    if intersection(wall['bounds'],expanded): blocked.append((expanded[axis],expanded[axis+2]))
                for u,v in blocked:
                    intervals=[piece for l,h in intervals for piece in ((l,min(h,u)),(max(l,v),h)) if piece[1]-piece[0]>=width-EPS]
                for l,h in intervals:
                    if h-l>=width-EPS: candidates.append((h-l,wall['id'],(l+h-width)/2-start,side))
        if not candidates: raise ValueError(f'No exposed window span for {rid}')
        # A geometrically promising span may still fail the full-thickness
        # cut check. Try other exposed spans before reporting failure.
        failures=[]
        for _,wid,offset,side in sorted(candidates,key=lambda p:(-p[0],p[1],p[2])):
            spec=dict(id=f'window_{rid}',wall_id=wid,kind='window',offset_ft=offset,width_ft=width,style='fixed',room_id=rid,side=side)
            try:
                cut=cut_openings(walls_data,existing+specs+[spec])
            except ValueError as exc:
                failures.append(str(exc))
                continue
            specs.append(spec)
            occupied=cut['openings']
            break
        else:
            raise ValueError(f'No physically valid window for {rid}: '+ '; '.join(dict.fromkeys(failures)))
    return specs
