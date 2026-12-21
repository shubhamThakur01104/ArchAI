"""Conceptual constructability screening, not engineering design or approval."""
from math import isfinite

DEFAULT_REVIEWS={
    "site_survey","geotechnical_investigation","foundation_design",
    "structural_design","material_specification","construction_access",
    "utility_coordination","local_regulatory_review","hazard_assessment",
}
SYSTEM_REVIEWS={
    "reinforced_concrete":{"formwork_access","concrete_quality_plan"},
    "load_bearing_masonry":{"masonry_structural_review"},
    "steel":{"fabrication_and_connection_review","corrosion_and_fire_review"},
    "timber":{"moisture_and_fire_review","connection_review"},
}


def _positive(v,name,allow_zero=False):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<0 or (not allow_zero and v==0):
        raise ValueError("Invalid "+name)
    return float(v)


def assess_construction(project, *, evidence=None, additional_reviews=(), budget=None):
    """Track evidence for a proposed construction system and scope.

    Evidence is a mapping of review names to source, project_reference and
    status ('reviewed', 'pending', 'rejected'). Recorded reviews are not
    independently verified. No member sizing or foundation selection.
    """
    floors=project.get("floors")
    if type(floors) is not int or floors<1: raise ValueError("Invalid floor count")
    future=project.get("future_floors",0)
    if type(future) is not int or future<0: raise ValueError("Invalid future floor count")
    area=_positive(project["gross_area_sqft"],"gross area")
    system=project.get("construction_system")
    if system is not None and (not isinstance(system,str) or not system.strip()):
        raise ValueError("Invalid construction system")
    ref=project.get("project_reference")
    if not isinstance(ref,str) or not ref.strip(): raise ValueError("Missing project reference")
    required=set(DEFAULT_REVIEWS)
    required.update(SYSTEM_REVIEWS.get(system,{"construction_system_review"}))
    if floors+future>1: required.add("vertical_load_and_lateral_system_review")
    if future: required.add("future_expansion_structural_review")
    if project.get("basement"): required.update(("excavation_support_review","groundwater_and_waterproofing_review"))
    if project.get("adjacent_buildings"): required.add("neighboring_foundation_and_construction_impact_review")
    for name in additional_reviews:
        if not isinstance(name,str) or not name.strip(): raise ValueError("Invalid additional review")
        required.add(name)
    evidence=evidence or {}; checks=[]
    for name in sorted(required):
        item=evidence.get(name,{})
        status=item.get("status","pending")
        if status not in ("reviewed","pending","rejected"): raise ValueError("Invalid evidence status")
        recorded=status=="reviewed" and bool(item.get("source")) and item.get("project_reference")==ref
        checks.append(dict(review=name,status=status,evidence_recorded=recorded))
    estimate=None
    if budget is not None:
        limit=_positive(budget["limit_inr"],"budget")
        rate=_positive(budget["rate_per_sqft_inr"],"unit rate")
        extras=_positive(budget.get("extras_inr",0),"extras",True)
        contingency=_positive(budget.get("contingency_fraction",0),"contingency",True)
        if contingency>1: raise ValueError("Contingency fraction exceeds one")
        total=(area*rate+extras)*(1+contingency)
        estimate=dict(total_inr=total,remaining_inr=limit-total,within_budget=total<=limit,
                      basis="Caller supplied current-scope gross area and rates")
    return dict(project_reference=ref,floors=floors,future_floors=future,
        construction_system=system,checks=checks,budget=estimate,
        requires_review=system is None or any(not c["evidence_recorded"] for c in checks) or (estimate is not None and not estimate["within_budget"]),
        structural_safety_verified=False,construction_approval=False,
        limitations=["No soil bearing capacity inference, foundation selection or structural load calculation.",
                     "Recorded evidence is not professional verification.",
                     "Budget excludes future work unless explicitly included in supplied scope."])
