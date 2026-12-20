"""Project rules, not statutory compliance. Inspect generated opening geometry."""
from archai.layout.opening_geometry import intersection

def verify_architectural_rules(report, original, cut, *, entrance_room, private_rooms, ensuite_owners, window_required):
    checks={}
    def record(key, errors, scope):
        checks[key]=dict(status="fail" if errors else "pass",issues=errors,scope=scope)
    def unknown(key, reason):
        checks[key]=dict(status="unverified",issues=[reason])
    rooms={r["id"]:r for r in report["rooms"]}
    graph={r:set() for r in rooms}
    targets={w["id"]:w for w in original["walls"]+original.get("partitions",[])}
    bad=[]; window_bad=[]; kitchen_bad=[]
    kitchen={r for r,v in rooms.items() if "kitchen" in v["type"].lower()}
    bedrooms={r for r,v in rooms.items() if "bed" in v["type"].lower()}
    baths={r for r,v in rooms.items() if any(t in v["type"].lower() for t in ("bath","toilet"))}
    owners=dict(ensuite_owners or {})
    private=set(private_rooms)|bedrooms|baths
    for o in report["openings"]:
        host=targets.get(o["wall_id"])
        if host is None or any(intersection(o["bounds"],w["bounds"]) for w in cut["walls"]):
            bad.append(o["id"])
            if o["kind"]=="window": window_bad.append(o["id"])
            continue
        ids=host["room_ids"]
        if o["kind"]=="window":
            if host["kind"]!="exterior": window_bad.append(o["id"])
        elif len(ids)==2 and all(r in graph for r in ids):
            a,b=ids
            graph[a].add(b); graph[b].add(a)
            if (a in kitchen and b in bedrooms|baths) or (b in kitchen and a in bedrooms|baths):
                kitchen_bad.append(o["id"])
        elif o["id"]!="main_entrance":
            bad.append(o["id"])
    entry_ok=any(o["id"]=="main_entrance" and o["kind"]=="door" and o["id"] not in bad and targets[o["wall_id"]]["room_ids"]==[entrance_room] for o in report["openings"])
    def reachable(target, allowed):
        if not entry_ok or entrance_room not in allowed: return False
        seen={entrance_room}; queue=[entrance_room]
        while queue:
            for n in graph[queue.pop()] & allowed - seen:
                seen.add(n); queue.append(n)
        return target in seen
    public=set(rooms)-private-kitchen
    record("ARC-001",kitchen_bad,"Kitchen/private door edges")
    record("ARC-002",[r for r in baths-set(owners) if not reachable(r,public|{r})],"Shared bathroom public access")
    record("ARC-003",[r for r,b in owners.items() if r not in baths or b not in bedrooms or graph.get(r)!= {b}],"Exclusive ensuite ownership")
    hubs={r for r,v in rooms.items() if any(t in v["type"].lower() for t in ("living","lobby","corridor","hall"))}
    record("ARC-004",[r for r in bedrooms if (len(rooms)>1 and not graph[r]&hubs) or not reachable(r,public|{r})],"Bedroom access from public hubs")
    record("ARC-005",[r for r in rooms if not reachable(r,public|{r}|({owners[r]} if r in owners else set()))],"Privacy-safe access to every room")
    record("ARC-006",bad+([] if entry_ok else ["Missing valid entrance"]),"Model wall cuts only; DXF wall faces and swing require visual review")
    record("ARC-007",window_bad,"Model exterior window cuts only")
    unknown("ARC-008","DXF junction and thickness visual audit not implemented")
    unknown("ARC-009","Intentional voids and space efficiency not classified")
    record("ARC-010",list(report["collisions"])+list(report["circulation"]["unreachable_rooms"]),"Existing collision and sampled circulation diagnostics")
    unknown("ARC-011","Room geometry verified separately; dimension text and readability not verified")
    missing=set(window_required)-{o["room_id"] for o in report["openings"] if o["kind"]=="window" and o["id"] not in window_bad}
    if missing: record("ARC-012",sorted(missing),"Requested windows missing")
    else: unknown("ARC-012","Requested windows present; ventilation performance and local code unverified")
    failed=[k for k,v in checks.items() if v["status"]=="fail"]
    return dict(checks=checks,failed=failed,unverified=[k for k,v in checks.items() if v["status"]=="unverified"],requires_review=True,known_violations=bool(failed),scope="Project defaults; not statutory or visual certification")
