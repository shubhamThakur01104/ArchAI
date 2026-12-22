"""Conceptual building geometry in (x,height,z) feet; no structural sizing."""
from math import isfinite, prod
from pathlib import Path
from shapely.geometry import box
from shapely.ops import unary_union
from archai.layout.elevation_levels import build_vertical_levels, resolve_opening_levels
from archai.layout.elevation_roof import build_roof
from archai.layout.dxf_export import configure_document

EPS=1e-7
MAX_SOLIDS=30000


def _bounds(values,n):
    b=tuple(map(float,values))
    if len(b)!=2*n or not all(map(isfinite,b)) or any(b[i]>=b[i+n] for i in range(n)):
        raise ValueError('Invalid geometry bounds')
    return b


def _intersection(a,b):
    c=tuple(max(a[i],b[i]) for i in range(3))+tuple(min(a[i],b[i]) for i in range(3,6))
    return c if all(c[i]<c[i+3] for i in range(3)) else None


def _volume(b):
    return prod(b[i+3]-b[i] for i in range(3))


def _subtract(a,b):
    c=_intersection(a,b)
    if c is None: return [a]
    remaining=list(a); pieces=[]
    for i in range(3):
        if remaining[i]<c[i]:
            p=remaining.copy(); p[i+3]=c[i]; pieces.append(tuple(p))
            remaining[i]=c[i]
        if c[i+3]<remaining[i+3]:
            p=remaining.copy(); p[i]=c[i+3]; pieces.append(tuple(p))
            remaining[i+3]=c[i+3]
    return pieces


def _extrude(b,y,Y):
    x,z,X,Z=_bounds(b,2)
    return _bounds((x,y,z,X,Y,Z),3)


def build_building_3d(storeys, *, plinth_ft, plinth_bounds=None,
                      roof_options=None, roof_bounds=None, components=()):
    """Each storey supplies uncut walls, realized openings, opening_levels,
    explicit slab_bounds and optional slab_openings (rectangular plan holes).
    Slabs and plinth are explicit rectangles, never inferred from wall spans.
    """
    schedule=build_vertical_levels(storeys,plinth_ft=plinth_ft)
    solids=[]; apertures=[]
    def add(kind,b,source_id,storey_id=None):
        if len(solids)>=MAX_SOLIDS: raise ValueError('Solid budget exceeded')
        solids.append(dict(kind=kind,bounds=_bounds(b,3),source_id=source_id,storey_id=storey_id))
    if plinth_ft:
        if plinth_bounds is None: raise ValueError('Explicit plinth footprint required')
        add('plinth',_extrude(plinth_bounds,0,schedule['plinth_ft']),'plinth')
    for s,level in zip(storeys,schedule['storeys']):
        sid=s['id']; y=level['floor_ft']; Y=level['ceiling_ft']
        if not 1<=len(s['walls'])<=2000 or len(s['openings'])>500:
            raise ValueError('Storey geometry budget exceeded')
        wall_rects=[_bounds(w['bounds'],2) for w in s['walls']]
        polygons=[box(*b) for b in wall_rects]
        union=unary_union(polygons)
        if sum(p.area for p in polygons)-union.area>EPS:
            raise ValueError('Overlapping source wall cells')
        levels=resolve_opening_levels(schedule,sid,s['openings'],s['opening_levels'])
        cuts=[]
        for o in s['openings']:
            b=_bounds(o['bounds'],2); l=levels[o['id']]
            if not union.covers(box(*b)):
                raise ValueError('Opening outside uncut wall material')
            c=_extrude(b,l['absolute_sill_ft'],l['absolute_head_ft'])
            if any(_intersection(c,q) for q in cuts):
                raise ValueError('Overlapping opening volumes')
            cuts.append(c)
            apertures.append(dict(storey_id=sid,id=o['id'],kind=o['kind'],bounds=c))
        for w,b in zip(s['walls'],wall_rects):
            if w['kind'] not in ('exterior','interior'): raise ValueError('Invalid wall kind')
            pieces=[_extrude(b,y,Y)]
            for c in cuts:
                pieces=[p for a in pieces for p in _subtract(a,c)]
                if len(pieces)+len(solids)>MAX_SOLIDS: raise ValueError('Solid budget exceeded')
            for p in pieces: add('wall_'+w['kind'],p,w['id'],sid)
        slab=_bounds(s['slab_bounds'],2)
        if not box(*slab).covers(union): raise ValueError('Slab footprint does not cover walls')
        pieces=[_extrude(slab,Y,level['slab_top_ft'])]
        holes=s.get('slab_openings',())
        if len(holes)>100: raise ValueError('Slab opening budget exceeded')
        seen=[]
        for hole in holes:
            b=_bounds(hole,2); p=box(*b)
            if not box(*slab).covers(p) or union.intersection(p).area>EPS:
                raise ValueError('Slab opening outside footprint or crossing walls')
            c=_extrude(b,Y,level['slab_top_ft'])
            if any(_intersection(c,q) for q in seen): raise ValueError('Overlapping slab openings')
            seen.append(c)
            pieces=[p for a in pieces for p in _subtract(a,c)]
            if len(pieces)+len(solids)>MAX_SOLIDS: raise ValueError('Solid budget exceeded')
        for p in pieces: add('slab',p,sid,sid)
    roof=None
    if roof_options is not None:
        if roof_bounds is None: raise ValueError('Explicit roof footprint required')
        roof=build_roof(roof_bounds,eave_height_ft=schedule['roof_slab_top_ft'],**roof_options)
    if len(components)>50: raise ValueError('Component budget exceeded')
    ids=set()
    for c in components:
        if c['id'] in ids or len(c['solids'])>102: raise ValueError('Invalid component identity or size')
        ids.add(c['id'])
        for b in c['solids']: add('facade',b,c['id'])
    return dict(units='ft',coordinate_order='x,height,z',schedule=schedule,
                solids=solids,openings=apertures,roof=roof,conceptual=True,
                requires_review=True,limitations=[
                    'Rectangular wall/slab cells; internal coincident faces may remain',
                    'Openings are voids, not door/window assemblies',
                    'No parapets, stairs, foundations or structural sizing',
                    'Roof surfaces have zero thickness; facade attachment and clashes not verified'])


