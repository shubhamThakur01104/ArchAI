"""Cut explicit rectangular openings from ArchAI wall cells, in feet."""
from math import isfinite
from hashlib import sha256
from copy import deepcopy

EPS = 1e-7

def intersection(a,b):
    c=(max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3]))
    return c if c[2]-c[0]>EPS and c[3]-c[1]>EPS else None

def area(b):
    return (b[2]-b[0])*(b[3]-b[1])

def subtract(a,b):
    c=intersection(a,b)
    if c is None: return [a]
    x,z,X,Z=a; u,v,U,V=c
    return [r for r in [(x,z,u,Z),(U,z,X,Z),(u,z,U,v),(u,V,U,Z)] if r[2]-r[0]>EPS and r[3]-r[1]>EPS]

def cut_openings(walls_data, openings):
    """Each opening: id, wall_id, offset_ft, width_ft, kind (door/window).

    wall_id refers to a partition or an individual wall cell. Offset runs
    from its lower coordinate along the wall. Only straight full-thickness
    targets are accepted; junctions and unsupported spans are rejected.
    Returns a new wall payload; original partition metadata is retained.
    """
    result=deepcopy(walls_data)
    original=result['walls']; targets={r['id']:r for r in original}
    targets.update({r['id']:r for r in result.get('partitions',[])})
    if result.get('openings'): raise ValueError('Supply original uncut wall data')
    for i,r in enumerate(original):
        if any(intersection(r['bounds'],q['bounds']) for q in original[:i]): raise ValueError('Overlapping source wall cells')
    cuts=[]; ids=set()
    for spec in openings:
        oid=spec['id']; kind=spec['kind']; target=targets.get(spec['wall_id'])
        if not isinstance(oid,str) or not oid or oid in ids or kind not in ('door','window') or target is None: raise ValueError('Invalid opening identity, kind or wall')
        ids.add(oid)
        x,z,X,Z=target['bounds']; t=target['thickness_ft']; offset=float(spec['offset_ft']); width=float(spec['width_ft'])
        if not all(map(isfinite,(x,z,X,Z,t,offset,width))) or min(t,width)<=0 or offset<0: raise ValueError('Invalid opening dimensions')
        vertical=abs(X-x-t)<EPS; horizontal=abs(Z-z-t)<EPS
        if vertical==horizontal: raise ValueError('Target is not a straight wall')
        length=Z-z if vertical else X-x
        if offset<=EPS or offset+width>=length-EPS: raise ValueError('Opening must leave material at both ends')
        b=(x,z+offset,X,z+offset+width) if vertical else (x+offset,z,x+offset+width,Z)
        if any(intersection(b,c['bounds']) for c in cuts): raise ValueError('Overlapping openings')
        hits=[(r,intersection(b,r['bounds'])) for r in original]; hits=[(r,c) for r,c in hits if c]
        target_kind=target.get('kind','interior')
        if any(r['kind']!=target_kind or not set(target['room_ids']).issubset(r['room_ids']) for r,c in hits): raise ValueError('Opening crosses unrelated wall material')
        if abs(sum(area(c) for r,c in hits)-area(b))>EPS: raise ValueError('Opening not fully covered by wall material')
        cuts.append({**spec,'bounds':b,'origin':(X,z+offset) if vertical else (x+offset,z),'rotation':90 if vertical else 0,'wall_thickness':t,'width_ft':width})
    records=[]
    for r in original:
        pieces=[tuple(r['bounds'])]
        for c in cuts: pieces=[p for a in pieces for p in subtract(a,c['bounds'])]
        for b in pieces:
            x,z,X,Z=b; rid=r['id'] if b==tuple(r['bounds']) else 'wall_'+sha256(repr((r['id'],b)).encode()).hexdigest()[:16]
            records.append({**r,'id':rid,'bounds':b,'polygon':[(x,z),(X,z),(X,Z),(x,Z)]})
    result.update(walls=records,openings=cuts,exterior_walls=[r['polygon'] for r in records if r['kind']=='exterior'],interior_walls=[r['polygon'] for r in records if r['kind']=='interior'],wall_thicknesses={r['id']:r['thickness_ft'] for r in records},wall_layers={r['id']:'WALLS_'+r['kind'].upper() for r in records})
    for k in ('exterior','interior'):
        if k+'_wall_count' in result: result[k+'_wall_count']=len(result[k+'_walls'])
    return result
