"""Diagnostics on realized conceptual geometry; never certifies construction."""
from archai.layout.wall_generator import generate_walls
from archai.layout.furniture_placement import place_furniture
from archai.layout.ventilation_analysis import assess_ventilation
from archai.homeai.functional_review import assess_functions
from archai.layout.access_geometry import parking_access, stair_access
from archai.layout.opening_geometry import cut_openings

def area(b):
    return (b[2]-b[0])*(b[3]-b[1])

def assess_placed(candidate, request, *, briefs, budget, blocked_sides=()):
    rooms = candidate["rooms"]
    checks = candidate["checks"]
    required = ("requirements","dimensions","overlap","physical_geometry",
                "internal_openings","circulation","entrance_realization","window_realization")
    if any(checks.get(k)!="pass" for k in required):
        return dict(status="unknown", reason="Geometry or openings not validated")
    openings = candidate["openings"]
    s = request["setbacks"]
    pw,pl = request["plot_width"],request["plot_length"]
    bounds = (s["west"],s["south"],pw-s["east"],pl-s["north"])
    wall_data = generate_walls(rooms,pw,pl,allowed_bounds=bounds)
    walls = wall_data["walls"]
    realized = cut_openings(wall_data,openings)["openings"]
    parking=[]; stairs=[]
    for room in rooms:
        brief=briefs.get(room["id"],{})
        if brief.get("vehicles"):
            parking.append(parking_access(room,rooms,wall_data,openings,brief["vehicles"],request["entrance_boundary"],pw,pl))
        if brief.get("stair"):
            stairs.append(stair_access(room,brief["stair"],[o for o in realized if o["kind"]=="door"]))
    clear = sum(r["width"]*r["length"] for r in rooms)
    wall_area = sum(area(w["bounds"]) for w in walls)
    gross = clear+wall_area
    boxes = [w["bounds"] for w in walls]
    span = (max(b[2] for b in boxes)-min(b[0] for b in boxes))*(max(b[3] for b in boxes)-min(b[1] for b in boxes))
    furniture=[]
    for room in rooms:
        rid=room["id"]
        brief=briefs.get(rid,{})
        items=brief.get("furniture")
        if not items:
            furniture.append(dict(room_id=rid,status="unknown"))
            continue
        fit=place_furniture([room],[dict(i,room_id=rid) for i in items],
            openings=realized,clearance_ft=brief["clearance_ft"],
            grid_ft=max(0.5,max(room["width"],room["length"])/60))
        furniture.append(dict(room_id=rid,status="review" if fit["unplaced"] else "screened_fit",**fit))
    cost=dict(status="unknown",gross_proxy_sqft=gross)
    keys=("limit_inr","rate_per_sqft_inr","extras_inr","contingency_fraction")
    if isinstance(budget,dict) and all(budget.get(k) is not None for k in keys):
        limit,rate,extras,reserve=(budget[k] for k in keys)
        total=(gross*rate+extras)*(1+reserve)
        cost.update(status="over_budget" if total>limit else "scenario_within_budget",
                    estimate_inr=total,remaining_inr=limit-total)
    return dict(status="review_required",furniture=furniture,parking_access=parking,stair_access=stairs,
        ventilation=assess_ventilation(rooms,openings,blocked_sides=blocked_sides),
        functional_rectangles=assess_functions(rooms,briefs),
        space=dict(clear_sqft=clear,wall_footprint_sqft=wall_area,
                   enclosed_geometry_proxy_sqft=gross,bounding_rectangle_sqft=span,
                   unoccupied_bounding_area_sqft=max(0,span-gross),
                   clear_fraction=clear/gross),
        cost=cost,limitations=[
            "Gross proxy sums clear rooms and uncut nonoverlapping wall cells; not statutory built-up area or roof measurement.",
            "All modeled rooms including parking are charged; outdoor placement not resolved.",
            "Furniture packing accounts for openings but does not prove continuous passage.",
            "Straight vehicle approach and lower stair landing screening only; turning, headroom and upper-floor access unverified.",
            "Unoccupied bounding area is not necessarily wasted space; airflow and compliance unverified."])
