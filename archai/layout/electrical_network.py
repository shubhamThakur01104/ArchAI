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
    if len({f['id'] for f in fixtures})!=len(fixtures): raise ValueError('Duplicate fixture IDs')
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
