"""Deterministic furniture packing in clear room rectangles, in feet."""
from math import isfinite, floor
from archai.layout.opening_geometry import intersection
from archai.layout.door_collision import swing_bounds

KINDS = {'bed', 'sofa', 'table', 'wardrobe', 'counter', 'toilet', 'basin', 'shower', 'kitchen_counter', 'fridge'}

def place_furniture(rooms, requests, *, openings=(), clearance_ft=0.5, grid_ft=0.5, placement_bias=0):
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
        for a,b,A,B in swing_bounds(o):
            reserved.append((a-clearance_ft,b-clearance_ft,A+clearance_ft,B+clearance_ft))
    placed=[]; unplaced=[]; occupied=[]; seen=set()
    for f in requests:
        rid=f['room_id']; w,l=float(f['width']),float(f['length'])
        if f['id'] in seen or rid not in rects or f['kind'] not in KINDS or not all(isfinite(v) and v>0 for v in (w,l)):
            raise ValueError('Invalid furniture request')
        seen.add(f['id']); a,b,A,B=rects[rid]; best=None
        for rot,u,v in ((0,w,l),(90,l,w)):
            nx=floor((A-a-u-2*clearance_ft)/grid_ft+1e-9); nz=floor((B-b-v-2*clearance_ft)/grid_ft+1e-9)
            if nx<0 or nz<0: continue
            # Include the far wall even when the usable span is off-grid.
            xs=sorted({a+clearance_ft+i*grid_ft for i in range(nx+1)} | {A-u-clearance_ft})
            zs=sorted({b+clearance_ft+j*grid_ft for j in range(nz+1)} | {B-v-clearance_ft})
            for i,x in enumerate(xs):
                for j,z in enumerate(zs):
                    bounds=(x,z,x+u,z+v)
                    if any(intersection(bounds,p) for p in reserved+occupied): continue
                    # Prefer the back edge of directional fixtures against a wall.
                    directional = f['kind'] in {'bed','sofa','toilet','basin','kitchen_counter','fridge','wardrobe'}
                    back_gap = (B-z-v if rot==0 else x-a)
                    if placement_bias >= 4:
                        back_gap = (z-b if rot==0 else A-x-u)
                    score=(back_gap if directional else min(x-a,z-b,A-x-u,B-z-v),rot if placement_bias % 4 < 2 else -rot,i if placement_bias % 2 == 0 else -i,j if placement_bias % 4 < 2 else -j)
                    if best is None or score<best[0]: best=(score,bounds,rot)
        if best is None: unplaced.append(f['id']); continue
        _,(x,z,X,Z),rot=best
        occupied.append((x-clearance_ft,z-clearance_ft,X+clearance_ft,Z+clearance_ft))
        placed.append(dict(id=f['id'],room_id=rid,bounds=(x,z,X,Z),symbol=dict(origin=(x,z) if rot==0 else (X,z),width=w,length=l,rotation=rot,kind=f['kind'])))
    return dict(placed=placed,unplaced=unplaced)
