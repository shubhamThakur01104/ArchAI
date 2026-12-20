"""Conservative door swing envelope checks matching architectural_symbols."""
from math import isfinite
from archai.layout.opening_geometry import intersection


def swing_bounds(opening):
    """Return conservative rectangular envelopes for each swinging leaf."""
    if opening['kind'] != 'door': return []
    w=float(opening['width_ft']); t=float(opening['wall_thickness'])
    x,z=opening['origin']; rot=opening['rotation']; swing=opening.get('swing',1); style=opening.get('style','single')
    if not all(map(isfinite,(w,t,x,z))) or min(w,t)<=0 or rot not in (0,90) or swing not in (-1,1) or style not in ('single','double','sliding'):
        raise ValueError('Invalid door geometry')
    if style=='sliding': return []
    j=min(.08,w/10); r=(w-2*j)/(2 if style=='double' else 1); y=t if swing==1 else 0
    intervals=[(j,j+r)]
    if style=='double': intervals.append((w-j-r,w-j))
    result=[]
    for a,b in intervals:
        c,d=sorted((y,y+swing*r))
        result.append((x+a,z+c,x+b,z+d) if rot==0 else (x-d,z+a,x-c,z+b))
    return result


def detect_collisions(walls_data, furniture=()):
    """Return potential collisions; use cut walls and placed furniture records.

    Bounding boxes deliberately overestimate quarter-circle swept areas.
    Touching edges alone are not reported as collisions.
    """
    doors=[(o['id'],swing_bounds(o)) for o in walls_data.get('openings',[]) if o['kind']=='door']
    obstacles=[('wall',w['id'],w['bounds']) for w in walls_data['walls']]+[('furniture',f['id'],f['bounds']) for f in furniture]
    hits=[]
    for i,(oid,boxes) in enumerate(doors):
        for kind,rid,b in obstacles:
            if any(intersection(a,b) for a in boxes): hits.append(dict(door_id=oid,obstacle_type=kind,obstacle_id=rid))
        for other,other_boxes in doors[:i]:
            if any(intersection(a,b) for a in boxes for b in other_boxes): hits.append(dict(door_id=oid,obstacle_type='door',obstacle_id=other))
    return hits
