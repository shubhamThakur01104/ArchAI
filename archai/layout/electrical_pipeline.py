"""Compose conceptual electrical planning; CAD export is explicitly opt-in."""
from pathlib import Path
from archai.layout.electrical_placement import place_electrical
from archai.layout.wall_electrical import place_wall_electrical
from archai.layout.electrical_network import plan_network


def build_electrical_plan(drawing_report, *, board_room, board_origin,
                          fan_rooms=(), socket_requests=None, switch_rooms=None,
                          light_area_ft2=100, clearance_ft=.5, grid_ft=.25,
                          base_dxf=None, output_dxf=None, show_associations=False, routing=None):
    """Use an architectural pipeline report without modifying its geometry.

    By default return only planning data. Supply both DXF paths to request
    an editable overlay. Board location is designer-selected. All results
    require professional engineering review before installation.
    """
    if (base_dxf is None) != (output_dxf is None):
        raise ValueError('Supply both DXF paths or neither')
    if base_dxf is not None and Path(base_dxf).resolve() == Path(output_dxf).resolve():
        raise ValueError('Electrical output must differ from architectural source')
    rooms = list(drawing_report['rooms'])
    openings = list(drawing_report['openings'])
    furniture = list(drawing_report['furniture']['placed'])
    ceiling = place_electrical(rooms, light_area_ft2=light_area_ft2,
                               fan_rooms=fan_rooms)
    if switch_rooms is None:
        switch_rooms = sorted({f['room_id'] for f in ceiling['fixtures']})
    wall = place_wall_electrical(rooms, openings, furniture,
                                 socket_requests=socket_requests,
                                 switch_rooms=switch_rooms,
                                 clearance_ft=clearance_ft, grid_ft=grid_ft)
    fixtures = ceiling['fixtures'] + wall['fixtures']
    network = plan_network(rooms, fixtures, board_room, board_origin)
    issues = []
    from archai.layout.door_collision import swing_bounds
    bx,by=map(float,board_origin)
    board_box=(bx-.4,by-.25,bx+.4,by+.25)
    from archai.layout.opening_geometry import intersection
    room=next(r for r in rooms if r['id']==board_room)
    if not (room['x']<=board_box[0] and room['z']<=board_box[1] and board_box[2]<=room['x']+room['width'] and board_box[3]<=room['z']+room['length']):
        issues.append('Distribution board envelope extends outside selected room')
    if any(intersection(board_box,b) for o in openings if o['kind']=='door' for b in [o['bounds'], *swing_bounds(o)]):
        issues.append('Distribution board conflicts with doorway or swing; relocate before acceptance')
    if any(intersection(board_box,f['bounds']) for f in furniture):
        issues.append('Distribution board conflicts with furniture; relocate before acceptance')
    if drawing_report.get('requires_review'):
        issues.append('Architectural drawing has unresolved issues')
    if wall['unplaced']:
        issues.append('Requested wall fixtures could not be placed')
    if network['unassigned_controls']:
        issues.append('Ceiling fixtures lack an unambiguous control assignment')
    counts = {kind: sum(f['kind'] == kind for f in fixtures)
              for kind in ('light', 'fan', 'switch', 'socket')}
    route_report = None
    if routing is not None:
        from archai.layout.electrical_network import plan_electrical_routes
        route_report=plan_electrical_routes(network,fixtures,**routing)
        if route_report['unresolved_connections'] or route_report['unassigned_circuit_fixture_ids'] or route_report['missing_load_ids']:
            issues.append('Electrical routing or circuit inputs incomplete')
    export = None
    if base_dxf is not None:
        from archai.layout.electrical_export import export_electrical_dxf
        export = export_electrical_dxf(base_dxf, output_dxf, fixtures, network,
                                       show_associations=show_associations)
    return dict(fixtures=fixtures, fixture_counts=counts, network=network, routing=route_report,
                unplaced=wall['unplaced'], issues=issues,
                requires_review=bool(issues), conceptual=True,
                requires_engineering_review=True, export=export,
                limitations=list(dict.fromkeys(ceiling['limitations'] +
                                               wall['limitations'] + network['limitations'])))
