ROOM_MINIMUMS: Dict[str, Dict[str, float]] = {
    "living_room":     {"area": 150.0, "min_dim": 11.0},
    "dining_room":     {"area":  80.0, "min_dim":  8.0},
    "kitchen":         {"area":  60.0, "min_dim":  7.0},
    "master_bedroom":  {"area": 160.0, "min_dim": 11.0},
    "bedroom":         {"area": 140.0, "min_dim": 10.0},
    "bathroom":        {"area":  40.0, "min_dim":  5.0},
    "foyer":           {"area":  30.0, "min_dim":  4.0},
    "corridor":        {"area":  40.0, "min_dim":  4.0},
    "balcony":         {"area":  40.0, "min_dim":  4.0},
    "store_room":      {"area":  25.0, "min_dim":  4.0},
    "pooja_room":      {"area":  20.0, "min_dim":  4.0},
    "utility":         {"area":  30.0, "min_dim":  4.0},
    "garage":          {"area": 150.0, "min_dim": 10.0},
    "study_room":      {"area":  60.0, "min_dim":  7.0},
    "gym":             {"area": 120.0, "min_dim":  9.0},
    "staircase":       {"area":  30.0, "min_dim":  4.0},
    "laundry":         {"area":  25.0, "min_dim":  4.0},
    "veranda":         {"area":  40.0, "min_dim":  4.0},
    "parking":         {"area": 100.0, "min_dim": 8.0},
}
# Default for unknown types
_DEFAULT_MIN = {"area": 40.0, "min_dim": 5.0}

def get_min_area(rtype: str) -> float:
    return ROOM_MINIMUMS.get(rtype, _DEFAULT_MIN)["area"]

def get_min_dim(rtype: str) -> float:
    return ROOM_MINIMUMS.get(rtype, _DEFAULT_MIN)["min_dim"]

# ---------------------------------------------------------------------------
# Color theming — turns a UI/AI color selection into a coherent room palette
# so the chosen color is actually reflected on walls, floors and furniture.
# ---------------------------------------------------------------------------