def _faces(b):
    x,y,z,X,Y,Z=b
    v=[(x,y,z),(X,y,z),(X,y,Z),(x,y,Z),(x,Y,z),(X,Y,z),(X,Y,Z),(x,Y,Z)]
    return [[v[i] for i in face] for face in ((0,1,2,3),(4,7,6,5),(0,4,5,1),
             (1,5,6,2),(2,6,7,3),(3,7,4,0))]


def export_building_3d(model, output_path):
    """Editable 3DFACE entities, not native BIM objects or watertight mesh."""
    target=Path(output_path)
    if target.suffix.lower()!='.dxf' or target.exists(): raise ValueError('New DXF path required')
    if model['units']!='ft' or model['coordinate_order']!='x,height,z':
        raise ValueError('Invalid model coordinate system')
    if len(model['solids'])>MAX_SOLIDS: raise ValueError('Solid budget exceeded')
    doc=configure_document(); m=doc.modelspace()
    kinds=('wall_exterior','wall_interior','slab','plinth','facade','roof')
    for kind in kinds: doc.layers.add('MODEL_'+kind.upper(),color=7)
    def emit(face,kind):
        # DXF Z is vertical; project plan z to DXF Y.
        pts=[(x,z,y) for x,y,z in face]
        if len(pts) not in (3,4) or not all(isfinite(v) for p in pts for v in p):
            raise ValueError('Invalid 3D face')
        m.add_3dface(pts,dxfattribs={'layer':'MODEL_'+kind.upper()})
    for s in model['solids']:
        if s['kind'] not in kinds[:-1]: raise ValueError('Invalid solid kind')
        for f in _faces(_bounds(s['bounds'],3)): emit(f,s['kind'])
    if model.get('roof'):
        for f in model['roof']['faces']: emit(f,'roof')
    if doc.audit().errors: raise ValueError('3D DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True)
    doc.saveas(target)
    return str(target)
