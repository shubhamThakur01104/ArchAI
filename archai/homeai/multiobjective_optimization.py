"""Post-solve multiobjective comparison, not a CP-SAT search objective."""
from math import isfinite
from .candidate_selection import rank_candidates

# Advisory objectives only. All normalized scores maximize desirability.
OBJECTIVES=frozenset(("compactness","usable_space","circulation_efficiency",
    "ventilation","daylight","privacy","furniture","plumbing_efficiency",
    "cost_efficiency","vastu"))

def normalize_measurement(value, *, lower, upper, minimize=False):
    """Explicit common anchors; no candidate-relative normalization."""
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v)
           for v in (value,lower,upper)) or upper<=lower or not isfinite(upper-lower):
        raise ValueError("Invalid measurement or normalization anchors")
    if type(minimize) is not bool: raise ValueError("Invalid direction")
    ratio=(min(upper,max(lower,value))-lower)/(upper-lower)
    return 1-ratio if minimize else ratio

def optimize_candidates(candidates, *, required_checks, weights, max_candidates=32):
    """Compare a bounded set of already evaluated candidates.
    Missing objective evidence excludes a candidate from Pareto comparison.
    Caller must supply comparable normalized metrics and validation evidence.
    """
    if type(max_candidates) is not int or not 1<=max_candidates<=128:
        raise ValueError("Invalid candidate limit")
    if not weights or set(weights)-OBJECTIVES: raise ValueError("Unknown or empty objectives")
    candidates=list(candidates)
    if len(candidates)>max_candidates: raise ValueError("Candidate limit exceeded")
    ranked=rank_candidates(candidates,required_checks=required_checks,weights=weights)
    complete=[c for c in ranked["eligible"] if c["score"] is not None]
    incomplete=[c["id"] for c in ranked["eligible"] if c["score"] is None]
    keys=tuple(sorted(weights))
    vectors={c["id"]:tuple(c["candidate"]["metrics"][k] for k in keys) for c in complete}
    def dominates(a,b):
        return all(x>=y for x,y in zip(a,b)) and any(x>y for x,y in zip(a,b))
    frontier=[]; dominated={}
    for c in complete:
        cid=c["id"]
        better=[other["id"] for other in complete if other["id"]!=cid and
                dominates(vectors[other["id"]],vectors[cid])]
        if better: dominated[cid]=better
        else: frontier.append(cid)
    tradeoffs=[]
    if frontier:
        reference=frontier[0]
        for cid in frontier:
            tradeoffs.append(dict(id=cid,relative_to=reference,
                objective_deltas={k:vectors[cid][i]-vectors[reference][i] for i,k in enumerate(keys)}))
    return dict(ranking=ranked,pareto_frontier=frontier,dominated_by=dominated,
                incomplete_candidates=incomplete,tradeoffs=tradeoffs,
                recommended_id=frontier[0] if frontier else None,selected=None,
                search_exhaustive=False,metrics_authenticated=False,
                solver_objective_connected=False,construction_approval=False)
