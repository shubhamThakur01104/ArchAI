"""Bounded room-order exploration; no schedule changes or CAD exports."""
from copy import deepcopy
from hashlib import sha256
from itertools import islice
from math import isfinite
from time import monotonic
from .production_solver_adapter import solve_program

def generate_candidates(rooms, requirements, *, solver_options,
                        max_attempts=4, max_candidates=4, total_seconds=30):
    if type(max_attempts) is not int or not 1<=max_attempts<=8:
        raise ValueError("Invalid attempt limit")
    if type(max_candidates) is not int or not 1<=max_candidates<=max_attempts:
        raise ValueError("Invalid candidate limit")
    if isinstance(total_seconds,bool) or not isinstance(total_seconds,(int,float)) or not isfinite(total_seconds) or total_seconds<=0:
        raise ValueError("Invalid time budget")
    rooms=deepcopy(list(rooms)); requirements=deepcopy(list(requirements))
    if not rooms: raise ValueError("Empty schedule")
    options=deepcopy(solver_options)
    per_attempt=options.pop("max_time_seconds",10)
    options.setdefault("portfolio_limit",min(4,max_candidates))
    if isinstance(per_attempt,bool) or not isinstance(per_attempt,(int,float)) or not isfinite(per_attempt) or per_attempt<=0:
        raise ValueError("Invalid per-attempt budget")
    ids=[r["id"] for r in rooms]
    if len(set(ids))!=len(ids): raise ValueError("Duplicate room IDs")
    orders=[rooms,sorted(rooms,key=lambda r:(-r["width"]*r["length"],r["id"])),
            sorted(rooms,key=lambda r:(r["width"]*r["length"],r["id"])),
            list(reversed(rooms))]
    orders.extend(rooms[i:]+rooms[:i] for i in range(1,min(len(rooms),8)))
    deadline=monotonic()+total_seconds
    seen_orders=set(); seen_geometry=set(); candidates=[]; attempts=[]
    stop="orders_exhausted"
    for order in orders:
        signature=tuple(r["id"] for r in order)
        if signature in seen_orders: continue
        if len(attempts)>=max_attempts: stop="attempt_limit"; break
        if len(candidates)>=max_candidates: stop="candidate_limit"; break
        remaining=deadline-monotonic()
        if remaining<=0: stop="time_budget"; break
        seen_orders.add(signature)
        result=solve_program(order,requirements,max_time_seconds=min(per_attempt,remaining),**options)
        attempt=dict(order=list(signature),status=result["status"],blockers=result["blockers"])
        solver_result = result.get("solver_result") or {}
        attempt["solver_diagnostics"] = {key: deepcopy(solver_result[key])
            for key in ("status", "solve_time", "validation", "adjacency_validation", "topology_attempts")
            if key in solver_result}
        attempts.append(attempt)
        if result["status"]=="blocked": stop="program_blocked"; break
        if result["status"]!="candidate_pending_opening_validation": continue
        variants=[dict(rooms=solver_result["rooms"],topology_family=None)]+solver_result.get("portfolio",[])
        attempt["candidate_ids"]=[]
        for variant in variants:
            if len(candidates)>=max_candidates: break
            placed=variant["rooms"]
            added=solver_result.get("auto_added_rooms", [])
            expected=rooms+added
            from ..layout.validator import validate_room_dimensions, validate_physical_geometry
            from .candidate_contract import SolvedRect, shared_wall_overlap
            from .planning_rules import zone
            errors=validate_room_dimensions(placed,expected)["errors"]+validate_physical_geometry(
                options["plot_width"],options["plot_length"],placed,allowed_bounds=options["allowed_bounds"])["errors"]
            by_id={r["id"]:r for r in placed}
            if len(placed)!=len(expected) or {r["id"]:r["type"] for r in placed}!={r["id"]:r["type"] for r in expected}:
                errors.append("Portfolio schedule identity mismatch")
            if not errors:
                def rect(r):
                    return SolvedRect(x=r["x"],z=r["z"],width=r["width"],length=r["length"])
                required=options.get("required_adjacencies",())
                forbidden=list(options.get("forbidden_adjacencies",()))
                for a in placed:
                    for b in placed:
                        if zone(a)=="sanitary" and zone(b) in ("kitchen","temple"):
                            forbidden.append(dict(source=a["id"],target=b["id"]))
                for pairs,minimum in ((required,True),(forbidden,False)):
                    for pair in pairs:
                        a,b=pair["source"],pair["target"]
                        if a not in by_id or b not in by_id:
                            errors.append("Unknown adjacency room")
                            continue
                        span=shared_wall_overlap(rect(by_id[a]),rect(by_id[b]))
                        if (minimum and span<1-1e-6) or (not minimum and span>0.01):
                            errors.append("Portfolio adjacency violation: "+a+" / "+b)
            if errors:
                attempt.setdefault("portfolio_rejections",[]).append(errors)
                continue
            geometry=tuple(sorted((r["id"],r["x"],r["z"],r["width"],r["length"]) for r in placed))
            if geometry in seen_geometry: continue
            seen_geometry.add(geometry)
            cid="proposal_"+sha256(repr(geometry).encode()).hexdigest()[:20]
            candidates.append(dict(id=cid,rooms=deepcopy(placed),solver_result=solver_result,
                auto_added_rooms=deepcopy(added),topology_family=variant.get("topology_family"),status="pending_opening_validation",checks={},metrics={}))
            attempt["candidate_ids"].append(cid)
        if attempt["candidate_ids"]: attempt["candidate_id"]=attempt["candidate_ids"][0]
        else: attempt["status"]="duplicate_geometry"
    return dict(candidates=candidates,attempts=attempts,stop_reason=stop,
                time_budget_exceeded=monotonic()>deadline,search_exhaustive=False,
                schedule_changed=any(c.get("auto_added_rooms") for c in candidates),selected=None,construction_approval=False)
