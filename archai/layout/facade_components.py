"""Conceptual facade components as local and global rectangular solids.

Local coordinates: u right in elevation, v up, d outward from facade.
All dimensions in feet. No structural sizing or automatic placement.
"""
from math import isfinite

KINDS = ('balcony','railing','chajja','pillar','vertical_fins',
         'horizontal_fins','canopy','cladding','window_frame','grill',
         'parapet','pergola')


def _positive(value):
    if isinstance(value,bool):
        raise ValueError('Numeric dimension required')
    v=float(value)
    if not isfinite(v) or v<=0:
        raise ValueError('Positive finite dimension required')
    return v


def build_component(kind, *, width_ft, height_ft, depth_ft,
                    member_ft=None, count=None):
    """Build local boxes (u,v,d,U,V,D) within an explicit component envelope."""
    if kind not in KINDS:
        raise ValueError('Unsupported facade component')
    w,h,d=map(_positive,(width_ft,height_ft,depth_ft))
    boxes=[]
    def add(u,v,t,U,V,T):
        if not (0<=u<U<=w and 0<=v<V<=h and 0<=t<T<=d):
            raise ValueError('Component member outside envelope')
        boxes.append((u,v,t,U,V,T))
    if kind in ('chajja','pillar','canopy','cladding','parapet'):
        if member_ft is not None or count is not None:
            raise ValueError('Solid component does not use member parameters')
        add(0,0,0,w,h,d)
    else:
        m=_positive(member_ft)
        if kind=='balcony':
            if not m<min(w/2,h/2,d/2):
                raise ValueError('Balcony member too large')
            add(0,0,0,w,m,d)
            add(0,m,d-m,w,h,d)
            add(0,m,0,m,h,d-m)
            add(w-m,m,0,w,h,d-m)
        elif kind=='window_frame':
            if not 2*m<min(w,h):
                raise ValueError('Frame member too large')
            add(0,0,0,w,m,d); add(0,h-m,0,w,h,d)
            add(0,m,0,m,h-m,d); add(w-m,m,0,w,h-m,d)
        elif kind in ('vertical_fins','horizontal_fins','grill','railing','pergola'):
            if type(count) is not int or not 2<=count<=100:
                raise ValueError('Member count must be 2–100')
            horizontal=kind=='horizontal_fins'
            span=h if horizontal else w
            if count*m>=span:
                raise ValueError('Members require positive gaps')
            step=(span-m)/(count-1)
            for i in range(count):
                a=span-m if i==count-1 else i*step
                end=span if i==count-1 else a+m
                if horizontal:
                    add(0,a,0,w,end,d)
                elif kind=='pergola':
                    add(a,0,0,end,h,d)
                elif kind in ('grill','railing'):
                    if not 2*m<h:
                        raise ValueError('Rail member too large')
                    add(a,m,0,end,h-m,d)
                else:
                    add(a,0,0,end,h,d)
            if kind in ('grill','railing'):
                add(0,0,0,w,m,d); add(0,h-m,0,w,h,d)
        if kind in ('balcony','window_frame') and count is not None:
            raise ValueError('Component does not use member count')
    return dict(kind=kind,units='ft',width_ft=w,height_ft=h,depth_ft=d,
                boxes=boxes,conceptual=True,requires_review=True)


def place_component(component, *, component_id, side, anchor_ft):
    """Anchor at global (x,height,z) on facade, lower viewer-left corner."""
    if not isinstance(component_id,str) or not component_id.strip():
        raise ValueError('Component ID required')
    x,y,z=map(float,anchor_ft)
    if not all(map(isfinite,(x,y,z))) or y<0:
        raise ValueError('Invalid component anchor')
    if side not in ('south','north','east','west'):
        raise ValueError('Invalid facade side')
    def point(u,v,d):
        if side=='south': return x+u,y+v,z-d
        if side=='north': return x-u,y+v,z+d
        if side=='east': return x+d,y+v,z+u
        return x-d,y+v,z-u
    solids=[]
    for u,v,d,U,V,D in component['boxes']:
        a=point(u,v,d); b=point(U,V,D)
        bounds=tuple(min(i,j) for i,j in zip(a,b))+tuple(max(i,j) for i,j in zip(a,b))
        if not all(map(isfinite,bounds)) or any(bounds[i]>=bounds[i+3] for i in range(3)):
            raise ValueError('Invalid transformed solid')
        solids.append(bounds)
    return dict(id=component_id,kind=component['kind'],side=side,
                anchor_ft=(x,y,z),solids=solids,units='ft',
                conceptual=True,requires_review=True,
                limitations=['Rectangular solids only; no structural connection or safety verification',
                             'No automatic opening, setback or component clash checks'])


def project_component(placed, *, projection_origin_ft):
    """Project onto its own facade; no hidden-line removal."""
    origin=float(projection_origin_ft)
    if not isfinite(origin):
        raise ValueError('Invalid projection origin')
    side=placed['side']
    if side not in ('south','north','east','west'):
        raise ValueError('Invalid facade side')
    axis=0 if side in ('south','north') else 2
    reverse=side in ('north','west')
    rectangles=[]
    for b in placed['solids']:
        a,A=b[axis],b[axis+3]
        if reverse: a,A=-A,-a
        rectangles.append((a-origin,b[1],A-origin,b[4]))
    return dict(id=placed['id'],kind=placed['kind'],side=side,
                rectangles=rectangles,hidden_edges_resolved=False,
                conceptual=True,requires_review=True)
