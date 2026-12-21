"""Conceptual wall-side plumbing fixture packing in feet; not installation design."""
from math import isfinite, floor
from archai.layout.opening_geometry import intersection
from archai.layout.door_collision import swing_bounds

DEFAULT_SIZES = {'toilet': (1.5, 2.5), 'sink': (2, 1.5), 'shower': (3, 3), 'kitchen_sink': (2.5, 2)}


def place_plumbing(rooms, requests, *, openings=(), furniture=(), grid_ft=.25, clearance_ft=.5, approach_ft=2):
    """Pack explicit fixture requests against room walls, reserving front access.

    Requests: id, room_id, kind, optional width/length (feet). Sink requests
    represent standalone fixtures, not cutouts in existing kitchen counters.
    Returns placed symbol arguments, reserved approach rectangles and unplaced IDs.
    """
    if not all(isfinite(v) and v > 0 for v in (grid_ft, clearance_ft, approach_ft)):
        raise ValueError('Invalid spacing')
    rooms, requests = list(rooms), list(requests)
    rects = {r['id']: (r['x'], r['z'], r['x']+r['width'], r['z']+r['length']) for r in rooms}
    if len(rects) != len(rooms) or any(not all(map(isfinite,b)) or b[2]<=b[0] or b[3]<=b[1] for b in rects.values()):
        raise ValueError('Invalid rooms')
    if len({r['id'] for r in requests}) != len(requests):
        raise ValueError('Duplicate fixture IDs')
    obstacles = {rid: [] for rid in rects}
    for f in furniture:
        obstacles[f['room_id']].append(tuple(f['bounds']))
    for o in openings:
        if o['kind'] not in ('door','window'): continue
        x,z,X,Z = o['bounds']
        d = clearance_ft
        zones=[(x-d,z-d,X+d,Z+d)]
        if o['kind']=='door':
            if all(k in o for k in ('origin','rotation','wall_thickness')):
                zones.extend((a-d,b-d,A+d,B+d) for a,b,A,B in swing_bounds(o))
            else:
                d=o['width_ft']+clearance_ft
                zones.append((x-d,z-d,X+d,Z+d))
        for rid in rects:
            obstacles[rid].extend(zones)
    placed, unplaced = [], []
    for req in requests:
        rid, kind = req['room_id'], req['kind']
        if rid not in rects or kind not in DEFAULT_SIZES:
            raise ValueError('Unknown room or fixture kind')
        w,l = (float(req.get(k,v)) for k,v in zip(('width','length'),DEFAULT_SIZES[kind]))
        if not all(isfinite(v) and v>0 for v in (w,l)):
            raise ValueError('Invalid fixture size')
        a,b,A,B = rects[rid]; best = None
        # Local positive y points into room; front approach lies beyond depth l.
        for side,rot,span in [('south',0,A-a),('east',90,B-b),('north',180,A-a),('west',270,B-b)]:
            n=floor((span-w-2*clearance_ft)/grid_ft+1e-9)
            if n>100000: raise ValueError('Placement grid too large')
            for i in range(n+1):
                t=clearance_ft+i*grid_ft
                if rot==0: origin=(a+t,b); transform=lambda u,v:(origin[0]+u,origin[1]+v)
                elif rot==90: origin=(A,b+t); transform=lambda u,v:(origin[0]-v,origin[1]+u)
                elif rot==180: origin=(A-t,B); transform=lambda u,v:(origin[0]-u,origin[1]-v)
                else: origin=(a,B-t); transform=lambda u,v:(origin[0]+v,origin[1]-u)
                def box(u,v,U,V):
                    p,q=transform(u,v),transform(U,V)
                    return (min(p[0],q[0]),min(p[1],q[1]),max(p[0],q[0]),max(p[1],q[1]))
                bounds=box(0,0,w,l); approach=box(0,l,w,l+approach_ft)
                reserved=box(-clearance_ft,0,w+clearance_ft,l+approach_ft)
                if reserved[0]<a-1e-8 or reserved[1]<b-1e-8 or reserved[2]>A+1e-8 or reserved[3]>B+1e-8: continue
                if any(intersection(reserved,o) for o in obstacles[rid]): continue
                # Prefer nearby same-room fixtures as a weak plumbing clustering heuristic.
                score=(sum(abs(origin[0]-p['symbol']['origin'][0])+abs(origin[1]-p['symbol']['origin'][1]) for p in placed if p['room_id']==rid),rot,i)
                if best is None or score<best[0]: best=(score,bounds,approach,reserved,origin,rot,side)
        if best is None:
            unplaced.append(req['id']); continue
        _,bounds,approach,reserved,origin,rot,side=best
        obstacles[rid].append(reserved)
        placed.append(dict(id=req['id'],room_id=rid,kind=kind,side=side,bounds=bounds,approach_bounds=approach,symbol=dict(origin=origin,width=w,length=l,rotation=rot,kind='sink' if kind=='kitchen_sink' else kind)))
    return dict(placed=placed,unplaced=unplaced,conceptual=True,requires_review=True,limitations=['Greedy wall-side placement; no guarantee of optimal fit or continuous access','Default dimensions and clearances are illustrative, not code requirements','No supply, drainage, waterproofing or accessibility design','Kitchen sinks are standalone footprints; counter integration is not supported'])
