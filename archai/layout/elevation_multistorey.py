"""Common-datum orthographic elevation of explicit storey geometry."""
from math import isfinite
from archai.layout.elevation_roof import build_roof, project_roof
from archai.layout.elevation import plan_elevation
from archai.layout.elevation_levels import build_vertical_levels, resolve_opening_levels


def _bounds(b):
    x,z,X,Z=map(float,b)
    if not all(map(isfinite,(x,z,X,Z))) or not x<X or not z<Z:
        raise ValueError('Invalid plan rectangle')
    return x,z,X,Z


def plan_multistorey_elevation(storeys, side, *, plinth_ft, parapet_ft=0, roof_options=None):
    """Storeys share global plan coordinates, with uncut walls and realized openings.

    Each storey provides id, wall_height_ft, slab_thickness_ft, walls, openings,
    opening_levels. Optional features use the existing local elevation contract.
    Slab and plinth outlines are projected wall-span proxies, not measured slabs.
    """
    if side not in ('south','north','east','west'):
        raise ValueError('Unknown elevation side')
    schedule=build_vertical_levels(storeys,plinth_ft=plinth_ft,parapet_ft=parapet_ft)
    axis=0 if side in ('south','north') else 1
    reverse=side in ('north','east')
    def project(b):
        b=_bounds(b)
        return (-b[axis+2],-b[axis]) if reverse else (b[axis],b[axis+2])
    origins=[]
    for s in storeys:
        walls=s['walls']
        if not 1<=len(walls)<=2000 or len(s['openings'])>500:
            raise ValueError('Elevation geometry outside budget')
        spans=[project(w['bounds']) for w in walls]
        origins.append((min(a for a,b in spans),max(b for a,b in spans)))
        for o in s['openings']:
            _bounds(o['bounds'])
    roof=None
    if roof_options is not None:
        if parapet_ft and roof_options.get('kind')!='flat':
            raise ValueError('Pitched roof with parapet requires explicit detailing')
        top=[_bounds(w['bounds']) for w in storeys[-1]['walls']]
        bounds=(min(b[0] for b in top),min(b[1] for b in top),
                max(b[2] for b in top),max(b[3] for b in top))
        roof=build_roof(bounds,eave_height_ft=schedule['roof_slab_top_ft'],**roof_options)
        origins_all=origins+[project(roof['bounds'])]
    else:
        origins_all=origins
    left=min(a for a,b in origins_all); right=max(b for a,b in origins_all)
    if not isfinite(right-left):
        raise ValueError('Invalid projected building width')
    panels=[]; openings=[]; features=[]; bands=[]; floor_reports=[]
    roof_spans=[]
    for index,(s,level,(a,b)) in enumerate(zip(storeys,schedule['storeys'],origins)):
        levels=resolve_opening_levels(schedule,s['id'],s['openings'],s['opening_levels'])
        model=plan_elevation(s['walls'],s['openings'],side,level['wall_height_ft'],levels,
            features=s.get('features',()))
        dx=a-left; dy=level['floor_ft']
        def shift(bounds):
            x,y,X,Y=bounds
            return (x+dx,y+dy,X+dx,Y+dy)
        panels.extend(shift(p) for p in model['panels'])
        openings.extend(dict(o,source_id=o['id'],id=f"{s['id']}:{o['id']}",
                             storey_id=s['id'],bounds=shift(o['bounds'])) for o in model['openings'])
        features.extend(dict(f,storey_id=s['id'],bounds=shift(f['bounds'])) for f in model['features'])
        spans=[(u+dx,v+dx,d) for u,v,d in model['visible_spans']]
        for u,v,d in spans:
            bands.append(dict(kind='slab',storey_id=s['id'],
                bounds=(u,level['ceiling_ft'],v,level['slab_top_ft'])))
            if index==0 and schedule['plinth_ft']:
                bands.append(dict(kind='plinth',bounds=(u,0.,v,dy)))
        if index==len(storeys)-1:
            roof_spans=spans
        visible_ids={o['id'] for o in model['openings']}
        floor_reports.append(dict(id=s['id'],horizontal_offset_ft=dx,
            floor_ft=dy,visible_spans=spans,
            omitted_side_openings=[o['id'] for o in s['openings']
                if o.get('side')==side and o['id'] not in visible_ids]))
    if schedule['parapet_ft']:
        for u,v,d in roof_spans:
            bands.append(dict(kind='parapet',bounds=(u,schedule['roof_slab_top_ft'],
                v,schedule['total_height_ft'])))
    return dict(side=side,units='ft',projection_origin_ft=left,width_ft=right-left,
        total_height_ft=max(schedule['total_height_ft'],roof['highest_ft'] if roof else 0),
        roof=roof,roof_projection=project_roof(roof,side,projection_origin_ft=left) if roof else None,
        schedule=schedule,panels=panels,
        openings=openings,features=features,bands=bands,storeys=floor_reports,
        conceptual=True,requires_review=True,limitations=[
            'Storeys must share caller-verified global plan coordinates',
            'Slab, plinth and parapet spans are wall projection proxies',
            'Partially occluded openings omitted; no cross-storey 3D occlusion',
            'Roof uses top-storey bounding rectangle; irregular footprints may be bridged',
            'No structural or regulatory verification'])


def plan_all_elevations(storeys, **options):
    return {side:plan_multistorey_elevation(storeys,side,**options)
            for side in ('south','north','east','west')}
