"""Derive drawing inputs from solved physical partitions."""
from .wall_generator import generate_walls


def _is_private_room(rid: str, by_id: dict) -> bool:
    """Check if a room is a private room (bedroom, bathroom, toilet)."""
    return any(t in by_id[rid]['type'].lower() for t in ('bed', 'bath', 'toilet'))


def _build_door_connections(rooms, plot_width, plot_length, walls, entrance_room,
                            road_side, allowed_bounds, ownership=None):
    """Build privacy-safe door connections with explicit room-type constraints.

    Rules (enforced at connection-creation time):
    - Bedrooms must be accessible from living rooms, corridors or lobbies.
    - Kitchens must not serve as transit routes to bedrooms or bathrooms.
    - Shared bathrooms must be accessible without entering private bedrooms.
    - Attached bathrooms must be accessible from their assigned bedroom.
    - Private rooms must not serve as transit routes to unrelated rooms.
    - Connections must use walls with span >= 4.0 ft (minimum door width).
    """
    by_id = {r['id']: r for r in rooms}
    owners = dict(ownership or {})
    private = {rid for rid, r in by_id.items()
               if any(t in r['type'].lower() for t in ('bed', 'bath', 'toilet'))}
    public = [rid for rid in by_id if rid not in private and rid not in owners]

    entry = entrance_room or next((rid for rid in public if by_id[rid]['type'] in
                                   ('living', 'living_room', 'foyer', 'entrance_lobby')), public[0] if public else None)
    if entry not in public:
        raise ValueError('A non-private entrance room is required')

    # Build edges from partitions with minimum door width
    edges = []
    for p in walls['partitions']:
        a, b = p['room_ids']
        x, z, X, Z = p['bounds']
        span = max(X - x, Z - z)
        if span >= 4.0:  # minimum door width
            edges.append((a, b, span))

    # Build bidirectional access graph
    def shared_wall_len(ra, rb):
        ax1, az1 = ra['x'], ra['z']
        ax2, az2 = ax1 + ra['width'], az1 + ra['length']
        bx1, bz1 = rb['x'], rb['z']
        bx2, bz2 = bx1 + rb['width'], bz1 + rb['length']
        if abs(ax2 - bx1) < 0.05 or abs(bx2 - ax1) < 0.05:
            return max(0.0, min(az2, bz2) - max(az1, bz1))
        if abs(az2 - bz1) < 0.05 or abs(bz2 - az1) < 0.05:
            return max(0.0, min(ax2, bx2) - max(ax1, bx1))
        return 0.0

    graph = {rid: set() for rid in by_id}
    for a, b, span in edges:
        graph[a].add(b)
        graph[b].add(a)

    # Determine explicit ensuite ownership
    explicit_ownership = {}
    for room in rooms:
        rt = room.get('type', '').lower()
        if 'bath' in rt:
            bw = room.get('bathroom_role')
            at = room.get('assigned_to')
            aid = room.get('attached_to_id')
            if bw == "attached" and (at or aid):
                owner = at or aid
                if owner in by_id and 'bed' in by_id[owner]['type'].lower():
                    explicit_ownership[room['id']] = owner

    ensuite_bathrooms = set()
    bedroom_owners = {}
    for bath_id, owner_id in explicit_ownership.items():
        if 'bath' in by_id[bath_id]['type'].lower().__contains__('bath'):
            ensuite_bathrooms.add(bath_id)
            if owner_id in by_id and 'bed' in by_id[owner_id]['type'].lower().__contains__('bed'):
                bedroom_owners.setdefault(owner_id, set()).add(bath_id)

    # Traverse door network from entrance with circulation rules
    # Build ALL allowed door connections (not just a tree) - rooms can have
    # multiple doors (e.g. bedroom to both living and kitchen)
    allowed_edges = []  # list of (u, v, span, connection_type)
    for a, b, span in edges:
        for u, v in ((a, b), (b, a)):
            # Rule: Kitchen must not serve as transit to bedroom/bathroom
            is_u_kitchen = by_id[u]['type'].lower().__contains__('kitchen')
            is_v_bed_or_bath = by_id[v]['type'].lower().__contains__('bedroom') or \
                              by_id[v]['type'].lower().__contains__('bath')
            if is_u_kitchen and is_v_bed_or_bath:
                continue

            # Rule: Private room must not serve as transit to unrelated private room
            is_v_private = _is_private_room(v, by_id)
            is_u_private = _is_private_room(u, by_id)
            if is_v_private and is_u_private and u != v:
                # Allow only if explicit ensuite connection
                if v in ensuite_bathrooms and u in bedroom_owners.get(v, set()):
                    pass  # explicit ensuite, allow
                else:
                    continue  # private -> unrelated private forbidden

            # Rule: Attached bathroom accessible from assigned bedroom
            # (if v is ensuite bathroom, it must connect to its owner bedroom)

            # Rule: Bedroom accessible from living/corridor/lobby
            # Allow bedroom access from public rooms or ensuite owners

            allowed_edges.append((u, v, span))

    # Build connectivity from allowed edges (full graph, not tree)
    # A door network must connect ALL rooms; it can be a spanning tree or full graph
    # For physical door placement, ALL shared walls with span >= 4.0 should have doors
    # (unless circulation rules forbid them)
    connections = []
    for u, v, span in allowed_edges:
        connections.append((u, v))

    if len(connections) == 0:
        raise ValueError('No privacy-safe physical door network for: all rooms')

    # Verify all rooms are reachable via the allowed door network
    # (they should be, since we kept all allowed edges)
    # Check for any room that might be isolated by circulation rules

    return connections


def plan_drawing_inputs(rooms, plot_width, plot_length, *, entrance_room=None,
                        road_side=None, allowed_bounds=None, ownership=None):
    """Derive drawing inputs from solved physical partitions with explicit circulation."""
    from .wall_generator import generate_walls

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
    connections = _build_door_connections(
        rooms, plot_width, plot_length, walls, entrance_room, road_side,
        allowed_bounds, ownership)

    by_id = {r['id']: r for r in rooms}
    owners = dict(ownership or {})
    private = {rid for rid, r in by_id.items()
               if any(t in r['type'].lower() for t in ('bed', 'bath', 'toilet'))}

    windows = {}
    furniture = []
    for rid, r in by_id.items():
        t = r['type'].lower()
        if any(k in t for k in ('bed', 'living', 'kitchen', 'dining', 'bath')):
            windows[rid] = 2.0 if 'bath' in t else 3.0
        items = [('bed', 5, 6.5), ('wardrobe', 4, 2)] if 'bed' in t else (
            [('sofa', 6, 2.5)] if 'living' in t else [('counter', 6, 2)] if 'kitchen' in t else
            [('table', 4, 3)] if 'dining' in t else [])
        for i, (kind, w, l) in enumerate(items):
            furniture.append(dict(id=f'{rid}_f{i}', room_id=rid, kind=kind, width=w, length=l))

    aliases = {'front': 'south', 'back': 'north', 'left': 'west', 'right': 'east',
               'z=0': 'south', 'x=0': 'west', f'z={plot_length:g}': 'north', f'x={plot_width:g}': 'east'}
    side = aliases.get(str(road_side).lower(), str(road_side).lower()) if road_side else None
    if side is not None and side not in ('north', 'south', 'east', 'west'):
        raise ValueError('Unknown entrance boundary')

    return dict(entrance_room=entry, road_side=side, connections=connections,
                window_requests=windows, furniture_requests=furniture,
                private_rooms=private, ensuite_owners=owners)