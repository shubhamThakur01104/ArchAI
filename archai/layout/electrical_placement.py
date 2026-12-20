"""Conceptual ceiling fixture locations, not an electrical installation design."""
from math import ceil, isfinite


def place_electrical(rooms, *, light_area_ft2=100, fan_rooms=()):
    if not isfinite(light_area_ft2) or light_area_ft2 <= 0:
        raise ValueError('Invalid light coverage heuristic')
    rooms=list(rooms); ids={r['id'] for r in rooms}; fans=set(fan_rooms)
    if len(ids)!=len(rooms) or not fans<=ids:
        raise ValueError('Duplicate or unknown room IDs')
    fixtures=[]
    for r in rooms:
        rid=r['id']; x,z,w,l=(float(r[k]) for k in ('x','z','width','length'))
        if not all(map(isfinite,(x,z,w,l))) or min(w,l)<=0:
            raise ValueError('Invalid room geometry')
        n=max(1,ceil(w*l/light_area_ft2))
        if n>1000: raise ValueError('Too many fixtures')
        axis=0 if w>=l else 1
        if rid in fans:
            fixtures.append(dict(id=f'{rid}:fan',room_id=rid,kind='fan',origin=(x+w/2,z+l/2),size=.8))
            if n%2: n+=1
        for i in range(n):
            t=(i+.5)/n
            p=(x+w*t,z+l/2) if axis==0 else (x+w/2,z+l*t)
            fixtures.append(dict(id=f'{rid}:light:{i+1}',room_id=rid,kind='light',origin=p,size=.4))
    return dict(fixtures=fixtures,conceptual=True,requires_engineering_review=True,limitations=['Light count is an area heuristic, not a lux calculation','Fan blade clearance and ceiling height not verified','Switches, sockets, circuits and wiring not designed'])
