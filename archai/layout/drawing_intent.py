"""Derive drawing inputs from solved physical partitions."""
from .wall_generator import generate_walls


def plan_drawing_inputs(rooms, plot_width, plot_length, *, entrance_room=None,
                        road_side=None, allowed_bounds=None, ownership=None):
    by_id = {r['id']: r for r in rooms}
    owners = dict(ownership or {})
    private = {rid for rid, r in by_id.items()
               if any(t in r['type'].lower() for t in ('bed', 'bath', 'toilet'))}
    public = [rid for rid in by_id if rid not in private and rid not in owners]
    entry = entrance_room or next((rid for rid in public if by_id[rid]['type'] in
        ('living', 'living_room', 'foyer', 'entrance_lobby')), public[0] if public else None)
    if entry not in public:
        raise ValueError('A non-private entrance room is required')
    walls = generate_walls(rooms, plot_width, plot_length, allowed_bounds=allowed_bounds)
    edges = []
    for p in walls['partitions']:
        a, b = p['room_ids']
        x,z,X,Z = p['bounds']
        span = max(X-x,Z-z)
        if span < 4.0 or (a in owners and owners[a] != b) or (b in owners and owners[b] != a):
            continue
        edges.append((a,b,span))
    # Public hubs can expand the tree; private rooms are terminal except owner-to-ensuite.
    reached = {entry}
    connections = []
    while True:
        choices = []
        for a,b,span in edges:
            for u,v in ((a,b),(b,a)):
                if u in reached and v not in reached and (u not in private or owners.get(v)==u):
                    choices.append((v in private, -span, u,v))
        if not choices:
            break
        _,_,u,v = min(choices)
        connections.append((u,v))
        reached.add(v)
    if reached != set(by_id):
        raise ValueError('No privacy-safe physical door network for: '+', '.join(sorted(set(by_id)-reached)))
    windows = {}
    furniture = []
    for rid,r in by_id.items():
        t = r['type'].lower()
        if any(k in t for k in ('bed','living','kitchen','dining','bath')):
            windows[rid] = 2.0 if 'bath' in t else 3.0
        items = [('bed',5,6.5),('wardrobe',4,2)] if 'bed' in t else (
            [('sofa',6,2.5)] if 'living' in t else [('counter',6,2)] if 'kitchen' in t else
            [('table',4,3)] if 'dining' in t else [])
        for i,(kind,w,l) in enumerate(items):
            furniture.append(dict(id=f'{rid}_f{i}',room_id=rid,kind=kind,width=w,length=l))
    aliases = {'front':'south','back':'north','left':'west','right':'east',
               'z=0':'south','x=0':'west',f'z={plot_length:g}':'north',f'x={plot_width:g}':'east'}
    side = aliases.get(str(road_side).lower(), str(road_side).lower()) if road_side else None
    if side is not None and side not in ('north','south','east','west'):
        raise ValueError('Unknown entrance boundary')
    return dict(entrance_room=entry, road_side=side, connections=connections,
                window_requests=windows, furniture_requests=furniture,
                private_rooms=private, ensuite_owners=owners)
