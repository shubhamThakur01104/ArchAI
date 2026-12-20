"""Conceptual stair geometry in feet. Not a code compliance or structural design."""
from math import ceil, isfinite

def plan_stair(height_ft, *, kind='straight', width_ft=3.5, max_riser_ft=7/12, tread_ft=10/12, landing_ft=None, origin=(0,0)):
    h,w,r,t=map(float,(height_ft,width_ft,max_riser_ft,tread_ft))
    d=w if landing_ft is None else float(landing_ft)
    x,z=map(float,origin)
    if not all(isfinite(v) for v in (h,w,r,t,d,x,z)) or min(h,w,r,t,d)<=0 or d<w: raise ValueError('Invalid stair dimensions')
    if kind not in ('straight','L','U'): raise ValueError('Unknown stair type')
    n=max(2,ceil(h/r)); rise=h/n
    if n>200: raise ValueError('Too many risers')
    flights=[]; landings=[]
    def flight(a,b,count,rotation,start):
        run=(count-1)*t
        if count<2: raise ValueError('Flight requires at least two risers')
        flights.append(dict(origin=(x+a,z+b),width_ft=w,run_ft=run,rotation=rotation,risers=count,start_elevation_ft=start*rise))
        return run
    if kind=='straight':
        run=flight(0,0,n,0,0); W,L=run,w
    else:
        first=n//2; second=n-first
        run=flight(0,0,first,0,0)
        if kind=='L':
            landings.append((x+run,z,x+run+d,z+d))
            other=flight(run+d-w,d,second,90,first); W,L=run+d,d+other
        else:
            landings.append((x+run,z,x+run+d,z+2*w))
            other=flight(run,2*w,second,180,first)
            W,L=run+d,2*w
            if other>run: x-=other-run; W+=other-run
    return dict(kind=kind,risers=n,riser_ft=rise,tread_ft=t,height_ft=h,flights=flights,landings=landings,bounds=(x,z,x+W,z+L),conceptual=True,limitations=['Full stair footprint reserved on both floors; headroom, handrails, landings at floor level and local code require review'])
