"""Logical plumbing connectivity in feet; no hydraulic or structural design."""
from math import isfinite


def build_plumbing_network(placed, plot_width, plot_length, *, tank_location, drain_location, tank_level='unspecified', plot_geometry=None, fixture_ports=None):
    """Require designer-selected endpoints; validate plan coordinates only."""
    if not all(isfinite(v) and v > 0 for v in (plot_width, plot_length)):
        raise ValueError('Invalid plot')
    from shapely.geometry import Point, Polygon, box
    survey = Polygon(plot_geometry.vertices) if plot_geometry is not None else box(0,0,plot_width,plot_length)
    if not survey.is_valid or survey.is_empty:
        raise ValueError('Invalid survey')
    ports = dict(fixture_ports or {})
    def point(p):
        x,z=map(float,p)
        if not all(map(isfinite,(x,z))) or not (0<=x<=plot_width and 0<=z<=plot_length):
            raise ValueError('Endpoint outside plot')
        if not survey.covers(Point(x,z)):
            raise ValueError('Endpoint outside actual survey')
        return (x,z)
    if tank_level not in ('roof','ground','underground','unspecified'):
        raise ValueError('Unknown tank level')
    nodes=[dict(id='system:tank',kind='tank',origin=point(tank_location),level=tank_level),dict(id='system:drain',kind='drain_endpoint',origin=point(drain_location))]
    edges=[]; ids={n['id'] for n in nodes}
    for f in placed:
        fid=f['id']; kind=f['kind']
        if fid in ids or kind not in ('toilet','sink','shower','kitchen_sink'):
            raise ValueError('Duplicate ID or unknown fixture')
        ids.add(fid); x,z,X,Z=f['bounds']
        if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z: raise ValueError('Invalid fixture bounds')
        footprint=box(x,z,X,Z)
        if not survey.covers(footprint) or not box(0,0,plot_width,plot_length).covers(footprint):
            raise ValueError('Fixture footprint outside plot')
        center=point(((x+X)/2,(z+Z)/2))
        supplied=ports.pop(fid,{})
        if not isinstance(supplied,dict) or set(supplied)-{'supply','drain'}:
            raise ValueError('Invalid fixture ports')
        inlet=point(supplied.get('supply',center))
        outlet=point(supplied.get('drain',center))
        if not all(footprint.covers(Point(p)) for p in (inlet,outlet)):
            raise ValueError('Fixture port outside reserved footprint')
        nodes.append(dict(id=fid,kind=kind,room_id=f['room_id'],origin=center,
                          supply_origin=inlet,drain_origin=outlet,
                          port_sources={k:'designer' if k in supplied else 'center_proxy'
                                        for k in ('supply','drain')}))
        edges.append(dict(source='system:tank',target=fid,kind='cold_supply_intent'))
        edges.append(dict(source=fid,target='system:drain',kind='soil_intent' if kind=='toilet' else 'waste_intent'))
    if ports:
        raise ValueError('Ports reference unknown or unplaced fixtures')
    return dict(nodes=nodes,associations=edges,survey_vertices_ft=list(survey.exterior.coords),survey_source='survey' if plot_geometry is not None else 'rectangular_plot',ports_engineering_verified=False,conceptual=True,requires_engineering_review=True,limitations=['Endpoints are designer-selected, not approved tank or sewer locations','Associations are not pipe routes; no slopes, vents, traps, sizing, pressure or backflow design','Tank support, capacity and access require professional assessment'])


def plan_supply_routes(network, *, corridors, obstacles=(), clearance_ft=0,
                       max_nodes=10000):
    """Route cold-water associations in one explicitly approved routing plane.

    Fixture centers and tank projection are conceptual endpoints, not verified
    pipe ports. Vertical connections and hydraulic design remain unresolved.
    Does not mutate the logical network or imply installation approval.
    """
    from archai.layout.service_routing import route_service
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    nodes = {n['id']: n for n in network['nodes']}
    if len(nodes) != len(network['nodes']) or 'system:tank' not in nodes:
        raise ValueError('Invalid plumbing network')
    corridors, obstacles = list(corridors), list(obstacles)
    _validate_survey_corridors(network,corridors)
    edges = [a for a in network['associations'] if a['kind']=='cold_supply_intent']
    if len(edges)>40:
        raise ValueError('Supply routing supports at most 40 fixture connections')
    seen=set()
    routes=[]
    for edge in edges:
        source,target=edge['source'],edge['target']
        if (source!='system:tank' or target not in nodes or target in seen
                or nodes[target]['kind'] not in ('toilet','sink','shower','kitchen_sink')):
            raise ValueError('Invalid or duplicate supply association')
        seen.add(target)
        route=route_service(nodes[source]['origin'],nodes[target].get('supply_origin',nodes[target]['origin']),
                            corridors=corridors,obstacles=obstacles,
                            clearance_ft=clearance_ft,max_nodes=max_nodes)
        routes.append(dict(source=source,target=target,kind='cold_supply',**route))
    expected={n['id'] for n in nodes.values()
              if n['kind'] in ('toilet','sink','shower','kitchen_sink')}
    if seen!=expected:
        raise ValueError('Missing supply associations')
    lines=[LineString(r['points']) for r in routes
           if r['status']=='routed' and len(r['points'])>=2]
    unresolved=[r['target'] for r in routes if r['status']!='routed']
    return dict(routes=routes,unresolved_fixture_ids=unresolved,
                status='partial' if unresolved and len(unresolved)<len(routes)
                else 'unresolved' if unresolved else 'routed' if routes else 'empty',
                total_path_length_ft=sum(r['length_ft'] for r in routes),
                unique_centerline_length_ft=unary_union(lines).length if lines else 0.0,
                conceptual=True,requires_engineering_review=True,
                construction_approval=False,hydraulics_verified=False,
                elevation_verified=False,shared_trunks_verified=False,
                limitations=['Plan-view centerlines only; coincident segments are not verified shared pipes',
                             'Fixture ports, risers, pressure, sizing, valves and backflow require engineering design'])


