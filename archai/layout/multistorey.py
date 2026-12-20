"""Validate explicit floor reservations and aligned stair connections."""
from math import isfinite
from archai.layout.staircase import plan_stair

def plan_building(floors, connections):
    floors=list(floors); by_id={f['id']:f for f in floors}
    if len(by_id)!=len(floors) or not floors: raise ValueError('Invalid floor IDs')
    def rect(b):
        x,z,X,Z=map(float,b)
        if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z: raise ValueError('Invalid bounds')
        return x,z,X,Z
    def contains(a,b): return a[0]<=b[0] and a[1]<=b[1] and a[2]>=b[2] and a[3]>=b[3]
    def overlap(a,b): return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])
    levels=sorted(floors,key=lambda f:float(f['elevation_ft']))
    elevations=[float(f['elevation_ft']) for f in levels]
    if not all(map(isfinite,elevations)) or len(set(elevations))!=len(levels): raise ValueError('Invalid elevations')
    pairs={(a['id'],b['id']) for a,b in zip(levels,levels[1:])}; seen=set(); stairs=[]
    reservations={f['id']:[] for f in floors}
    for c in connections:
        lo,hi=c['lower'],c['upper']; pair=(lo,hi)
        if pair not in pairs or pair in seen: raise ValueError('Expected one stair per adjacent floor pair')
        seen.add(pair)
        s=plan_stair(float(by_id[hi]['elevation_ft'])-float(by_id[lo]['elevation_ft']),**c.get('options',{})); b=s['bounds']
        for fid in pair:
            f=by_id[fid]
            if not contains(rect(f['bounds']),b): raise ValueError('Stair outside floor')
            for room in f.get('rooms',[]):
                a=(room['x'],room['z'],room['x']+room['width'],room['z']+room['length'])
                if overlap(rect(a),b): raise ValueError('Stair overlaps room: '+str(room['id']))
            reservations[fid].append(b)
        stairs.append(dict(lower=lo,upper=hi,geometry=s))
    if seen!=pairs: raise ValueError('Missing vertical connection')
    return dict(floors=levels,stairs=stairs,reservations=reservations,conceptual=True,limitations=['Reservations do not modify slabs or solver layouts','Stair access and headroom not validated'])
