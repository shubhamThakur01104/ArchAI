"""Physical walls for axis-aligned clear room rectangles, in feet.

Rooms must already be separated by the solver's partition gap. This module
never moves or shrinks rooms. No third-party dependencies.
"""
from math import isfinite
from hashlib import sha256

WALL_THICKNESS_EXTERIOR = 0.75
WALL_THICKNESS_INTERIOR = 0.375
EPS = 1e-7


def _rect(room):
    x,z,w,l = (float(room[k]) for k in ('x','z','width','length'))
    if not all(map(isfinite,(x,z,w,l))) or min(w,l)<=0:
        raise ValueError('Invalid clear room rectangle')
    return tuple(round(v,8) for v in (x,z,x+w,z+l))


def _polygon(b):
    x,z,X,Z=b
    return [(x,z),(X,z),(X,Z),(x,Z)]


def _contains(b,x,z):
    return b[0]<x<b[2] and b[1]<z<b[3]


def _overlap(a,b):
    return min(a[2],b[2])-max(a[0],b[0])>EPS and min(a[3],b[3])-max(a[1],b[1])>EPS


def _id(kind, owners, bounds):
    return 'wall_'+sha256(repr((kind,tuple(sorted(owners)),bounds)).encode()).hexdigest()[:16]


def _partition(a,b,t):
    for first,second in ((a,b),(b,a)):
        s,e=max(first[1],second[1]),min(first[3],second[3])
        if e-s>EPS and abs(second[0]-first[2]-t)<EPS:
            return (first[2],s,second[0],e)
        s,e=max(first[0],second[0]),min(first[2],second[2])
        if e-s>EPS and abs(second[1]-first[3]-t)<EPS:
            return (s,first[3],e,second[1])
    return None


