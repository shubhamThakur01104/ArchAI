"""Conservative grid-based doorway connectivity in furnished rooms (feet)."""
from collections import deque
from math import ceil, isfinite


def analyze_circulation(report, *, passage_ft=2.5, grid_ft=0.25):
    if not all(isfinite(v) and v > 0 for v in (passage_ft, grid_ft)):
        raise ValueError('Invalid passage or grid size')
    rooms = report['rooms']; doors = [o for o in report['openings'] if o['kind']=='door']
    if len({r['id'] for r in rooms}) != len(rooms) or len({o['id'] for o in doors}) != len(doors):
        raise ValueError('Duplicate IDs')
    half = passage_ft/2; eps=1e-8
    graph={o['id']:set() for o in doors}; details={}; accessible={}
    for r in rooms:
        rid=r['id']; a,b=r['x'],r['z']; A,B=a+r['width'],b+r['length']
        if not all(map(isfinite,(a,b,A,B))) or A<=a or B<=b: raise ValueError('Invalid room')
        nx=max(0,ceil((A-a-passage_ft)/grid_ft)); nz=max(0,ceil((B-b-passage_ft)/grid_ft))
        if (nx+1)*(nz+1)>250000: raise ValueError('Grid too large')
        dx=(A-a-passage_ft)/max(nx,1); dz=(B-b-passage_ft)/max(nz,1)
        obstacles=[f['bounds'] for f in report['furniture']['placed'] if f['room_id']==rid]
        def clear(x,z,X,Z):
            return not any(x-half < q[2]-eps and X+half > q[0]+eps and z-half < q[3]-eps and Z+half > q[1]+eps for q in obstacles)
        nodes={(i,j):(a+half+i*dx,b+half+j*dz) for i in range(nx+1) for j in range(nz+1) if A-a>=passage_ft and B-b>=passage_ft and clear(a+half+i*dx,b+half+j*dz,a+half+i*dx,b+half+j*dz)}
        components={}; count=0
        for seed in nodes:
            if seed in components: continue
            count+=1; components[seed]=count; queue=deque([seed])
            while queue:
                i,j=queue.popleft(); x,z=nodes[i,j]
                for n in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
                    if n not in nodes or n in components: continue
                    X,Z=nodes[n]
                    if clear(min(x,X),min(z,Z),max(x,X),max(z,Z)):
                        components[n]=count; queue.append(n)
        portals={}
        for o in doors:
            x,z,X,Z=o['bounds']; sides=[]
            if abs(X-a)<eps or abs(x-A)<eps: sides.append(('v',z,Z,0 if abs(X-a)<eps else nx))
            if abs(Z-b)<eps or abs(z-B)<eps: sides.append(('h',x,X,0 if abs(Z-b)<eps else nz))
            for axis,lo,hi,edge in sides:
                roomlo,roomhi=(b,B) if axis=='v' else (a,A)
                if min(hi,roomhi)-max(lo,roomlo)<passage_ft-eps: continue
                portals.setdefault(o['id'],set()).update(components[n] for n,p in nodes.items() if n[0 if axis=='v' else 1]==edge and lo+half-eps<=p[1 if axis=='v' else 0]<=hi-half+eps)
        for d,c in portals.items():
            if c: accessible.setdefault(rid,set()).add(d)
            for e,k in portals.items():
                if c&k: graph[d].add(e)
        details[rid]={'all_doorways_connected':bool(set.intersection(*portals.values())) if portals else True,'free_grid_nodes':len(nodes),'doorways_with_clear_approach':sorted(accessible.get(rid,set()))}
        # Check a reachable standing position centered on each sanitary
        # fixture's use side, using the same swept-square path graph.
        common=set.intersection(*portals.values()) if portals else set()
        inaccessible=[]
        for f in report['furniture']['placed']:
            if f['room_id']!=rid or f.get('symbol',{}).get('kind') not in ('toilet','basin','shower'):
                continue
            x,z,X,Z=f['bounds']
            rot=f['symbol']['rotation']
            tx,tz={0:((x+X)/2,z-half),90:(X+half,(z+Z)/2),180:((x+X)/2,Z+half),270:(x-half,(z+Z)/2)}[rot]
            reachable=False
            if a+half-eps<=tx<=A-half+eps and b+half-eps<=tz<=B-half+eps:
                for n,(px,pz) in nodes.items():
                    if components[n] not in common: continue
                    if abs(px-tx)>grid_ft+eps or abs(pz-tz)>grid_ft+eps: continue
                    if clear(min(px,tx),min(pz,tz),max(px,tx),max(pz,tz)):
                        reachable=True; break
            if not reachable: inaccessible.append(f['id'])
        details[rid]['inaccessible_fixtures']=sorted(inaccessible)
    reached=set(); queue=deque(['main_entrance'] if 'main_entrance' in graph else [])
    while queue:
        d=queue.popleft()
        if d in reached: continue
        reached.add(d); queue.extend(graph[d]-reached)
    unreachable=sorted(r['id'] for r in rooms if not accessible.get(r['id'],set())&reached)
    return dict(unreachable_rooms=unreachable, rooms=details, passage_ft=passage_ft, grid_ft=grid_ft, requires_review=bool(unreachable or any(d['inaccessible_fixtures'] for d in details.values())), limitations=['Square clearance footprint and sampled grid; may reject feasible paths','Doors assumed fully open; no exterior route or accessibility certification'])
