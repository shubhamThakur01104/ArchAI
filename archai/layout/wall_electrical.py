"""Conceptual wall-mounted electrical points; not installation instructions."""
from math import isfinite, ceil


def place_wall_electrical(rooms, openings, furniture=(), *, socket_requests=None, switch_rooms=(), clearance_ft=.5, grid_ft=.25):
    rooms=list(rooms); openings=list(openings); furniture=list(furniture)
    ids={r['id'] for r in rooms}; requests=dict(socket_requests or {}); switches=set(switch_rooms)
    if len(ids)!=len(rooms) or not (requests.keys() | switches)<=ids:
        raise ValueError('Unknown or duplicate room IDs')
    if not all(isfinite(v) and v>0 for v in (clearance_ft,grid_ft)):
        raise ValueError('Invalid clearance or grid')
    if any(type(n) is not int or not 0<=n<=100 for n in requests.values()):
        raise ValueError('Invalid socket count')
    points=[]; missing=[]
    for r in rooms:
        rid=r['id']; x,z,w,l=(float(r[k]) for k in ('x','z','width','length')); X=x+w; Z=z+l
        if not all(map(isfinite,(x,z,w,l))) or min(w,l)<=0 or max(w,l)/grid_ft>10000: raise ValueError('Invalid room geometry or grid')
        candidates=[]; doors=[]
        for side,axis,fixed,lo,hi in [('south',0,z,x,X),('north',0,Z,x,X),('west',1,x,z,Z),('east',1,X,z,Z)]:
            blocked=[]
            for o in openings:
                a,b,A,B=o['bounds']; p,q=(a,A) if axis==0 else (b,B); u,v=(b,B) if axis==0 else (a,A)
                if u-1e-8<=fixed<=v+1e-8 and min(q,hi)>max(p,lo):
                    blocked.append((p,q))
                    if o['kind']=='door': doors.append(((p+q)/2,fixed) if axis==0 else (fixed,(p+q)/2))
            for f in furniture:
                if f['room_id']!=rid: continue
                a,b,A,B=f['bounds']; p,q=(a,A) if axis==0 else (b,B); u,v=(b,B) if axis==0 else (a,A)
                if u-clearance_ft<=fixed<=v+clearance_ft: blocked.append((p,q))
            for i in range(ceil((hi-lo)/grid_ft)+1):
                t=lo+i*grid_ft
                if t<lo+clearance_ft or t>hi-clearance_ft or any(a-clearance_ft<t<b+clearance_ft for a,b in blocked): continue
                candidates.append((side,(t,fixed) if axis==0 else (fixed,t)))
        used=[]
        def distance(a,b): return abs(a[0]-b[0])+abs(a[1]-b[1])
        for kind,n in [('switch',int(rid in switches)),('socket',requests.get(rid,0))]:
            for i in range(n):
                valid=[c for c in candidates if all(distance(c[1],p)>=2*clearance_ft for p in used)]
                if not valid or (kind=='switch' and not doors): missing.append(dict(room_id=rid,kind=kind,index=i+1)); continue
                if kind=='switch': chosen=min(valid,key=lambda c:min(distance(c[1],d) for d in doors))
                else: chosen=max(valid,key=lambda c:min((distance(c[1],p) for p in used),default=0))
                side,p=chosen; used.append(p)
                dx,dy={'south':(0,.25),'north':(0,-.25),'west':(.25,0),'east':(-.25,0)}[side]
                p=(p[0]+dx,p[1]+dy)
                points.append(dict(id=f'{rid}:{kind}:{i+1}',room_id=rid,kind=kind,origin=p,side=side,size=.4))
    return dict(fixtures=points,unplaced=missing,conceptual=True,requires_engineering_review=True,limitations=['No mounting heights, wet-zone rules, circuit sizing or wiring design','Switch proximity does not establish latch-side accessibility'])
