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


def evaluate_spatial_composition(rooms):
    """Shared lightweight architectural ranking, before furniture optimization.

    Partition-centreline geometry is a proxy, not a certified wall footprint.
    Open exterior space is not treated as an enclosed void.
    """
    from shapely.geometry import box, Polygon
    from shapely.ops import unary_union
    from .candidate_contract import INTERIOR_PARTITION_FT
    half = INTERIOR_PARTITION_FT / 2
    shape = unary_union([box(r["x"]-half, r["z"]-half,
                             r["x"]+r["width"]+half,
                             r["z"]+r["length"]+half) for r in rooms])
    polygons = [shape] if shape.geom_type == "Polygon" else list(shape.geoms)
    void = sum(Polygon(ring).area for p in polygons
               if p.geom_type == "Polygon" for ring in p.interiors)
    perimeter = sum(p.exterior.length for p in polygons if p.geom_type == "Polygon")
    x,z,X,Z = shape.bounds
    span = (X-x)*(Z-z)
    return dict(enclosed_void_proxy_ft2=void, exterior_perimeter_proxy_ft=perimeter,
                footprint_fill=shape.area/span if span else 0.0,
                perimeter_efficiency=min(1.0, 4*shape.area**0.5/perimeter) if perimeter else 0.0)
