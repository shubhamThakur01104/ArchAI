"""Select physical door openings for explicit room connections, in feet."""
from math import isfinite
from archai.layout.opening_geometry import cut_openings


def place_doors(walls_data, connections, *, entrance_room, room_ids, private_rooms=(), ensuite_owners=None, width_ft=3.0, end_clearance_ft=0.5):
    """Connections are room-ID pairs. Entrance is the root of the access graph.

    This stage places interior doors only; exterior entrance placement is separate.
    Privacy and ensuite ownership are explicit inputs, not inferred from names.
    """
    rooms=set(room_ids); private=set(private_rooms); owners=dict(ensuite_owners or {})
    if entrance_room not in rooms or (entrance_room in private and len(rooms) > 1) or entrance_room in owners or not private<=rooms or any(a not in rooms or b not in rooms or a==b for a,b in owners.items()):
        raise ValueError('Invalid room or privacy metadata')
    if not all(isfinite(v) and v>0 for v in (width_ft,end_clearance_ft)):
        raise ValueError('Invalid door dimensions')
    graph={r:set() for r in rooms}; specs=[]; seen=set()
    for a,b in connections:
        pair=frozenset((a,b))
        if a==b or not pair<=rooms or pair in seen: raise ValueError('Invalid or duplicate connection')
        seen.add(pair)
        if any(r in owners and owners[r]!=other for r,other in ((a,b),(b,a))): raise ValueError('Unauthorized ensuite access')
        candidates=[]
        for p in walls_data.get('partitions',[]):
            if set(p['room_ids'])!=pair: continue
            x,z,X,Z=p['bounds']; length=max(X-x,Z-z)
            if length>=width_ft+2*end_clearance_ft:
                candidates.append((length,p['id']))
        if not candidates: raise ValueError(f'No suitable partition for {a} / {b}')
        length,wall_id=sorted(candidates,key=lambda c:(-c[0],c[1]))[0]
        specs.append(dict(id=f'door_{len(specs)+1:03d}',wall_id=wall_id,kind='door',offset_ft=(length-width_ft)/2,width_ft=width_ft,style='single',swing=1))
        graph[a].add(b); graph[b].add(a)
    for target in rooms:
        allowed=rooms-(private-{target,owners.get(target)})-(set(owners)-{target})
        reached={entrance_room}; pending=[entrance_room]
        while pending:
            for n in graph[pending.pop()] & allowed - reached:
                reached.add(n); pending.append(n)
        if target not in reached: raise ValueError(f'No privacy-safe access to {target}')
    cut_openings(walls_data,specs)  # validate actual wall coverage before returning
    return specs
