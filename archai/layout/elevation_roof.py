"""Conceptual roof surface geometry in global (x, height, z) feet."""
from math import isfinite, radians, tan
from shapely.geometry import Polygon
from shapely.ops import unary_union


def build_roof(bounds, *, eave_height_ft, kind, pitch_deg=0,
               overhang_ft=0, ridge_axis='x'):
    x,z,X,Z=map(float,bounds)
    h,p,o=map(float,(eave_height_ft,pitch_deg,overhang_ft))
    if not all(map(isfinite,(x,z,X,Z,h,p,o))) or not x<X or not z<Z or h<0 or o<0:
        raise ValueError('Invalid roof dimensions')
    if kind not in ('flat','shed','gable','hip') or ridge_axis not in ('x','z'):
        raise ValueError('Unsupported roof type or axis')
    if (kind=='flat' and p!=0) or (kind!='flat' and not 0<p<80):
        raise ValueError('Invalid roof pitch')
    x,z,X,Z=x-o,z-o,X+o,Z+o
    if not all(map(isfinite,(x,z,X,Z,X-x,Z-z))) or not x<X or not z<Z:
        raise ValueError('Invalid expanded roof footprint')
    # Local u follows ridge; v crosses it. For a shed, high edge is +v.
    a,b,A,B=(x,z,X,Z) if ridge_axis=='x' else (z,x,Z,X)
    run=B-b; span=A-a; slope=tan(radians(p))
    def point(u,v,y):
        return (u,y,v) if ridge_axis=='x' else (v,y,u)
    corners=[point(a,b,h),point(A,b,h),point(A,B,h),point(a,B,h)]
    if kind=='flat':
        faces=[corners]
    elif kind=='shed':
        high=h+run*slope
        faces=[[corners[0],corners[1],point(A,B,high),point(a,B,high)]]
    else:
        mid=b+run/2; high=h+run/2*slope
        if kind=='gable':
            r=point(a,mid,high); R=point(A,mid,high)
            faces=[[corners[0],corners[1],R,r],[r,R,corners[2],corners[3]]]
        else:
            if span<run:
                raise ValueError('Hip ridge axis must follow longer roof dimension')
            r=point(a+run/2,mid,high); R=point(A-run/2,mid,high)
            faces=[[corners[0],corners[1],R,r],[r,R,corners[2],corners[3]],
                   [corners[0],r,corners[3]],[corners[1],corners[2],R]]
    faces=[list(dict.fromkeys(f)) for f in faces]
    if any(len(f)<3 or not all(isfinite(v) for pt in f for v in pt) for f in faces):
        raise ValueError('Degenerate roof surface')
    footprints=[Polygon([(pt[0],pt[2]) for pt in f]) for f in faces]
    if any(not q.is_valid or q.area<=0 for q in footprints):
        raise ValueError('Invalid roof surface footprint')
    return dict(kind=kind,units='ft',bounds=(x,z,X,Z),eave_height_ft=h,
                pitch_deg=p,ridge_axis=ridge_axis,overhang_ft=o,faces=faces,
                highest_ft=max(pt[1] for f in faces for pt in f),
                conceptual=True,requires_review=True,
                limitations=['Rectangular roof only; zero-thickness surfaces',
                             'No framing, drainage, load or code verification'])


def project_roof(roof, side, *, projection_origin_ft):
    """Project roof silhouette; surface visibility and hidden edges not resolved."""
    if side not in ('south','north','east','west'):
        raise ValueError('Unknown elevation side')
    origin=float(projection_origin_ft)
    if not isfinite(origin):
        raise ValueError('Invalid projection origin')
    axis=0 if side in ('south','north') else 2
    sign=-1 if side in ('north','west') else 1
    faces=[]; edges=set(); polygons=[]
    for face in roof['faces']:
        pts=[(sign*pt[axis]-origin,pt[1]) for pt in face]
        if not all(isfinite(v) for pt in pts for v in pt):
            raise ValueError('Invalid projected roof')
        faces.append(pts)
        for a,b in zip(pts,pts[1:]+pts[:1]):
            if a!=b:
                edges.add(tuple(sorted((a,b))))
        poly=Polygon(pts)
        if poly.area>0:
            if not poly.is_valid:
                raise ValueError('Invalid projected face')
            polygons.append(poly)
    merged=unary_union(polygons)
    parts=[merged] if merged.geom_type=='Polygon' else list(getattr(merged,'geoms',()))
    return dict(side=side,faces=faces,projected_edges=sorted(edges),
                silhouette=[list(p.exterior.coords) for p in parts if p.geom_type=='Polygon'],
                highest_ft=roof['highest_ft'],hidden_edges_resolved=False,
                conceptual=True,requires_review=True)
