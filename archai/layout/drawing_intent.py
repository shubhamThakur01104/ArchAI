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
    if len(by_id) == 1 and not owners:
        entry = entrance_room or next(iter(by_id))
        if entry not in by_id:
            raise ValueError('Unknown entrance room')
    elif entry not in public:
        raise ValueError('A non-private entrance room is required')

    # Ownership is supplied by the validated request; retain explicit room metadata
    # for callers that invoke this helper directly.
    for r in rooms:
        if r.get("bathroom_role") == "attached":
            owner = r.get("assigned_to") or r.get("attached_to_id")
            if not owner or (r["id"] in owners and owners[r["id"]] != owner):
                raise ValueError("Missing or conflicting ensuite owner")
            owners[r["id"]] = owner
    for bath, owner in owners.items():
        if bath not in by_id or owner not in by_id or not any(
            t in by_id[bath]["type"].lower() for t in ("bath", "toilet")
        ) or "bed" not in by_id[owner]["type"].lower():
            raise ValueError("Invalid ensuite ownership")

    def kind(rid):
        return by_id[rid]["type"].lower()

    def hub(rid):
        return any(t in kind(rid) for t in ("living", "corridor", "lobby", "foyer", "hallway", "passage"))

    def allowed(a, b):
        if a in owners or b in owners:
            return all(owners.get(r, other) == other for r, other in ((a,b),(b,a)))
        if a in private and b in private:
            return False
        if a in private or b in private:
            p, other = (a,b) if a in private else (b,a)
            if "kitchen" in kind(other):
                return False
            return hub(other)
        return True

    # Each partition contributes at most one undirected candidate per room pair.
    spans = {}
    for p in walls["partitions"]:
        a, b = sorted(p["room_ids"])
        x, z, X, Z = p["bounds"]
        span = max(X-x, Z-z)
        if a != b and span >= 4.0 and allowed(a,b):
            spans[a,b] = max(span, spans.get((a,b),0.0))

    # Connect public rooms first, then private leaves, then owned bathrooms.
    # Private rooms are never used as a bridge between public spaces.
    reached = {entry}
    connections = []
    for targets in (set(public)-{entry}, private-set(owners), set(owners)):
        remaining = targets-reached
        while remaining:
            candidates = []
            for (a,b), span in spans.items():
                for u,v in ((a,b),(b,a)):
                    if u in reached and v in remaining:
                        candidates.append((-span,u,v))
            if not candidates:
                raise ValueError("No privacy-safe physical door network for: "+", ".join(sorted(remaining)))
            _, u, v = min(candidates)
            connections.append((u,v))
            reached.add(v)
            remaining.remove(v)
    if reached != set(by_id):
        raise ValueError("Unreachable rooms: "+", ".join(sorted(set(by_id)-reached)))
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
    if len(by_id) == 1 and not owners:
        entry = entrance_room or next(iter(by_id))
        if entry not in by_id:
            raise ValueError('Unknown entrance room')
    elif entry not in public:
        raise ValueError('A non-private entrance room is required')

    for r in rooms:
        if r.get('bathroom_role') == 'attached':
            owner = r.get('assigned_to') or r.get('attached_to_id')
            if not owner or (r['id'] in owners and owners[r['id']] != owner):
                raise ValueError('Missing or conflicting ensuite owner')
            owners[r['id']] = owner
    walls = generate_walls(rooms, plot_width, plot_length, allowed_bounds=allowed_bounds)
    connections = _build_door_connections(
        rooms, plot_width, plot_length, walls, entrance_room, road_side,
        allowed_bounds, owners)

    by_id = {r['id']: r for r in rooms}
    private = {rid for rid, r in by_id.items()
               if any(t in r['type'].lower() for t in ('bed', 'bath', 'toilet'))}

    windows = {}
    furniture = []
    for rid, r in by_id.items():
        t = r['type'].lower()
        if any(k in t for k in ('bed', 'living', 'kitchen', 'dining', 'bath')):
            windows[rid] = 2.0 if 'bath' in t else 3.0
        items = [('bed', 5, 6.5), ('wardrobe', 4, 2)] if 'bed' in t else (
            [('sofa', 6, 2.5)] if 'living' in t else [('kitchen_counter', 6, 2), ('fridge', 2.5, 2.5)] if 'kitchen' in t else
            [('toilet', 1.5, 2.5), ('basin', 1.75, 1.5), ('shower', 2.5, 2.5)] if any(k in t for k in ('bath','toilet','washroom','wash_room','restroom')) else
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