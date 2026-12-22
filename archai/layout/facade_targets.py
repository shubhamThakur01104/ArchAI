"""Extract conceptual facade targets without inventing component dimensions."""
from math import isfinite
from archai.layout.elevation_levels import resolve_opening_levels
from archai.layout.facade_components import build_component
from archai.layout.facade_styles import STYLES


def derive_facade_inputs(storeys, models, *, side, storey_id,
                         opening_clearance_ft, component_specs, style):
    if side not in ('south','north','east','west') or style not in STYLES:
        raise ValueError('Unknown side or style')
    clearance=float(opening_clearance_ft)
    if not isfinite(clearance) or clearance<=0:
        raise ValueError('Explicit positive opening access clearance required')
    schedule=models[side]['schedule']
    levels={s['id']:s for s in schedule['storeys']}
    if storey_id not in levels:
        raise ValueError('Unknown target storey')
    spans=[]; keepouts=[]
    for direction,model in models.items():
        origin=model['projection_origin_ft']
        for floor in model['storeys']:
            level=levels[floor['id']]
            for a,b,depth in floor['visible_spans']:
                spans.append(dict(side=direction,storey_id=floor['id'],
                    u_min=a+origin,u_max=b+origin,
                    floor_ft=level['floor_ft'],ceiling_ft=level['ceiling_ft'],
                    plane_ft=depth if direction in ('south','west') else -depth))
    for s in storeys:
        heights=resolve_opening_levels(schedule,s['id'],s['openings'],s['opening_levels'])
        level=levels[s['id']]
        for o in s['openings']:
            if o.get('side') not in ('south','north','east','west'):
                continue
            x,z,X,Z=o['bounds']; h=heights[o['id']]
            # Expand in both plan directions: conservative access reservation.
            keepouts.append((x-clearance,level['floor_ft']+h['sill_ft'],
                z-clearance,X+clearance,level['floor_ft']+h['head_ft'],Z+clearance))
    if not 1<=len(spans)<=200 or len(keepouts)>500:
        raise ValueError('Derived facade geometry exceeds placement budget')
    anchors={}
    for kind in STYLES[style]:
        if kind not in component_specs:
            continue
        c=build_component(kind,**component_specs[kind])
        w,h=c['width_ft'],c['height_ft']
        candidates=[]
        for i,s in enumerate(spans):
            if s['side']!=side or s['storey_id']!=storey_id:
                continue
            if s['u_max']-s['u_min']<w or s['ceiling_ft']-s['floor_ft']<h:
                continue
            bottom=s['ceiling_ft']-h if kind in ('canopy','chajja') else s['floor_ft']
            candidates.append((-(s['u_max']-s['u_min']),i,bottom))
        if candidates:
            _,i,bottom=min(candidates)
            s=spans[i]
            anchors[kind]=[dict(span_index=i,preferred_u_ft=(s['u_min']+s['u_max']-w)/2,
                                bottom_ft=bottom)]
    return dict(facade_spans=spans,opening_keepouts=keepouts,anchors=anchors)
