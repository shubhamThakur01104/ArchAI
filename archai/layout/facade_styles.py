"""Advisory style recipes; dimensions and clearances are designer inputs."""
from math import isfinite
from archai.layout.facade_placement import propose_facade_components

STYLES={
    'modern': ('vertical_fins','canopy','cladding'),
    'minimalist': ('canopy','cladding'),
    'traditional': ('pillar','chajja','cladding'),
    'luxury': ('vertical_fins','pillar','canopy','cladding'),
    'economical': ('chajja',),
}


def propose_style_options(*, styles, facade_spans, opening_keepouts,
                          allowed_bounds, component_specs, anchors,
                          structural_keepouts=(), plot_geometry=None):
    """Generate independent alternatives from explicit component specifications.

    anchors maps component kind to a list of designer-approved candidate
    targets: span_index, preferred_u_ft, bottom_ft. component_specs maps
    kind to build_component dimensions. No inferred sizes or cost claims.
    """
    if not 1<=len(styles)<=len(STYLES) or len(set(styles))!=len(styles):
        raise ValueError('Unique style selection required')
    if any(s not in STYLES for s in styles):
        raise ValueError('Unknown facade style')
    if not 1<=len(facade_spans)<=200:
        raise ValueError('Invalid facade spans')
    options=[]
    for style in styles:
        requests=[]; missing=[]
        for kind in STYLES[style]:
            if kind not in component_specs or not anchors.get(kind):
                missing.append(kind)
                continue
            spec=dict(component_specs[kind])
            if 'kind' in spec:
                raise ValueError('Component kind is selected by recipe')
            for index,target in enumerate(anchors[kind]):
                if len(requests)>=50:
                    raise ValueError('Style request budget exceeded')
                span_index=target['span_index']
                if type(span_index) is not int or not 0<=span_index<len(facade_spans):
                    raise ValueError('Invalid target span')
                span=facade_spans[span_index]
                preferred=float(target['preferred_u_ft'])
                bottom=float(target['bottom_ft'])
                if not all(map(isfinite,(preferred,bottom))):
                    raise ValueError('Invalid target coordinates')
                requests.append(dict(id=f'{style}:{kind}:{index}',side=span['side'],
                    component=dict(spec,kind=kind),span_index=span_index,
                    preferred_u_ft=preferred,bottom_ft=bottom))
        result=propose_facade_components(requests,facade_spans=facade_spans,
            opening_keepouts=opening_keepouts,allowed_bounds=allowed_bounds,
            structural_keepouts=structural_keepouts,plot_geometry=plot_geometry)
        complete=bool(requests) and not missing and not result['unresolved']
        options.append(dict(style=style,recipe=list(STYLES[style]),
            missing_component_inputs=missing,requested_count=len(requests),
            placed_count=len(result['placed']),placement=result,
            status='proposed' if complete else 'incomplete',
            requires_review=True))
    return dict(options=options,conceptual=True,requires_review=True,
        limitations=['Style recipes are illustrative, not architectural standards',
                     'No automatic target extraction or dimension selection',
                     'Economical is a simple component recipe, not a verified cost estimate',
                     'No aesthetic ranking, materials, rendering or structural approval'])
