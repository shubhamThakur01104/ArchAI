"""Configurable accessibility screening, not statutory certification.

All dimensional thresholds must be supplied from approved project requirements.
Measurements are clear usable feet, not nominal construction dimensions.
"""
from math import isfinite

METRICS={"door_clear_width_ft","route_clear_width_ft","turning_diameter_ft",
         "threshold_height_ft","ramp_rise_run_ratio","stair_riser_ft",
         "stair_tread_ft","bathroom_transfer_width_ft"}
FLAGS={"step_free_access","handrails","slip_resistant_surface","accessible_bathroom",
       "reachable_controls","child_guarding","emergency_egress"}


def assess_accessibility(elements, requirements):
    """Evaluate supplied measured elements against explicit scoped requirements.

    Each requirement has id, element_type, metric, operator (min/max/true),
    source and optional value. Missing elements or evidence block acceptance.
    """
    elements=list(elements); requirements=list(requirements)
    if len({e["id"] for e in elements})!=len(elements): raise ValueError("Duplicate element ID")
    if len({r["id"] for r in requirements})!=len(requirements): raise ValueError("Duplicate rule ID")
    checks=[]
    def numeric(v):
        return not isinstance(v,bool) and isinstance(v,(int,float)) and isfinite(v) and v>=0
    for r in requirements:
        metric=r["metric"]; op=r["operator"]
        if not r.get("source") or not r.get("element_type"): raise ValueError("Missing rule scope or source")
        if not ((metric in METRICS and op in ("min","max") and numeric(r.get("value"))) or (metric in FLAGS and op=="true")):
            raise ValueError("Invalid accessibility requirement")
        matches=[e for e in elements if e["type"]==r["element_type"]]
        if not matches:
            checks.append(dict(rule_id=r["id"],element_id=None,status="unknown")); continue
        for e in matches:
            v=e.get("measurements",{}).get(metric)
            if op=="true": passed=v if type(v) is bool else None
            elif not numeric(v): passed=None
            else: passed=v>=r["value"] if op=="min" else v<=r["value"]
            checks.append(dict(rule_id=r["id"],element_id=e["id"],metric=metric,
                status="unknown" if passed is None else "pass" if passed else "fail"))
    return dict(checks=checks,accepted=bool(requirements) and all(c["status"]=="pass" for c in checks),
                requires_review=not requirements or any(c["status"]!="pass" for c in checks),
                certification=False,limitations=["Measurements and applicable thresholds must be independently verified.",
                "No wheelchair swept-path, evacuation or physical geometry simulation."])
