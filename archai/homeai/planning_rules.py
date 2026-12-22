"""Residential planning defaults, distinct from statutory requirements."""
from collections import deque

HUBS=("living","corridor","lobby","foyer","hallway","passage","family_lounge","hall")
BATHS=("bath","toilet","washroom","wash_room","restroom","wc","powder")


def zone(room):
    t=str(room.get("type","")).lower().replace(" ","_")
    if any(k in t for k in BATHS): return "sanitary"
    if "bed" in t: return "private"
    if "kitchen" in t: return "kitchen"
    if any(k in t for k in ("temple","pooja","puja","prayer")): return "temple"
    if any(k in t for k in HUBS): return "hub"
    if any(k in t for k in ("store","utility","laundry")): return "service"
    return "other"


def can_connect(a,b,rooms,owners):
    if a==b or a not in rooms or b not in rooms: return False
    za,zb=zone(rooms[a]),zone(rooms[b])
    if "sanitary" in (za,zb) and any(z in ("kitchen","temple") for z in (za,zb)):
        return False
    if a in owners or b in owners:
        return all(owners.get(r,other)==other for r,other in ((a,b),(b,a)))
    za,zb=zone(rooms[a]),zone(rooms[b])
    if za in ("private","sanitary") or zb in ("private","sanitary"):
        return (za=="hub" or zb=="hub")
    return True


def can_transit(room):
    return zone(room) not in ("private","sanitary","kitchen","service")


def validate_access_graph(rooms, connections, entry, owners=None):
    owners=dict(owners or {})
    by_id={r["id"]:r for r in rooms}
    errors=[]
    if entry not in by_id:
        return ["Unknown entrance room"]
    if len(by_id)>1 and not can_transit(by_id[entry]):
        errors.append("Main entrance cannot require private or service transit")
    graph={rid:set() for rid in by_id}
    for a,b in connections:
        if not can_connect(a,b,by_id,owners):
            errors.append(f"Forbidden direct access: {a} / {b}")
            continue
        graph[a].add(b); graph[b].add(a)
    for bath,owner in owners.items():
        if bath not in graph or owner not in graph or zone(by_id[bath])!="sanitary" or zone(by_id[owner])!="private" or graph[bath]!={owner}:
            errors.append(f"Invalid exclusive bathroom access: {bath}")
    reached={entry}
    queue=deque([entry])
    while queue:
        a=queue.popleft()
        for b in sorted(graph[a]):
            if b in reached: continue
            if not can_transit(by_id[a]) and owners.get(b)!=a: continue
            reached.add(b); queue.append(b)
    errors.extend(f"No permitted circulation path: {rid}" for rid in sorted(set(by_id)-reached))
    return errors
