"""Explicit conflict review. Never mutates or silently relaxes requirements."""
from copy import deepcopy

PRIORITIES=("safety","regulatory","physical","client_required","budget",
            "comfort","vastu","optional")
PROTECTED=frozenset(PRIORITIES[:3])
CONSENT=frozenset(("client_required","budget"))

def resolve_conflicts(requirements, conflicts, *, priority_order=PRIORITIES):
    """Review explicit incompatible sets, without claiming solver feasibility.

    Requirements: id, category, description, optional required (bool).
    Conflicts: id, requirement_ids (at least two), reason.
    Custom order may reorder only non-protected categories.
    """
    order=tuple(priority_order)
    if len(order)!=len(PRIORITIES) or set(order)!=set(PRIORITIES) or order[:3]!=PRIORITIES[:3]:
        raise ValueError("Invalid priority order")
    reqs={}
    for raw in requirements:
        r=deepcopy(raw); rid=r["id"]; cat=r["category"]
        if not isinstance(rid,str) or not rid.strip() or rid in reqs or cat not in PRIORITIES:
            raise ValueError("Invalid or duplicate requirement")
        if not isinstance(r.get("description"),str) or not r["description"].strip():
            raise ValueError("Missing requirement description")
        required=r.get("required",cat in PROTECTED or cat in CONSENT)
        if type(required) is not bool or (cat in PROTECTED|CONSENT and not required):
            raise ValueError("Invalid requirement strength")
        r["required"]=required; reqs[rid]=r
    results=[]; seen=set()
    for c in conflicts:
        cid=c["id"]; ids=c["requirement_ids"]
        if not isinstance(cid,str) or not cid.strip() or cid in seen:
            raise ValueError("Invalid conflict ID")
        if not isinstance(ids,(list,tuple)) or len(ids)<2 or len(set(ids))!=len(ids) or any(i not in reqs for i in ids):
            raise ValueError("Invalid conflict members")
        if not isinstance(c.get("reason"),str) or not c["reason"].strip():
            raise ValueError("Missing conflict reason")
        seen.add(cid)
        ranked=sorted(ids,key=lambda i:(order.index(reqs[i]["category"]),i))
        flexible=[i for i in reversed(ranked) if not reqs[i]["required"]]
        consent=[i for i in reversed(ranked) if reqs[i]["required"] and reqs[i]["category"] not in PROTECTED]
        results.append(dict(id=cid,reason=c["reason"],requirement_ids=ranked,
            protected_ids=[i for i in ranked if reqs[i]["category"] in PROTECTED],
            flexible_review_candidates=flexible,consent_required_candidates=consent,
            status="proposal_required" if flexible else "client_review_required" if consent else "professional_review_required"))
    return dict(conflicts=results,requires_review=bool(results),requirements=list(reqs.values()),
                applied_changes=[],feasibility_verified=False,construction_approval=False)
