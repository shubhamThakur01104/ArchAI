"""Independent conceptual candidate checks; no caller-supplied pass flags."""
from math import isfinite
from ..layout.validator import validate_no_overlaps, validate_room_dimensions, validate_physical_geometry
from ..layout.wall_generator import generate_walls, partition_opening_bounds
from .planning_rules import validate_access_graph
from .rule_engine import evaluate_rules

def validate_candidate(rooms, expected_rooms, *, plot_width, plot_length,
                       allowed_bounds, entry_room_id, doors=None, owners=None,
                       plot_geometry=None, rules=None, jurisdiction=None,
                       minimum_door_width_ft=3.0):
    """Doors use id, partition_id, offset_ft, width_ft; feet throughout.
    Expected rooms are the approved exact schedule. Entrance/window realization
    and statutory compliance are deliberately not certified by this check.
    """
    def number(v):
        return not isinstance(v,bool) and isinstance(v,(int,float)) and isfinite(v)
    def index(items):
        out={}
        for r in items:
            rid=r["id"]
            if not isinstance(rid,str) or not rid.strip() or rid in out: raise ValueError("Invalid room ID")
            if not isinstance(r["type"],str) or not r["type"].strip(): raise ValueError("Invalid room type")
            if any(not number(r[k]) or r[k]<=0 for k in ("width","length")): raise ValueError("Invalid dimensions")
            out[rid]=r
        return out
    rooms=list(rooms); expected_rooms=list(expected_rooms)
    actual=index(rooms); expected=index(expected_rooms)
    if not all(number(v) and v>0 for v in (plot_width,plot_length,minimum_door_width_ft)):
        raise ValueError("Invalid plot or door dimensions")
    if allowed_bounds is None: raise ValueError("Explicit permitted bounds required")
    for r in rooms:
        if not all(number(r[k]) for k in ("x","z")): raise ValueError("Invalid coordinates")
    checks={}; issues={}
    def record(key,errors=None):
        checks[key]="unknown" if errors is None else "fail" if errors else "pass"
        issues[key]=["Evidence missing"] if errors is None else list(errors)
    errors=[]
    if not expected: errors.append("Empty approved schedule")
    for rid in expected:
        if rid not in actual: errors.append("Missing room: "+rid)
        elif actual[rid]["type"]!=expected[rid]["type"]: errors.append("Changed room type: "+rid)
    errors.extend("Unapproved extra room: "+rid for rid in sorted(set(actual)-set(expected)))
    record("requirements",errors)
    record("dimensions",validate_room_dimensions(rooms,expected_rooms)["errors"])
    record("overlap",validate_no_overlaps(rooms)["errors"])
    physical=validate_physical_geometry(plot_width,plot_length,rooms,allowed_bounds=allowed_bounds)
    record("physical_geometry",physical["errors"])
    connections=None
    if physical["valid"]:
        walls=generate_walls(rooms,plot_width,plot_length,allowed_bounds=allowed_bounds)
        if plot_geometry is None: record("polygon_containment")
        else:
            record("polygon_containment",["Wall outside surveyed envelope: "+w["id"] for w in walls["walls"]
                if not plot_geometry.contains_footprint(w["polygon"])]+
                ["Room outside surveyed envelope: "+r["id"] for r in rooms if not plot_geometry.contains_rectangle((r["x"],r["z"],r["x"]+r["width"],r["z"]+r["length"]))])
        if doors is None: record("internal_openings")
        else:
            partitions={p["id"]:p for p in walls["partitions"]}
            seen=set(); intervals={}; edges=[]; errors=[]
            for d in doors:
                try:
                    did=d["id"]; pid=d["partition_id"]; offset=d["offset_ft"]; width=d["width_ft"]
                    if not isinstance(did,str) or not did.strip() or did in seen: raise ValueError("Invalid door ID")
                    seen.add(did)
                    if not number(offset) or not number(width) or width<minimum_door_width_ft: raise ValueError("Invalid door width or offset")
                    p=partitions[pid]
                    partition_opening_bounds(p,offset,width)
                    if any(min(offset+width,b)>max(offset,a) for a,b in intervals.get(pid,[])): raise ValueError("Overlapping openings")
                    intervals.setdefault(pid,[]).append((offset,offset+width))
                    edges.append(tuple(p["room_ids"]))
                except (KeyError,TypeError,ValueError) as exc: errors.append(str(exc))
            record("internal_openings",errors)
            if not errors: connections=edges
    else:
        record("polygon_containment"); record("internal_openings")
    record("circulation",None if connections is None else validate_access_graph(rooms,connections,entry_room_id,owners))
    if not rules: record("configured_rules")
    else:
        result=evaluate_rules(rules,rooms,connections=connections,jurisdiction=jurisdiction)
        blockers=result["blockers"]
        record("configured_rules",[str(b) for b in blockers] if blockers else [] if any(c["priority"]=="required" and c["status"]=="pass" for c in result["checks"]) else None)
    record("entrance_realization"); record("window_realization")
    return dict(checks=checks,issues=issues,connections=connections,
                requires_review=any(v!="pass" for v in checks.values()),
                construction_approval=False,structural_safety_verified=False)
