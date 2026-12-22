"""Advisory Shapely coordination of existing structural drafting candidates."""
from shapely.geometry import box
from archai.layout.structural_geometry import rectangle


def audit_structural_coordination(structure, *, architectural_openings, plot_geometry=None):
    """Check column footprints against realized openings; beams need elevation review."""
    openings=list(architectural_openings)
    if len(openings)>500 or len(structure['columns'])>400:
        raise ValueError('Coordination budget exceeded')
    reserved=[]
    for opening in openings:
        if opening['kind'] not in ('door','window'):
            raise ValueError('Expected realized door or window')
        reserved.append((opening['id'],box(*rectangle(opening['bounds']))))
    issues=[]
    for column in structure['columns']:
        shape=box(*rectangle(column['bounds']))
        for oid,opening in reserved:
            if shape.intersection(opening).area>1e-9:
                issues.append(dict(kind='column_opening_overlap',column_id=column['id'],opening_id=oid))
    if plot_geometry is not None:
        for group in ('columns','beams','footings'):
            for item in structure[group]:
                x,z,X,Z=rectangle(item['bounds'])
                if not plot_geometry.contains_rectangle(x,z,X-x,Z-z):
                    issues.append(dict(kind='outside_survey_envelope',member_id=item['id']))
        x,z,X,Z=rectangle(structure['slab']['bounds'])
        if not plot_geometry.contains_rectangle(x,z,X-x,Z-z):
            issues.append(dict(kind='outside_survey_envelope',member_id='slab'))
    return dict(issues=issues,status='conflicts' if issues or structure['issues'] else 'review_required',
                survey_checked=plot_geometry is not None,opening_count=len(openings),
                beam_opening_elevation_verified=False,structural_safety_verified=False,
                requires_engineering_review=True,construction_approval=False)
