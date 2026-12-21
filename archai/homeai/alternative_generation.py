"""Bounded program proposals using explicit client-authorized dimension ranges."""
from copy import deepcopy
from math import isfinite
from .planning_alternatives import review_alternatives

def generate_alternatives(rooms, *, flexible_dimensions, feasibility_inputs,
                          protected_room_ids=(), max_candidates=8):
    """Each flexible room requires explicit minimum_width_ft/minimum_length_ft.
    No room removal, type changes, or automatic acceptance.
    """
    if type(max_candidates) is not int or not 1<=max_candidates<=32:
        raise ValueError("Candidate limit must be 1..32")
    original=deepcopy(list(rooms))
    indexed={r["id"]:r for r in original}
    if len(indexed)!=len(original): raise ValueError("Duplicate room ID")
    protected=set(protected_room_ids)
    if not protected<=set(indexed) or not set(flexible_dimensions)<=set(indexed):
        raise ValueError("Unknown room ID")
    if protected.intersection(flexible_dimensions): raise ValueError("Protected room marked flexible")
    limits={}
    for rid, bounds in flexible_dimensions.items():
        r=indexed[rid]
        w=bounds["minimum_width_ft"]; l=bounds["minimum_length_ft"]
        for v,maximum in ((w,r["width"]),(l,r["length"])):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or not 0<v<=maximum:
                raise ValueError("Invalid flexible dimension limit")
        limits[rid]=(w,l)
    ranked=sorted(limits,key=lambda i:(-(indexed[i]["width"]*indexed[i]["length"]-limits[i][0]*limits[i][1]),i))
    proposals=[]; signatures=set()
    def add(ids,fraction):
        candidate=deepcopy(original)
        for r in candidate:
            if r["id"] in ids:
                w,l=limits[r["id"]]
                r["width"]=max(w,r["width"]-(r["width"]-w)*fraction)
                r["length"]=max(l,r["length"]-(r["length"]-l)*fraction)
        signature=tuple((r["id"],r["width"],r["length"]) for r in candidate)
        if candidate!=original and signature not in signatures and len(proposals)<max_candidates:
            signatures.add(signature)
            proposals.append(dict(id=f"dimension-option-{len(proposals)+1}",rooms=candidate))
    if ranked:
        add(set(ranked),1.0)
        add(set(ranked),0.5)
        for rid in ranked:
            add({rid},1.0)
            if len(proposals)>=max_candidates: break
    report=review_alternatives(original,proposals,feasibility_inputs=feasibility_inputs,
                               protected_room_ids=protected)
    report["alternatives"].sort(key=lambda a:(a["feasibility"]["status"]!="necessary_checks_passed",
        a["feasibility"]["area_shortfall_sqft"],a["clear_area_saved_sqft"],a["id"]))
    report["search_exhaustive"]=False
    report["rule_compliance_verified"]=False
    return report