def generate_walls(rooms, plot_width=None, plot_length=None, *, exterior_thickness=WALL_THICKNESS_EXTERIOR, interior_thickness=WALL_THICKNESS_INTERIOR, allowed_bounds=None):
    """Return non-overlapping rectangular wall cells and partition metadata.

    allowed_bounds is (min_x,min_z,max_x,max_z). Invalid geometry raises
    ValueError. Legacy zero-gap adjacency is deliberately rejected.
    """
    ext, gap = float(exterior_thickness),float(interior_thickness)
    if not all(isfinite(v) and v>0 for v in (ext,gap)):
        raise ValueError('Wall thickness must be positive and finite')
    entries=sorted(((str(r['id']),_rect(r)) for r in rooms),key=lambda p:p[0])
    if len({k for k,b in entries})!=len(entries): raise ValueError('Duplicate room IDs')
    partitions=[]
    for i,(aid,a) in enumerate(entries):
        for bid,b in entries[i+1:]:
            if _overlap(a,b): raise ValueError(f'Overlapping rooms: {aid}, {bid}')
            if _partition(a,b,0) is not None: raise ValueError(f'Zero-gap adjacency: {aid}, {bid}')
            p=_partition(a,b,gap)
            if p:
                partitions.append({'id':_id('interior',(aid,bid),p),'room_ids':[aid,bid],'bounds':p,'thickness_ft':gap})
    clear=[b for _,b in entries]
    # Square-corner exterior offset; subtract clear interiors and classify
    # the exact shared gap as interior. Coordinate compression prevents
    # overlapping material at corners and T-junctions.
    shells=[tuple(round(v,8) for v in (b[0]-ext,b[1]-ext,b[2]+ext,b[3]+ext)) for b in clear]
    boxes=clear+shells+[p['bounds'] for p in partitions]
    xs=sorted({v for b in boxes for v in (b[0],b[2])}); zs=sorted({v for b in boxes for v in (b[1],b[3])})
    cells=[]
    for x,X in zip(xs,xs[1:]):
        for z,Z in zip(zs,zs[1:]):
            if X-x<EPS or Z-z<EPS: continue
            u,v=(x+X)/2,(z+Z)/2
            if any(_contains(b,u,v) for b in clear): continue
            owners=[k for (k,_),b in zip(entries,shells) if _contains(b,u,v)]
            matches=[p for p in partitions if _contains(p['bounds'],u,v)]
            if not owners and not matches: continue
            kind='interior' if matches else 'exterior'
            cells.append((kind,tuple(sorted(owners)),(x,z,X,Z)))
    # Preserve full-thickness exposed face strips before generic merging.
    # Otherwise a neighbouring corner can merge a thin strip sideways and
    # leave no individual full-thickness host for an exterior opening.
    for rid,(a,b,A,B) in entries:
        for axis,lo,hi,start,end in (
            (0,a-ext,a,b,B),(0,A,A+ext,b,B),
            (1,b-ext,b,a,A),(1,B,B+ext,a,A)):
            other=1-axis
            tangential=zs if axis==0 else xs
            for l,h in zip(tangential,tangential[1:]):
                if l<start-EPS or h>end+EPS: continue
                selected=[i for i,(kind,owners,c) in enumerate(cells)
                          if kind=='exterior' and owners==(rid,)
                          and abs(c[other]-l)<EPS and abs(c[other+2]-h)<EPS
                          and c[axis]>=lo-EPS and c[axis+2]<=hi+EPS]
                if len(selected)<2: continue
                if abs(sum(cells[i][2][axis+2]-cells[i][2][axis] for i in selected)-ext)>EPS: continue
                merged=[0.0]*4
                merged[axis],merged[axis+2]=lo,hi
                merged[other],merged[other+2]=l,h
                for i in reversed(selected): cells.pop(i)
                cells.append(('exterior',(rid,),tuple(round(v,8) for v in merged)))
    # Merge adjacent cells of the same classification and ownership.
    for axis in (0,1,0):
        changed=True
        while changed:
            changed=False
            for i,(k,o,a) in enumerate(cells):
                for j in range(i+1,len(cells)):
                    q,p,b=cells[j]
                    if (k,o)!=(q,p): continue
                    other=1-axis
                    if a[other]!=b[other] or a[other+2]!=b[other+2]: continue
                    if a[axis+2]!=b[axis] and b[axis+2]!=a[axis]: continue
                    c=list(a);c[axis]=min(a[axis],b[axis]);c[axis+2]=max(a[axis+2],b[axis+2])
                    cells[i]=(k,o,tuple(c));cells.pop(j);changed=True;break
                if changed: break
    records=[{'id':_id(k,o,b),'kind':k,'room_ids':list(o),'bounds':b,'polygon':_polygon(b),'thickness_ft':gap if k=='interior' else ext} for k,o,b in cells]
    result={'walls':records,'partitions':partitions,'exterior_walls':[r['polygon'] for r in records if r['kind']=='exterior'],'interior_walls':[r['polygon'] for r in records if r['kind']=='interior'],'wall_thicknesses':{r['id']:r['thickness_ft'] for r in records},'wall_layers':{r['id']:'WALLS_'+r['kind'].upper() for r in records}}
    if allowed_bounds is None and plot_width is not None and plot_length is not None: allowed_bounds=(0,0,plot_width,plot_length)
    if allowed_bounds is not None:
        errors=_boundary_errors(result,allowed_bounds)
        if errors: raise ValueError('; '.join(errors))
    return result


def _boundary_errors(data,bounds):
    x,z,X,Z=map(float,bounds)
    if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z: raise ValueError('Invalid permitted bounds')
    return [f'{kind} wall vertex {(u,v)} outside permitted bounds' for kind in ('exterior_walls','interior_walls') for poly in data.get(kind,[]) for u,v in poly if not (x-EPS<=u<=X+EPS and z-EPS<=v<=Z+EPS)]


def validate_walls_against_boundary(walls_data,plot_width,plot_length):
    return _boundary_errors(walls_data,(0,0,plot_width,plot_length))


def walls_to_json_payload(walls_data,room_data):
    return {**walls_data,'exterior_wall_count':len(walls_data['exterior_walls']),'interior_wall_count':len(walls_data['interior_walls'])}


def partition_opening_bounds(partition,offset_ft,width_ft):
    """Compute an opening rectangle along a partition; does not cut walls."""
    x,z,X,Z=partition['bounds']; t=partition['thickness_ft']
    offset,width=float(offset_ft),float(width_ft)
    if not all(map(isfinite,(offset,width))) or offset<0 or width<=0: raise ValueError('Invalid opening')
    vertical=abs(X-x-t)<EPS
    horizontal=abs(Z-z-t)<EPS
    if vertical==horizontal: raise ValueError('Ambiguous partition orientation')
    length=Z-z if vertical else X-x
    if offset+width>length+EPS: raise ValueError('Opening exceeds partition')
    return (x,z+offset,X,z+offset+width) if vertical else (x+offset,z,x+offset+width,Z)
