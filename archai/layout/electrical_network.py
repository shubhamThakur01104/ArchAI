"""Conceptual electrical associations, not circuits or physical cable routes."""
from math import isfinite


def plan_network(rooms, fixtures, board_room, board_origin):
    """Use a designer-selected board location and group fixture associations."""
    rooms=list(rooms); fixtures=list(fixtures)
    by_id={r['id']:r for r in rooms}
    if len(by_id)!=len(rooms) or board_room not in by_id:
        raise ValueError('Unknown board room or duplicate room IDs')
    def inside(r,p):
        x,z=p
        return all(map(isfinite,(x,z))) and r['x']<=x<=r['x']+r['width'] and r['z']<=z<=r['z']+r['length']
    if not inside(by_id[board_room],board_origin): raise ValueError('Board outside selected room')
    if len({f['id'] for f in fixtures})!=len(fixtures) or any(f['id']=='distribution_board' for f in fixtures): raise ValueError('Duplicate fixture IDs')
    groups={}; unassigned=[]
    for f in fixtures:
        rid=f['room_id']; kind=f['kind']
        if rid not in by_id or not inside(by_id[rid],f['origin']): raise ValueError('Fixture outside room')
        if kind not in ('light','fan','switch','socket'): raise ValueError('Unknown fixture kind')
        groups.setdefault(rid,{}).setdefault(kind,[]).append(f['id'])
    associations=[]
    for rid,g in groups.items():
        loads=g.get('light',[])+g.get('fan',[])
        switches=g.get('switch',[])
        if len(switches)==1:
            associations.extend(dict(source=switches[0],target=t,kind='control_intent') for t in loads)
        else: unassigned.extend(loads)
        associations.extend(dict(source='distribution_board',target=t,kind='supply_intent') for t in loads+g.get('socket',[]))
    return dict(board=dict(id='distribution_board',room_id=board_room,origin=tuple(board_origin)),groups=groups,associations=associations,unassigned_controls=unassigned,conceptual=True,requires_engineering_review=True,limitations=['Associations are not cable routes or circuit assignments','Board location supplied by designer; working clearance and suitability not validated','No load sizing, protection, earthing or wet-zone compliance'])


def plan_electrical_routes(network, fixtures, *, corridors, obstacles=(),
                           clearance_ft=0, max_nodes=10000,
                           load_watts=None, circuit_assignments=None):
    """Route logical supply/control links and summarize explicit circuit groups.

    Assignments map load fixture IDs to designer-selected circuit IDs.
    Loads are explicit connected watts, not demand or breaker ratings.
    Missing assignments and ratings remain unknown; no automatic sizing.
    """
    from archai.layout.service_routing import route_service
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    fixtures=list(fixtures)
    board=network['board']
    by_id={f['id']:f for f in fixtures}
    if len(by_id)!=len(fixtures) or board['id'] in by_id:
        raise ValueError('Duplicate electrical node ID')
    if any(f['kind'] not in ('light','fan','socket','switch') for f in fixtures):
        raise ValueError('Unknown fixture kind')
    loads={fid for fid,f in by_id.items() if f['kind']!='switch'}
    watts={k:float(v) for k,v in (load_watts or {}).items()}
    assignments=dict(circuit_assignments or {})
    if set(watts)-loads or any(not isfinite(v) or v<0 for v in watts.values()):
        raise ValueError('Invalid connected load')
    if set(assignments)-loads or any(not isinstance(v,str) or not v.strip()
                                     for v in assignments.values()):
        raise ValueError('Invalid circuit assignment')
    points={fid:f['origin'] for fid,f in by_id.items()}
    points[board['id']]=board['origin']
    corridors,obstacles=list(corridors),list(obstacles)
    edges=list(network['associations'])
    if len(edges)>80:
        raise ValueError('Electrical routing supports at most 80 associations')
    seen=set()
    supplied=set()
    controlled=set()
    routes=[]
    for edge in edges:
        source,target,kind=edge['source'],edge['target'],edge['kind']
        key=(source,target,kind)
        if key in seen or source not in points or target not in loads:
            raise ValueError('Invalid or duplicate electrical association')
        seen.add(key)
        if kind=='supply_intent':
            if source!=board['id'] or target in supplied:
                raise ValueError('Invalid supply association')
            supplied.add(target)
        elif kind=='control_intent':
            if (source not in by_id or by_id[source]['kind']!='switch'
                    or by_id[target]['kind'] not in ('light','fan')
                    or target in controlled
                    or by_id[source]['room_id']!=by_id[target]['room_id']):
                raise ValueError('Invalid control association')
            controlled.add(target)
        else:
            raise ValueError('Unknown association kind')
        route=route_service(points[source],points[target],corridors=corridors,
                            obstacles=obstacles,clearance_ft=clearance_ft,
                            max_nodes=max_nodes)
        routes.append(dict(source=source,target=target,kind=kind,
                           circuit_id=assignments.get(target),**route))
    if supplied!=loads:
        raise ValueError('Missing supply associations')
    circuits=[]
    for cid in sorted(set(assignments.values())):
        members=sorted(fid for fid,c in assignments.items() if c==cid)
        missing=[fid for fid in members if fid not in watts]
        circuits.append(dict(id=cid,fixture_ids=members,
                             known_connected_watts=sum(watts.get(fid,0) for fid in members),
                             missing_load_ids=missing,
                             connected_watts=None if missing else sum(watts[fid] for fid in members),
                             protection_verified=False))
    unresolved=[dict(source=r['source'],target=r['target'],kind=r['kind'])
                for r in routes if r['status']!='routed']
    lines=[LineString(r['points']) for r in routes
           if r['status']=='routed' and len(r['points'])>=2]
    missing_loads=sorted(loads-set(watts))
    return dict(routes=routes,circuits=circuits,unresolved_connections=unresolved,
                status='partial' if unresolved and len(unresolved)<len(routes)
                else 'unresolved' if unresolved else 'routed' if routes else 'empty',
                unassigned_circuit_fixture_ids=sorted(loads-set(assignments)),
                unassigned_control_fixture_ids=sorted(
                    {fid for fid in loads if by_id[fid]['kind'] in ('light','fan')}-controlled),
                missing_load_ids=missing_loads,
                known_connected_watts=sum(watts.values()),
                connected_watts=None if missing_loads else sum(watts.values()),
                total_path_length_ft=sum(r['length_ft'] for r in routes),
                unique_centerline_length_ft=unary_union(lines).length if lines else 0.0,
                conceptual=True,requires_engineering_review=True,
                construction_approval=False,elevation_verified=False,
                circuit_design_verified=False,
                limitations=['Supply/control paths are conceptual projections, not conductor topology',
                             'Circuit membership and connected watts are designer inputs; no demand, voltage drop, breaker, conductor, earthing or wet-zone design',
                             'Coincident paths are not verified shared conduits or cable quantities'])
