"""Read-only comparison of realized conceptual proposals, not approval."""
from .multiobjective_optimization import optimize_candidates

OBJECTIVES = frozenset(("compactness","usable_space","ventilation","furniture","cost_efficiency"))
REQUIRED = ("requirements","dimensions","overlap","physical_geometry",
            "internal_openings","circulation","entrance_realization","window_realization",
            "confirmed_knowledge","dimension_bounds")

def compare_proposals(schedules, *, weights, ranges):
    if not weights or set(weights)-OBJECTIVES:
        raise ValueError("Select supported advisory objectives")
    candidates=[]
    for schedule in schedules:
        for proposal in schedule.get("geometry_review",{}).get("candidates",[]):
            checks=dict(proposal["checks"])
            checks["confirmed_knowledge"]="fail" if schedule["knowledge_conflicts"] else "pass"
            checks["dimension_bounds"]="pass" if all(
                r["id"] not in ranges or all(a<=v<=b for a,v,b in zip(
                    ranges[r["id"]][0],(r["width"],r["length"]),ranges[r["id"]][2]))
                for r in schedule["rooms"]) else "fail"
            review=proposal.get("placed_functional_review",{})
            metrics=dict(proposal.get("metrics",{}))
            if review.get("status")=="review_required":
                metrics["usable_space"]=review["space"]["clear_fraction"]
                furniture=review["furniture"]
                supplied=[f for f in furniture if f["status"]!="unknown"]
                count=sum(len(f["placed"])+len(f["unplaced"]) for f in supplied)
                if count:
                    metrics["furniture"]=sum(len(f["placed"]) for f in supplied)/count
                cost=review["cost"]
                if cost.get("status") in ("over_budget","scenario_within_budget"):
                    total=cost["estimate_inr"]
                    limit=total+cost["remaining_inr"]
                    if total>0 and limit>0:
                        metrics["cost_efficiency"]=min(1,limit/total)
            candidates.append(dict(id=schedule["label"]+":"+proposal["id"],
                                   checks=checks,metrics=metrics))
    result=optimize_candidates(candidates,required_checks=REQUIRED,weights=weights)
    ranking=result["ranking"]
    return dict(status="advisory_comparison",weights=dict(weights),
                ranked=[dict(id=c["id"],score=c["score"],missing_metrics=c["missing_metrics"],
                             metrics=c["candidate"]["metrics"]) for c in ranking["eligible"]],
                rejected=ranking["rejected"],pareto_frontier=result["pareto_frontier"],
                tradeoffs=result["tradeoffs"],advisory_preferred_id=result["recommended_id"],
                selected=None,approved=False,construction_approval=False,
                configured_rules_verified=False,search_exhaustive=False,
                limitations=["Only geometry-screened proposals compared; statutory rules remain unknown.",
                             "Furniture score covers supplied items only; ventilation is window coverage.",
                             "Cost score is capped budget adequacy using footprint proxy, not a quantity survey.",
                             "Parking, stairs, daylight, airflow and structural safety are not ranked or certified.",
                             "Missing weighted evidence prevents scoring; no solver rerun or automatic selection."])