def plan_drainage_routes(network, *, corridors, obstacles=(), clearance_ft=0,
                         max_nodes=10000, invert_elevations_ft=None,
                         minimum_slopes=None):
    """Plan separate soil/waste centerlines and screen available gravity fall.

    Optional invert elevations use a common designer-supplied datum, keyed by
    fixture ID and system:drain. Minimum slopes are designer-supplied rise/run
    ratios keyed by soil/waste; no regulatory defaults are assumed.
    Endpoint fall screening is not verification of a continuous invert profile.
    """
    from archai.layout.service_routing import route_service
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    nodes = {n['id']: n for n in network['nodes']}
    if len(nodes)!=len(network['nodes']) or 'system:drain' not in nodes:
        raise ValueError('Invalid drainage network')
    kinds = {'toilet':'soil','sink':'waste','shower':'waste','kitchen_sink':'waste'}
    expected = {n['id'] for n in nodes.values() if n['kind'] in kinds}
    elevations = {k:float(v) for k,v in (invert_elevations_ft or {}).items()}
    slopes = {k:float(v) for k,v in (minimum_slopes or {}).items()}
    if set(elevations)- (expected | {'system:drain'}) or not all(
            isfinite(v) for v in elevations.values()):
        raise ValueError('Invalid invert elevations')
    if set(slopes)-{'soil','waste'} or not all(isfinite(v) and v>0 for v in slopes.values()):
        raise ValueError('Invalid minimum slopes')
    corridors, obstacles = list(corridors), list(obstacles)
    _validate_survey_corridors(network,corridors)
    edges = [a for a in network['associations'] if a['kind'] in ('soil_intent','waste_intent')]
    if len(edges)>40:
        raise ValueError('Drainage routing supports at most 40 fixture connections')
    seen=set()
    routes=[]
    for edge in edges:
        source,target=edge['source'],edge['target']
        if source not in expected or source in seen or target!='system:drain':
            raise ValueError('Invalid or duplicate drainage association')
        kind=kinds[nodes[source]['kind']]
        if edge['kind']!=kind+'_intent':
            raise ValueError('Drainage association kind mismatch')
        seen.add(source)
        route=route_service(nodes[source].get('drain_origin',nodes[source]['origin']),nodes[target]['origin'],
                            corridors=corridors,obstacles=obstacles,
                            clearance_ft=clearance_ft,max_nodes=max_nodes)
        fall=None
        required=None
        screening='unknown'
        length=route['length_ft']
        if route['status']=='routed' and length>0:
            if kind in slopes:
                required=length*slopes[kind]
            if source in elevations and target in elevations:
                fall=elevations[source]-elevations[target]
                if fall<=0 or (required is not None and fall<required):
                    screening='fail'
                elif required is not None:
                    screening='pass'
        routes.append(dict(source=source,target=target,kind=kind,**route,
                           available_fall_ft=fall,minimum_required_fall_ft=required,
                           endpoint_fall_screening=screening,
                           continuous_slope_verified=False))
    if seen!=expected:
        raise ValueError('Missing drainage associations')
    unresolved=[r['source'] for r in routes if r['status']!='routed']
    lengths={}
    for kind in ('soil','waste'):
        lines=[LineString(r['points']) for r in routes if r['kind']==kind
               and r['status']=='routed' and len(r['points'])>=2]
        lengths[kind]=unary_union(lines).length if lines else 0.0
    return dict(routes=routes,unresolved_fixture_ids=unresolved,
                status='partial' if unresolved and len(unresolved)<len(routes)
                else 'unresolved' if unresolved else 'routed' if routes else 'empty',
                total_path_length_ft=sum(r['length_ft'] for r in routes),
                unique_centerline_length_ft_by_kind=lengths,
                insufficient_fall_fixture_ids=[r['source'] for r in routes
                                               if r['endpoint_fall_screening']=='fail'],
                unknown_fall_fixture_ids=[r['source'] for r in routes
                                          if r['endpoint_fall_screening']=='unknown'],
                conceptual=True,requires_engineering_review=True,
                construction_approval=False,hydraulics_verified=False,
                elevation_verified=False,shared_trunks_verified=False,
                limitations=['Endpoint fall screening only; no continuous invert profile or verified junctions',
                             'No pipe sizing, vents, traps, cleanouts or sewer approval',
                             'Coincident soil/waste centerlines do not establish shared pipes'])


def _validate_survey_corridors(network,corridors):
    """Reject corridors crossing survey edges; do not infer service setbacks."""
    from shapely.geometry import Polygon, box
    vertices=network.get('survey_vertices_ft')
    if vertices is None:
        return  # Legacy logical networks have no survey evidence.
    survey=Polygon(vertices)
    if not survey.is_valid or survey.is_empty:
        raise ValueError('Invalid network survey')
    for bounds in corridors:
        x,z,X,Z=map(float,bounds)
        if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z:
            raise ValueError('Invalid corridor')
        if not survey.covers(box(x,z,X,Z)):
            raise ValueError('Routing corridor outside survey')
