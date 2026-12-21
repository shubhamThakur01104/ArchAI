"""Necessary area and budget checks, not geometric packing proof."""
from math import isfinite

def _number(value,name):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value) or value<0:
        raise ValueError("Invalid "+name)
    return value

def assess_feasibility(rooms, *, buildable_area_sqft, wall_allowance_sqft=None,
                       circulation_allowance_sqft=None, budget=None):
    capacity=_number(buildable_area_sqft,"buildable area")
    clear=0; seen=set()
    for r in rooms:
        rid=r["id"]
        if not isinstance(rid,str) or not rid.strip() or rid in seen: raise ValueError("Invalid room ID")
        seen.add(rid)
        w=_number(r["width"],"width"); l=_number(r["length"],"length")
        if not w or not l: raise ValueError("Zero room dimension")
        clear+=w*l
    missing=[]; blockers=[]
    gross=clear
    for name,value in (("wall_allowance_sqft",wall_allowance_sqft),("circulation_allowance_sqft",circulation_allowance_sqft)):
        if value is None: missing.append(name)
        else: gross+=_number(value,name)
    if not seen: missing.append("room_schedule")
    if gross>capacity: blockers.append("area_capacity")
    estimate=None
    if budget is None: missing.append("budget")
    else:
        limit=_number(budget["limit_inr"],"budget limit")
        rate=_number(budget["rate_per_sqft_inr"],"rate")
        if not rate: raise ValueError("Zero construction rate")
        extras=_number(budget.get("extras_inr",0),"extras")
        reserve=_number(budget.get("contingency_fraction",0),"contingency")
        if reserve>1: raise ValueError("Invalid contingency")
        estimate=(gross*rate+extras)*(1+reserve)
        if not isfinite(estimate): raise ValueError("Estimate overflow")
        if estimate>limit: blockers.append("budget_capacity")
    return dict(status="fail" if blockers else "unknown" if missing else "necessary_checks_passed",
                blockers=blockers,missing=missing,clear_area_sqft=clear,
                gross_lower_bound_sqft=gross,buildable_area_sqft=capacity,
                area_shortfall_sqft=max(0,gross-capacity),estimate_lower_bound_inr=estimate,
                geometry_verified=False,construction_approval=False)
