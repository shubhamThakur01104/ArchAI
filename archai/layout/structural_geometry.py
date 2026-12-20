"""Conceptual structural drafting geometry in feet, never member sizing."""
from math import isfinite


def positive(value):
    value = float(value)
    if not isfinite(value) or value <= 0:
        raise ValueError('Expected positive finite dimension')
    return value


def rectangle(bounds):
    x,z,X,Z = map(float,bounds)
    if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z:
        raise ValueError('Invalid rectangle')
    return x,z,X,Z


def overlaps(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def build_structure(x_grid,z_grid,*,allowed_bounds,column_size,beam_size,slab_bounds,slab_thickness,footing_size=None,openings=(),rooms=(),omit_columns=(),omit_beams=()):
    """Explicit designer grid and sizes; report conflicts rather than move members.

    Grid coordinates are column centerlines. Beams join consecutive grid nodes.
    Slab openings are rectangular reservations, not engineered penetrations.
    """
    envelope=rectangle(allowed_bounds)
    xs,zs=sorted(map(float,x_grid)),sorted(map(float,z_grid))
    if not xs or not zs or not all(map(isfinite,xs+zs)) or len(set(xs))!=len(xs) or len(set(zs))!=len(zs):
        raise ValueError('Invalid grid')
    if len(xs)*len(zs)>10000: raise ValueError('Grid too large')
    cw,cl=map(positive,column_size); bw,bd=map(positive,beam_size)
    slab=rectangle(slab_bounds); st=positive(slab_thickness)
    def inside(b,a=envelope): return a[0]<=b[0] and a[1]<=b[1] and b[2]<=a[2] and b[3]<=a[3]
    if not inside(slab): raise ValueError('Slab outside envelope')
    holes=[rectangle(b) for b in openings]
    if any(not inside(b,slab) or any(overlaps(b,c) for c in holes[:i]) for i,b in enumerate(holes)): raise ValueError('Invalid slab openings')
    omitted=set(omit_columns); nodes={}; issues=[]; columns=[]; beams=[]; footings=[]
    room_boxes=[(r['id'],rectangle((r['x'],r['z'],r['x']+r['width'],r['z']+r['length']))) for r in rooms]
    def centered(x,z,w,l): return (x-w/2,z-l/2,x+w/2,z+l/2)
    for i,x in enumerate(xs):
        for j,z in enumerate(zs):
            key=f'C{i+1}_{j+1}'
            if key in omitted: continue
            b=centered(x,z,cw,cl)
            if not inside(b): issues.append(f'{key}: outside permitted envelope')
            for rid,r in room_boxes:
                if overlaps(b,r): issues.append(f'{key}: intrudes into clear room {rid}')
            if any(overlaps(b,h) for h in holes): issues.append(f'{key}: intersects slab opening')
            nodes[i,j]=dict(id=key,origin=(x,z),bounds=b); columns.append(nodes[i,j])
            if footing_size is not None:
                fw,fl,fd=map(positive,footing_size); fb=centered(x,z,fw,fl)
                footings.append(dict(id='F'+key[1:],column_id=key,bounds=fb,depth_ft=fd))
                if not inside(fb): issues.append(f'{key}: footing outside permitted envelope')
    excluded={frozenset(p) for p in omit_beams}
    for (i,j),a in nodes.items():
        for neighbor in ((i+1,j),(i,j+1)):
            b=nodes.get(neighbor)
            if b is None or frozenset((a['id'],b['id'])) in excluded: continue
            x,z=a['origin']; X,Z=b['origin']
            bounds=(x,z-bw/2,X,Z+bw/2) if z==Z else (x-bw/2,z,X+bw/2,Z)
            key=f'B_{a["id"]}_{b["id"]}'
            beams.append(dict(id=key,start=a['id'],end=b['id'],bounds=bounds,width_ft=bw,depth_ft=bd))
            if not inside(bounds): issues.append(f'{key}: outside permitted envelope')
            if any(overlaps(bounds,h) for h in holes): issues.append(f'{key}: crosses slab opening')
    for i,a in enumerate(columns):
        if any(overlaps(a['bounds'],b['bounds']) for b in columns[:i]): issues.append(f'{a["id"]}: overlapping columns')
    for i,a in enumerate(footings):
        if any(overlaps(a['bounds'],b['bounds']) for b in footings[:i]): issues.append(f'{a["id"]}: overlapping footing footprints')
    if omitted-set(f'C{i+1}_{j+1}' for i in range(len(xs)) for j in range(len(zs))): raise ValueError('Unknown omitted column')
    return dict(columns=columns,beams=beams,footings=footings,slab=dict(bounds=slab,thickness_ft=st,openings=holes),grid=dict(x=xs,z=zs),issues=issues,conceptual=True,requires_engineering_review=True)
