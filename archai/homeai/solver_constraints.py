"""Solver-neutral constraint compilation; does not mutate production solver."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from math import isfinite
from .conflict_detection import detect_conflicts
from .conflict_resolution import resolve_conflicts, PROTECTED, CONSENT

def compile_constraints(requirements, *, units_per_ft=8):
    if type(units_per_ft) is not int or units_per_ft<=0:
        raise ValueError("Invalid coordinate precision")
    requirements=list(requirements)
    detected=detect_conflicts(requirements)
    review=resolve_conflicts(requirements,detected["conflicts"])
    hard=[]; soft=[]; unsupported=[]
    for r in review["requirements"]:
        metric=r["metric"]; op=r["operator"]; value=r["value"]
        target=hard if r["required"] else soft
        item=dict(id=r["id"],subject=r["subject"],metric=metric,operator=op,category=r["category"])
        if metric=="access":
            item["target_room_id"]=value
        elif metric in ("width_ft","length_ft","min_clearance_ft"):
            if value<=0: raise ValueError("Nonpositive dimension")
            scaled=Decimal(str(value))*units_per_ft
            lo=int(scaled.to_integral_value(rounding=ROUND_CEILING))
            hi=int(scaled.to_integral_value(rounding=ROUND_FLOOR))
            if op=="exact" and lo!=hi:
                unsupported.append(dict(id=r["id"],required=r["required"],reason="Exact dimension not representable on grid"))
                continue
            item["value_units"]=lo if op in ("min","exact") else hi
        else:
            unsupported.append(dict(id=r["id"],required=r["required"],reason="Metric has no solver translation"))
            continue
        target.append(item)
    # Recheck integer bounds: rounding can introduce a new contradiction.
    grid=[]
    for item in hard:
        if "value_units" in item:
            grid.append(dict(id=item["id"],subject=item["subject"],metric=item["metric"],operator=item["operator"],value=item["value_units"]))
    grid_conflicts=detect_conflicts(grid)["conflicts"]
    return dict(hard_constraints=hard,soft_constraints=soft,unsupported=unsupported,
                conflict_review=review,grid_conflicts=grid_conflicts,units_per_ft=units_per_ft,
                ready_for_solver=bool(requirements) and not detected["conflicts"] and not grid_conflicts and not any(x["required"] for x in unsupported),
                solver_connected=False,construction_approval=False)
