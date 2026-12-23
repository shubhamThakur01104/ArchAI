"""Conservative door swing envelope checks matching architectural_symbols."""
from math import isfinite, sin, cos, pi
from shapely.geometry import Polygon, box
from shapely.affinity import rotate, translate


def swing_bounds(opening):
    """Annotation envelopes derived from the single swept geometry engine."""
    return [p.bounds for p in swing_polygons(opening)]


def swing_polygons(opening):
    """Conservative circumscribed sector approximation, in plan feet."""
    if opening['kind'] != 'door': return []
    w=float(opening['width_ft']); t=float(opening['wall_thickness'])
    x,z=opening['origin']; swing=opening.get('swing',1)
    rot=opening['rotation']; style=opening.get('style','single')
    if not all(map(isfinite,(w,t,x,z))) or min(w,t)<=0 or rot not in (0,90) or swing not in (-1,1) or style not in ('single','double','sliding'):
        raise ValueError('Invalid door geometry')
    if style=='sliding': return []
    j=min(.08,w/10); double=opening.get('style','single')=='double'
    r=(w-2*j)/(2 if double else 1); y=t if swing==1 else 0
    leaves=[(j,0 if swing==1 else -pi/2)]
    if not double and opening.get('hinge','left')=='right': leaves=[(w-j,pi/2 if swing==1 else pi)]
    if double: leaves.append((w-j,pi/2 if swing==1 else pi))
    result=[]
    n=32; step=pi/(2*n)
    for hinge,start in leaves:
        pts=[(hinge,y),(hinge+r*cos(start),y+r*sin(start))]
        for k in range(n):
            angle=start+(k+.5)*step
            radius=r/cos(step/2)
            pts.append((hinge+radius*cos(angle),y+radius*sin(angle)))
        end=start+pi/2
        pts.append((hinge+r*cos(end),y+r*sin(end)))
        result.append(translate(rotate(Polygon(pts),opening['rotation'],origin=(0,0)),xoff=x,yoff=z))
    return result


def overlaps(a,b):
    return a.intersection(b).area>1e-9


def detect_collisions(walls_data, furniture=()):
    """Return potential collisions; use cut walls and placed furniture records.

    Conservative polygon sectors approximate quarter-circle swept areas.
    Touching edges alone are not reported as collisions.
    """
    doors=[(o['id'],swing_polygons(o)) for o in walls_data.get('openings',[]) if o['kind']=='door']
    obstacles=[('wall',w['id'],w['bounds']) for w in walls_data['walls']]+[('furniture',f['id'],f['bounds']) for f in furniture]
    hits=[]
    for i,(oid,boxes) in enumerate(doors):
        for kind,rid,b in obstacles:
            if any(overlaps(a,box(*b)) for a in boxes): hits.append(dict(door_id=oid,obstacle_type=kind,obstacle_id=rid))
        for other,other_boxes in doors[:i]:
            if any(overlaps(a,b) for a in boxes for b in other_boxes): hits.append(dict(door_id=oid,obstacle_type='door',obstacle_id=other))
    return hits
