"""Geometry diagnostics only: no drawing, approval, persistence or schedule changes."""
from math import isfinite
from archai.homeai.intelligent_planning_pipeline import plan_candidates

def review_geometry(request, *, knowledge_conflicts, seconds, attempts=1, blocked_sides=()):
    if type(attempts) is not int or not 1 <= attempts <= 2:
        raise ValueError("One or two attempts permitted")
    if not isfinite(seconds) or not 0 < seconds <= 20:
        raise ValueError("Invalid solver time budget")
    if knowledge_conflicts:
        return dict(status="blocked", blockers=knowledge_conflicts)
    rooms = request["rooms"]
    # Outdoor placement and actual stairs are not represented by this solver.
    if any("parking" in r["type"].lower() or "stair" in r["type"].lower() for r in rooms):
        caveat = "Parking and stairs are treated as rectangular rooms, not validated site or stair geometry."
    else:
        caveat = "No structural or statutory certification."
    pw, pl = request["plot_width"], request["plot_length"]
    s = request["setbacks"]
    bounds = (s["west"], s["south"], pw-s["east"], pl-s["north"])
    x,z,X,Z = bounds
    if X<=x or Z<=z:
        return dict(status="blocked", blockers=["Invalid building envelope"])
    # No fabricated budget or wall allowance: geometry diagnostics are distinct
    # from financial feasibility. Physical wall validation occurs downstream.
    requirements = [dict(id=f"schedule-{i}-{key}", subject=room["id"],
                         metric=key+"_ft", operator="exact", value=room[key],
                         category="client_required", required=True,
                         description="Exact reviewed schedule dimension")
                    for i, room in enumerate(rooms) for key in ("width", "length")]
    result = plan_candidates(rooms, requirements, solver_options=dict(
        plot_width=pw, plot_length=pl, allowed_bounds=bounds,
        entry_room_id=request["entrance_room_id"], entrance_boundary=request["entrance_boundary"],
        required_adjacencies=request.get("required_adjacencies") or [],
        forbidden_adjacencies=request.get("forbidden_adjacencies") or [],
        max_time_seconds=seconds,
        conceptual_design_mode=request.get("conceptual_design_mode", False)),
        feasibility_inputs=dict(buildable_area_sqft=(X-x)*(Z-z),
                                wall_allowance_sqft=0, circulation_allowance_sqft=0),
        rules=[], geometry_only=True, blocked_sides=blocked_sides,
        generation_options=dict(max_attempts=attempts,max_candidates=attempts,total_seconds=seconds))
    generation = result.get("generation")
    return dict(status="geometry_diagnostics" if generation else "review_required",
                preflight=result.get("preflight"),
                compiled=result["compiled"], feasibility=result["feasibility"],
                stop_reason=generation.get("stop_reason") if generation else "preflight_blocked",
                attempts=generation["attempts"] if generation else [],
                candidates=result["validation"], selected=None,
                construction_approval=False, limitations=[caveat,
                "Confirmed knowledge checked at request level; configured statutory rules remain unknown.",
                "Window coverage is not airflow verification. No drawing or exhaustive search."])
