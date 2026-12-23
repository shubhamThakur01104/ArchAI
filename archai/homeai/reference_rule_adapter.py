"""Explicit, review-only bridge from reference catalog to existing rule engine."""
import json
from pathlib import Path
from .rule_engine import validate_rule

CATALOG = Path(__file__).resolve().parents[2] / "architectural_knowledge" / "rules" / "consolidated_catalog.json"

# Area and clear-width clauses with explicit use classification.
# Height, openings and multi-room conditions need richer evidence.
AREA_CASES = {
    ("NBC-002", "separate_dining"): ("kitchen", "separate_dining_area_m2"),
    ("NBC-002", "separate_store"): ("kitchen", "separate_store_area_m2"),
    ("NBC-002", "combined_dining"): ("kitchen", "combined_dining_area_m2"),
    ("NBC-003", "bath_only"): ("bathroom", "bath_area_m2"),
    ("NBC-003", "wc_only"): ("toilet", "wc_area_m2"),
    ("NBC-003", "combined"): ("bathroom", "combined_area_m2"),
}

WIDTH_CASES = {
    ("NBC-002", "separate_dining"): "width_m",
    ("NBC-002", "separate_store"): "width_m",
    ("NBC-002", "combined_dining"): "combined_width_m",
    ("NBC-003", "bath_only"): "bath_width_m",
    ("NBC-003", "wc_only"): "wc_width_m",
    ("NBC-003", "combined"): "combined_width_m",
}

def prepare_reference_rules(selections, rooms, *, jurisdiction):
    """Build proposed rules for human review, never infer legal applicability.

    Each selection explicitly confirms a use case for ALL rooms of its type.
    The session approval step is still required. Area and width checks alone do not
    establish compliance with the complete source clause.
    """
    if not isinstance(selections, list) or not selections:
        raise ValueError("Provide nonempty explicit reference selections")
    if not isinstance(jurisdiction, str) or not jurisdiction.strip():
        raise ValueError("Confirm applicable jurisdiction")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if catalog.get("schema_version") != 1 or catalog.get("activation") != "disabled":
        raise ValueError("Unexpected reference catalog contract")
    refs = {r["rule_id"]: r for r in catalog["rules"]}
    result = []
    used_types = set()
    for selection in selections:
        if not isinstance(selection, dict) or set(selection) != {"rule_id", "use_case", "applicability_confirmed"}:
            raise ValueError("Explicit rule ID, use case and applicability confirmation required")
        if selection["applicability_confirmed"] is not True:
            raise ValueError("Reference applicability requires confirmation")
        key = (selection["rule_id"], selection["use_case"])
        if key not in AREA_CASES:
            raise ValueError("Reference case not supported by this adapter")
        room_type, parameter = AREA_CASES[key]
        if room_type in used_types:
            raise ValueError("Mixed or duplicate use cases for one room type are unsupported")
        if not any(r["type"].lower() == room_type for r in rooms):
            raise ValueError("No matching room type in approved schedule")
        used_types.add(room_type)
        ref = refs[key[0]]
        if ref["enabled"] is not False or ref["source"]["id"] != "NBC3":
            raise ValueError("Unexpected reference provenance")
        source = ref["source"]
        result.append(validate_rule(dict(
            id=key[0]+"-"+key[1]+"-area", version=1,
            source="NBC 2016 Part 3 clause "+source["clause"]+"; area only",
            reference_id=key[0], reference_use_case=key[1],
            room_type=room_type, kind="min_area", priority="required",
            category="regulatory", jurisdiction=jurisdiction, enabled=True,
            minimum=ref["parameters"][parameter]/(0.3048**2))))
        result.append(validate_rule(dict(
            id=key[0]+"-"+key[1]+"-clear-width", version=1,
            source="NBC 2016 Part 3 clause "+source["clause"]+"; clear width only",
            reference_id=key[0], reference_use_case=key[1],
            room_type=room_type, kind="min_clear_width", priority="required",
            category="regulatory", jurisdiction=jurisdiction, enabled=True,
            minimum=ref["parameters"][WIDTH_CASES[key]]/0.3048)))
    return result
