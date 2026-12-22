"""Logical plumbing connectivity in feet; no hydraulic or structural design."""
from math import isfinite


def build_plumbing_network(placed, plot_width, plot_length, *, tank_location, drain_location, tank_level='unspecified'):
    """Require designer-selected endpoints; validate plan coordinates only."""
    if not all(isfinite(v) and v > 0 for v in (plot_width, plot_length)):
        raise ValueError('Invalid plot')
    def point(p):
        x,z=map(float,p)
        if not all(map(isfinite,(x,z))) or not (0<=x<=plot_width and 0<=z<=plot_length):
            raise ValueError('Endpoint outside plot')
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
        nodes.append(dict(id=fid,kind=kind,room_id=f['room_id'],origin=point(((x+X)/2,(z+Z)/2))))
        edges.append(dict(source='system:tank',target=fid,kind='cold_supply_intent'))
        edges.append(dict(source=fid,target='system:drain',kind='soil_intent' if kind=='toilet' else 'waste_intent'))
    return dict(nodes=nodes,associations=edges,conceptual=True,requires_engineering_review=True,limitations=['Endpoints are designer-selected, not approved tank or sewer locations','Associations are not pipe routes; no slopes, vents, traps, sizing, pressure or backflow design','Tank support, capacity and access require professional assessment'])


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
        route=route_service(nodes[source]['origin'],nodes[target]['origin'],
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
