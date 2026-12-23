"""Evaluate realized candidate geometry without exporting or relocating openings."""
from ..layout.furniture_optimizer import optimize_furniture
from ..layout.furniture_geometry import audit_furniture
from ..layout.ventilation_analysis import assess_ventilation
from .planning_rules import validate_access_graph

def evaluate_candidate_quality(rooms, cut, intent, connections, *, blocked_sides=()):
    furniture = optimize_furniture(rooms, cut, intent["furniture_requests"])
    audit = audit_furniture(rooms, cut, furniture["furniture"]["placed"])
    privacy_errors = validate_access_graph(rooms, connections, intent["entrance_room"], intent["ensuite_owners"])
    ventilation = assess_ventilation(rooms, cut["openings"], blocked_sides=blocked_sides)
    unreachable, collisions, unplaced = furniture["score"]
    requested = len(intent["furniture_requests"])
    checks = {
        "privacy": "fail" if privacy_errors else "pass",
        "furniture_fit": "fail" if unplaced or collisions or audit["issues"] else "pass" if audit["status"] == "pass" or not requested else "unknown",
        "usable_circulation": "fail" if unreachable or furniture["circulation"]["requires_review"] or any(not d["all_doorways_connected"] for d in furniture["circulation"]["rooms"].values()) else "pass",
    }
    metrics = {
        "furniture": (requested-unplaced)/requested if requested else None,
        "privacy": 0.0 if privacy_errors else 1.0,
        "circulation_efficiency": None,
        "daylight": None,
    }
    return dict(checks=checks, metrics=metrics, privacy_errors=privacy_errors,
                furniture=furniture["furniture"], circulation=furniture["circulation"],
                collisions=furniture["collisions"], furniture_audit=audit,
                ventilation=ventilation, requires_review=any(v!="pass" for v in checks.values()) or ventilation["requires_review"],
                construction_approval=False)
