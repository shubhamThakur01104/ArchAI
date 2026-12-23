"""Pure declarative rule evaluation; persistence belongs to DesignKnowledge.

No eval, executable expressions, implicit legal thresholds or silent waivers.
"""
from copy import deepcopy
from math import isfinite

KINDS={"min_clear_width","min_width","min_length","min_area","required_access","forbidden_access","min_openable_area"}
PRIORITIES={"required","preferred","default"}
CATEGORIES={"architecture","accessibility","ventilation","regulatory","safety","vastu"}


def validate_rule(raw):
    if not isinstance(raw,dict): raise ValueError("Rule must be an object")
    r=deepcopy(raw)
    for key in ("id","source","room_type"):
        if not isinstance(r.get(key),str) or not r[key].strip(): raise ValueError(f"Missing {key}")
    if r.get("kind") not in KINDS or r.get("priority") not in PRIORITIES or r.get("category") not in CATEGORIES:
        raise ValueError("Unsupported rule kind, priority or category")
    if type(r.get("version")) is not int or r["version"]<1: raise ValueError("Invalid version")
    if type(r.get("enabled",True)) is not bool: raise ValueError("Invalid enabled flag")
    if r["category"] in ("regulatory","safety"):
        if r["priority"]!="required" or not r.get("enabled",True):
            raise ValueError("Safety and regulatory rules cannot be optional or disabled")
        if not isinstance(r.get("jurisdiction"),str) or not r["jurisdiction"].strip():
            raise ValueError("Confirm applicable jurisdiction or project safety scope")
    if r["kind"].endswith("_access"):
        if not isinstance(r.get("target_type"),str) or not r["target_type"].strip(): raise ValueError("Missing target type")
    else:
        v=r.get("minimum")
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<=0: raise ValueError("Invalid minimum")
    return r


def evaluate_rules(rules,rooms,*,connections=None,openable_areas=None,jurisdiction=None):
    """Evaluate an explicit active rule snapshot. Missing evidence is not a pass.

    Width/length in feet, areas in square feet; access is actual door graph.
    Each matching source room requires at least one matching target for required access.
    """
    rules=[validate_rule(r) for r in rules]
    if len({r["id"] for r in rules})!=len(rules): raise ValueError("Duplicate active rule ID")
    rooms=list(rooms)
    if len({r["id"] for r in rooms})!=len(rooms): raise ValueError("Duplicate room ID")
    edges=None if connections is None else {frozenset(e) for e in connections}
    checks=[]
    for r in rules:
        if not r.get("enabled",True): continue
        if r.get("jurisdiction") and r["jurisdiction"]!=jurisdiction:
            if jurisdiction is None:
                checks.append(dict(rule_id=r["id"],version=r["version"],room_id=None,priority=r["priority"],status="unknown",reason="Jurisdiction not confirmed"))
            continue
        targets={x["id"] for x in rooms if x["type"].lower()==str(r.get("target_type","")).lower()}
        for room in rooms:
            if room["type"].lower()!=r["room_type"].lower(): continue
            kind=r["kind"]; rid=room["id"]; value=None
            if kind.endswith("_access"):
                if edges is not None:
                    linked=any(frozenset((rid,t)) in edges for t in targets-{rid})
                    value=linked if kind=="required_access" else not linked
            elif kind=="min_openable_area":
                if openable_areas is not None and rid in openable_areas:
                    value=openable_areas[rid]>=r["minimum"]
            else:
                w,l=room.get("width"),room.get("length")
                if w is not None and l is not None:
                    value={"min_clear_width":min(w,l),"min_width":w,"min_length":l,"min_area":w*l}[kind]>=r["minimum"]
            checks.append(dict(rule_id=r["id"],version=r["version"],room_id=rid,priority=r["priority"],
                               status="unknown" if value is None else "pass" if value else "fail"))
    blockers=[c for c in checks if c["priority"]=="required" and c["status"]!="pass"]
    return dict(accepted=not blockers,checks=checks,blockers=blockers,
                certification=False)
