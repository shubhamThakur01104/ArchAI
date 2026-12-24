"""Opt-in bridge to existing LayoutSolver; no changes to its search algorithm."""
from copy import deepcopy
from math import isfinite
from decimal import Decimal
from .solver_constraints import compile_constraints

def solve_program(rooms, requirements, *, plot_width, plot_length, allowed_bounds,
                  entry_room_id, entrance_boundary, required_adjacencies=(),
                  forbidden_adjacencies=(), max_time_seconds=10, conceptual_design_mode=False, portfolio_limit=1, require_window_hosts=False, blocked_window_sides=(), auto_corridor=True):
    """Only supported fixed-schedule constraints are translated.
    Direct access is not equivalent to adjacency; unsupported hard access
    constraints block solving until the opening adapter is available.
    """
    rooms=deepcopy(list(rooms)); requirements=list(requirements)
    def positive(v):
        return not isinstance(v,bool) and isinstance(v,(int,float)) and isfinite(v) and v>0
    if not all(positive(v) for v in (plot_width,plot_length,max_time_seconds)):
        raise ValueError("Invalid plot or time budget")
    if allowed_bounds is None or len(allowed_bounds)!=4: raise ValueError("Explicit bounds required")
    x,z,X,Z=allowed_bounds
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) for v in allowed_bounds) or not (0<=x<X<=plot_width and 0<=z<Z<=plot_length):
        raise ValueError("Invalid bounds")
    by_id={}
    for r in rooms:
        rid=r["id"]
        if not isinstance(rid,str) or not rid.strip() or rid in by_id: raise ValueError("Invalid room ID")
        if not isinstance(r["type"],str) or not r["type"].strip(): raise ValueError("Invalid room type")
        if not all(positive(r[k]) for k in ("width","length")): raise ValueError("Invalid dimensions")
        by_id[rid]=r
    if entry_room_id not in by_id or entrance_boundary not in ("south","north","east","west"):
        raise ValueError("Explicit entry room and cardinal boundary required")
    compiled=compile_constraints(requirements)
    blockers=[]
    if not compiled["ready_for_solver"]: blockers.append("Constraint compilation requires review")
    for r in rooms:
        for k in ("width","length"):
            n=Decimal(str(r[k]))*8
            if n!=n.to_integral_value(): blockers.append("Off-grid fixed dimension: "+r["id"]+" "+k)
    for c in compiled["hard_constraints"]:
        rid=c["subject"]; metric=c["metric"]
        if rid not in by_id: blockers.append("Unknown constraint room: "+rid); continue
        if metric not in ("width_ft","length_ft"):
            blockers.append("Unsupported hard constraint: "+c["id"]); continue
        actual=Decimal(str(by_id[rid][metric[:-3]]))*8
        target=c["value_units"]; op=c["operator"]
        if not (actual>=target if op=="min" else actual<=target if op=="max" else actual==target):
            blockers.append("Fixed schedule violates "+c["id"])
    def adjacency(items):
        result=[]
        for a in items:
            s,t=a["source"],a["target"]
            if s not in by_id or t not in by_id or s==t: raise ValueError("Invalid adjacency")
            result.append(dict(source=s,target=t))
        return result
    required=adjacency(required_adjacencies); forbidden=adjacency(forbidden_adjacencies)
    if {frozenset(a.values()) for a in required}&{frozenset(a.values()) for a in forbidden}:
        blockers.append("Conflicting adjacency requirements")
    report=dict(status="blocked",blockers=blockers,compiled=compiled,solver_result=None,
                soft_constraints_optimized=False,construction_approval=False)
    if blockers: return report
    result=solve_architectural_layout(plot_width,plot_length,rooms,max_time_seconds=max_time_seconds,
        required_adjacencies=required,forbidden_adjacencies=forbidden,
        entrance_room_id=entry_room_id,entrance_boundary=entrance_boundary,
        allowed_bounds=tuple(allowed_bounds),auto_corridor=auto_corridor,
        conceptual_design_mode=conceptual_design_mode,portfolio_limit=portfolio_limit,require_window_hosts=require_window_hosts,blocked_window_sides=blocked_window_sides)
    report["solver_result"]=result
    if result.get("status")!="solved" or result.get("validation",{}).get("passed") is not True or result.get("adjacency_validation",{}).get("passed") is not True:
        report["status"]="solver_unsuccessful"
        return report
    from ..layout.validator import validate_room_dimensions, validate_physical_geometry
    placed=result["rooms"]
    added=result.get("auto_added_rooms", [])
    expected=rooms+added
    errors=validate_room_dimensions(placed,expected)["errors"]+validate_physical_geometry(plot_width,plot_length,placed,allowed_bounds=allowed_bounds)["errors"]
    if len(placed)!=len(expected) or {r["id"]:r["type"] for r in placed}!={r["id"]:r["type"] for r in expected}:
        errors.append("Placed schedule identity mismatch")
    report["blockers"].extend(errors)
    report["status"]="candidate_rejected" if errors else "candidate_pending_opening_validation"
    return report


def solve_architectural_layout(plot_width, plot_length, rooms, required_adjacencies=None,
                               forbidden_adjacencies=None, entrance_room_id=None,
                               entrance_boundary=None, opening_width_ft=3.0,
                               conceptual_design_mode=False, *, allowed_bounds=None,
                               auto_corridor=True, require_window_hosts=True,
                               blocked_window_sides=(), portfolio_limit=1,
                               max_time_seconds=300.0):
    """Canonical bounded topology and geometry search for both entry points."""
    from ..layout.solver import LayoutSolver
    solver = LayoutSolver(max_workers=1, max_time_seconds=max_time_seconds)
    return solver.solve_with_adjacencies(
        plot_width, plot_length, rooms, required_adjacencies or [],
        forbidden_adjacencies or [], entrance_room_id, entrance_boundary,
        opening_width_ft, conceptual_design_mode, allowed_bounds=allowed_bounds,
        auto_corridor=auto_corridor, require_window_hosts=require_window_hosts,
        blocked_window_sides=blocked_window_sides, portfolio_limit=portfolio_limit)
