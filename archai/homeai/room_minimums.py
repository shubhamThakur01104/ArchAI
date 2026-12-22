from typing import Any, Dict

from .constraint_schema import ConstraintOrigin

ROOM_MINIMUMS: Dict[str, Dict[str, Any]] = {
    "living_room":     {"area": 150.0, "min_dim": 11.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "dining_room":     {"area":  80.0, "min_dim":  8.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "kitchen":         {"area":  60.0, "min_dim":  7.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "master_bedroom":  {"area": 160.0, "min_dim": 11.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "bedroom":         {"area": 140.0, "min_dim": 10.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "bathroom":        {"area":  40.0, "min_dim":  5.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "foyer":           {"area":  30.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "corridor":        {"area":  40.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "balcony":         {"area":  40.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "store_room":      {"area":  25.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "pooja_room":      {"area":  20.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "utility":         {"area":  30.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "garage":          {"area": 150.0, "min_dim": 10.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "study_room":      {"area":  60.0, "min_dim":  7.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "gym":             {"area": 120.0, "min_dim":  9.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "staircase":       {"area":  30.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "laundry":         {"area":  25.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "veranda":         {"area":  40.0, "min_dim":  4.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
    "parking":         {"area": 100.0, "min_dim": 8.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT},
}
# Default for unknown types
_DEFAULT_MIN = {"area": 40.0, "min_dim": 5.0, "origin": ConstraintOrigin.ARCHITECTURAL_DEFAULT}


def get_min_area(rtype: str) -> float:
    return ROOM_MINIMUMS.get(rtype, _DEFAULT_MIN)["area"]


def get_min_dim(rtype: str) -> float:
    return ROOM_MINIMUMS.get(rtype, _DEFAULT_MIN)["min_dim"]


def get_min_origin(rtype: str) -> ConstraintOrigin:
    """Return the constraint origin for a room type's minimums."""
    return ROOM_MINIMUMS.get(rtype, _DEFAULT_MIN).get("origin", ConstraintOrigin.ARCHITECTURAL_DEFAULT)

# ---------------------------------------------------------------------------
# Color theming — turns a UI/AI color selection into a coherent room palette
# so the chosen color is actually reflected on walls, floors and furniture.
# ---------------------------------------------------------------------------
