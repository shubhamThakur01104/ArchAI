"""Editable conceptual elevation DXF export; coordinates in feet."""
from math import isfinite
from pathlib import Path
from shapely.geometry import box
from shapely.ops import unary_union
from archai.layout.dxf_export import configure_document, draw_rectangle, draw_dimension
from archai.layout.facade_components import KINDS, project_component

SIDES=('south','north','east','west')


def _rect(b):
    x,y,X,Y=map(float,b)
    if not all(map(isfinite,(x,y,X,Y))) or not x<X or not y<Y:
        raise ValueError('Invalid elevation rectangle')
    return x,y,X,Y


def export_multistorey_elevation(model, output_path, *, components=()):
    """Export one view; components are explicitly coordinated global solids.

    Own-side components only. Roof projected edges may include hidden edges.
    Overall dimensions include the supplied component projections.
    """
    target=Path(output_path)
    if target.suffix.lower()!='.dxf' or target.exists():
        raise ValueError('A new DXF path is required')
    side=model['side']
    if side not in SIDES or model['units']!='ft':
        raise ValueError('Invalid elevation side or units')
    w,h,origin=map(float,(model['width_ft'],model['total_height_ft'],
                         model['projection_origin_ft']))
    if not all(map(isfinite,(w,h,origin))) or min(w,h)<=0:
        raise ValueError('Invalid elevation extents')
    if len(components)>50 or len(model['panels'])>50000:
        raise ValueError('Export geometry budget exceeded')
    doc=configure_document(); m=doc.modelspace()
    for name,color,weight in (
        ('WALL',7,50),('DOOR',7,25),('WINDOW',5,25),
        ('SLAB',7,35),('PLINTH',7,35),('PARAPET',7,35),
        ('ROOF',7,35),('GROUND',7,25),('LEVEL',8,18),
        ('BAND',8,18)):
        doc.layers.add('ELV_'+name,color=color,lineweight=weight)
    for kind in KINDS:
        doc.layers.add('ELV_F_'+kind.upper(),color=7,lineweight=25)
    xmin=0.; xmax=w; ymax=h
    def track(b):
        nonlocal xmin,xmax,ymax
        x,y,X,Y=_rect(b)
        if y<0:
            raise ValueError('Geometry below ground datum')
        xmin=min(xmin,x); xmax=max(xmax,X); ymax=max(ymax,Y)
        return x,y,X,Y
    def rectangle(b,layer):
        draw_rectangle(m,track(b),layer)
    def line(a,b,layer):
        nonlocal xmin,xmax,ymax
        a=tuple(map(float,a)); b=tuple(map(float,b))
        if len(a)!=2 or len(b)!=2 or not all(map(isfinite,a+b)) or min(a[1],b[1])<0:
            raise ValueError('Invalid elevation line')
        xmin=min(xmin,a[0],b[0]); xmax=max(xmax,a[0],b[0]); ymax=max(ymax,a[1],b[1])
        if a!=b: m.add_line(a,b,dxfattribs={'layer':layer})
    # Union within each wall view removes internal panel seams.
    walls=unary_union([box(*track(b)) for b in model['panels']])
    polygons=[walls] if walls.geom_type=='Polygon' else list(getattr(walls,'geoms',()))
    for p in polygons:
        if p.geom_type!='Polygon': continue
        for ring in (p.exterior,*p.interiors):
            m.add_lwpolyline(list(ring.coords)[:-1],close=True,dxfattribs={'layer':'ELV_WALL'})
    for o in model['openings']:
        if o['kind'] not in ('door','window'):
            raise ValueError('Invalid opening kind')
        layer='ELV_'+o['kind'].upper()
        x,y,X,Y=track(o['bounds']); rectangle((x,y,X,Y),layer)
        if o['kind']=='window':
            line(((x+X)/2,y),((x+X)/2,Y),layer)
            line((x,(y+Y)/2),(X,(y+Y)/2),layer)
    for band in model['bands']:
        if band['kind'] not in ('slab','plinth','parapet'):
            raise ValueError('Invalid elevation band')
        rectangle(band['bounds'],'ELV_'+band['kind'].upper())
    for f in model['features']:
        if f['kind'] not in ('balcony','pillar','grill','band'):
            raise ValueError('Invalid legacy facade feature')
        layer='ELV_BAND' if f['kind']=='band' else 'ELV_F_'+f['kind'].upper()
        rectangle(f['bounds'],layer)
    roof=model.get('roof_projection')
    if roof:
        if roof['side']!=side:
            raise ValueError('Roof projection side mismatch')
        for a,b in roof['projected_edges']:
            line(a,b,'ELV_ROOF')
    ids=set()
    for c in components:
        if c['id'] in ids: raise ValueError('Duplicate component ID')
        ids.add(c['id'])
        if c['side']!=side: continue
        if c['kind'] not in KINDS or len(c['solids'])>102:
            raise ValueError('Invalid facade component')
        projection=project_component(c,projection_origin_ft=origin)
        for b in projection['rectangles']:
            rectangle(b,'ELV_F_'+c['kind'].upper())
    # Datum labels stay outside the right edge; overall dimensions left/below.
    for level in model['schedule']['storeys']:
        y=float(level['floor_ft'])
        if not isfinite(y) or not 0<=y<=ymax:
            raise ValueError('Invalid floor datum')
        name=' '.join(str(level['id']).split())[:60]
        m.add_line((xmax,y),(xmax+.8,y),dxfattribs={'layer':'ELV_LEVEL'})
        m.add_text(f'{name}  +{y:.3f} ft',dxfattribs={
            'layer':'ELV_LEVEL','height':.3,'insert':(xmax+1,y)})
    m.add_line((xmin-1,0),(xmax+1,0),dxfattribs={'layer':'ELV_GROUND'})
    draw_dimension(m,(xmin,0),(xmax,0),(xmin,-1.5))
    draw_dimension(m,(xmin,0),(xmin,ymax),(xmin-1.5,0),90)
    for i,label in enumerate((side.upper()+' ELEVATION - CONCEPTUAL',
                              'Dimensions in feet; designer review required',
                              'Projected geometry; hidden edges may remain')):
        m.add_text(label,dxfattribs={'layer':'ANNOTATIONS','height':.35,
                                     'insert':(xmin,-3-i*.6)})
    if doc.audit().errors:
        raise ValueError('Elevation DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True)
    doc.saveas(target)
    return str(target)


def export_elevation_set(models, output_folder, *, components=()):
    """Write four separate editable views into a new folder."""
    folder=Path(output_folder)
    if set(models)!=set(SIDES) or any(models[s]['side']!=s for s in SIDES):
        raise ValueError('Four matching cardinal views required')
    folder.mkdir(parents=True,exist_ok=False)
    return {side:export_multistorey_elevation(models[side],folder/(side+'.dxf'),
                components=components) for side in SIDES}
