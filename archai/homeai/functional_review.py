"""Read-only pre-layout screening; explicit design inputs, no legal defaults."""
from math import isfinite
from archai.layout.furniture_placement import place_furniture
from archai.layout.staircase import plan_stair

def positive(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value <= 0:
        raise ValueError("Expected positive finite dimension")
    return float(value)

def assess_functions(rooms, briefs):
    results = []
    indexed = {r["id"]: r for r in rooms}
    if set(briefs) - set(indexed):
        raise ValueError("Unknown functional brief room ID")
    for rid, room in indexed.items():
        brief = briefs.get(rid, {})
        w, l = room["width"], room["length"]
        checks = []
        items = brief.get("furniture")
        if items:
            clearance = positive(brief["clearance_ft"])
            requests = [dict(item, room_id=rid) for item in items]
            # Bound grid work; coarse screening is not exhaustive packing.
            grid = max(0.5, max(w, l)/60)
            fit = place_furniture([dict(room, x=0, z=0)], requests,
                                  clearance_ft=clearance, grid_ft=grid)
            checks.append(dict(domain="furniture", status="review" if fit["unplaced"] else "screened_fit",
                               unplaced=fit["unplaced"], placed=fit["placed"],
                               limitation="Greedy packing without actual doors or continuous access checks"))
        stair = brief.get("stair")
        if stair:
            geometry = plan_stair(**stair)
            x,z,X,Z = geometry["bounds"]
            a,b = X-x,Z-z
            fits = (a<=w and b<=l) or (b<=w and a<=l)
            checks.append(dict(domain="stair", status="screened_fit" if fits else "blocked",
                               footprint_ft=[a,b], geometry=geometry,
                               limitation="Headroom, floor openings and independent access not checked"))
        vehicles = brief.get("vehicles")
        if vehicles:
            # Each supplied rectangle includes architect-specified clearance.
            # Check a conservative side-by-side arrangement, not turning paths.
            sizes = [(positive(v["width"]), positive(v["length"])) for v in vehicles]
            a,b = sum(v[0] for v in sizes), max(v[1] for v in sizes)
            fits = (a<=w and b<=l) or (b<=w and a<=l)
            checks.append(dict(domain="parking", status="screened_fit" if fits else "review",
                               side_by_side_footprint_ft=[a,b],
                               limitation="Static rectangles only; alternate arrangements, driveway and maneuvering unverified"))
        t = room["type"].lower()
        for domain, needed, supplied in (
            ("parking", "parking" in t, vehicles),
            ("stair", "stair" in t, stair),
            ("furniture", any(k in t for k in ("bed","living","kitchen","dining","bath")), items)):
            if needed and not supplied:
                checks.append(dict(domain=domain,status="unknown",limitation="Explicit functional inputs required"))
        if any(k in t for k in ("bed","living","kitchen","dining","bath")):
            checks.append(dict(domain="ventilation",status="unknown",limitation="Requires placed rooms and actual exterior openings"))
        results.append(dict(room_id=rid, checks=checks))
    return results

def candidate_cost(rooms, budget, allowance_fraction=None, outdoor_ids=()):
    """Scenario estimate, not measured gross area; no invented wall allowance."""
    outdoor = set(outdoor_ids)
    if outdoor - {r["id"] for r in rooms}:
        raise ValueError("Unknown outdoor room ID")
    clear = sum(r["width"]*r["length"] for r in rooms if r["id"] not in outdoor)
    keys = ("limit_inr","rate_per_sqft_inr","extras_inr","contingency_fraction")
    if not isinstance(budget,dict) or any(budget.get(k) is None for k in keys):
        return dict(status="unknown", indoor_clear_sqft=clear)
    limit,rate,extras,reserve = (budget[k] for k in keys)
    positive(limit); positive(rate)
    if not 0<=reserve<=1 or extras<0:
        raise ValueError("Invalid budget inputs")
    lower = (clear*rate+extras)*(1+reserve)
    result = dict(indoor_clear_sqft=clear, lower_bound_inr=lower,
                  affordable_gross_sqft=max(0,(limit/(1+reserve)-extras)/rate),
                  status="blocked" if lower>limit else "unknown",
                  measured=False)
    if allowance_fraction is not None:
        if isinstance(allowance_fraction,bool) or not isfinite(allowance_fraction) or not 0<=allowance_fraction<=1:
            raise ValueError("Allowance fraction must be 0..1")
        gross = clear*(1+allowance_fraction)
        total = (gross*rate+extras)*(1+reserve)
        result.update(estimated_gross_sqft=gross, estimated_total_inr=total,
                      remaining_inr=limit-total, status="blocked" if total>limit else "scenario_within_budget")
    return result
