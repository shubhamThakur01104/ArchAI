"""Deterministic furniture packing in clear room rectangles, in feet."""
from math import isfinite, floor
from archai.layout.opening_geometry import intersection

KINDS = {'bed', 'sofa', 'table', 'wardrobe', 'counter'}

def place_furniture(rooms, requests, *, openings=(), clearance_ft=0.5, grid_ft=0.5):
    """Return symbol arguments and unplaced IDs; reserve conservative door zones.

    Requests contain id, room_id, kind, width, length. Rotations are 0 or 90.
    Greedy packing is not a guarantee of optimality or continuous circulation.
    """
    if not all(isfinite(v) and v>0 for v in (clearance_ft,grid_ft)):
        raise ValueError('Invalid spacing')
    rects={r['id']:(r['x'],r['z'],r['x']+r['width'],r['z']+r['length']) for r in rooms}
    if len(rects)!=len(rooms) or any(not all(map(isfinite,b)) or b[2]<=b[0] or b[3]<=b[1] for b in rects.values()):
        raise ValueError('Invalid rooms')
    reserved=[]
    for o in openings:
        if o['kind']=='door':
            x,z,X,Z=o['bounds']; d=o['width_ft']+clearance_ft
            reserved.append((x-d,z-d,X+d,Z+d))
    placed=[]; unplaced=[]; occupied=[]; seen=set()
    for f in requests:
        rid=f['room_id']; w,l=float(f['width']),float(f['length'])
        if f['id'] in seen or rid not in rects or f['kind'] not in KINDS or not all(isfinite(v) and v>0 for v in (w,l)):
            raise ValueError('Invalid furniture request')
        seen.add(f['id']); a,b,A,B=rects[rid]; best=None
        for rot,u,v in ((0,w,l),(90,l,w)):
            nx=floor((A-a-u-2*clearance_ft)/grid_ft+1e-9); nz=floor((B-b-v-2*clearance_ft)/grid_ft+1e-9)
            for i in range(nx+1):
                for j in range(nz+1):
                    x=a+clearance_ft+i*grid_ft; z=b+clearance_ft+j*grid_ft
                    bounds=(x,z,x+u,z+v)
                    if any(intersection(bounds,p) for p in reserved+occupied): continue
                    score=(min(x-a,z-b,A-x-u,B-z-v),rot,i,j)
                    if best is None or score<best[0]: best=(score,bounds,rot)
        if best is None: unplaced.append(f['id']); continue
        _,(x,z,X,Z),rot=best
        occupied.append((x-clearance_ft,z-clearance_ft,X+clearance_ft,Z+clearance_ft))
        placed.append(dict(id=f['id'],room_id=rid,bounds=(x,z,X,Z),symbol=dict(origin=(x,z) if rot==0 else (X,z),width=w,length=l,rotation=rot,kind=f['kind'])))
    return dict(placed=placed,unplaced=unplaced)
