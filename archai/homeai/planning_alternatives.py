"""Evaluate explicit candidate programs without changing the original request."""
from copy import deepcopy
from .design_feasibility import assess_feasibility

def review_alternatives(rooms, alternatives, *, feasibility_inputs, protected_room_ids=()):
    original=deepcopy(list(rooms))
    by_id={r["id"]:r for r in original}
    if len(by_id)!=len(original): raise ValueError("Duplicate original room ID")
    protected=set(protected_room_ids)
    if not protected<=set(by_id): raise ValueError("Unknown protected room")
    baseline=assess_feasibility(original,**feasibility_inputs)
    results=[]; seen=set()
    for a in alternatives:
        aid=a["id"]
        if not isinstance(aid,str) or not aid.strip() or aid in seen: raise ValueError("Invalid alternative ID")
        seen.add(aid)
        candidate=deepcopy(list(a["rooms"]))
        indexed={r["id"]:r for r in candidate}
        if len(indexed)!=len(candidate): raise ValueError("Duplicate candidate room")
        changed=sorted(i for i in by_id if indexed.get(i)!=by_id[i])
        added=sorted(set(indexed)-set(by_id))
        if protected.intersection(changed):
            results.append(dict(id=aid,status="rejected",reason="Protected room changed",changed_room_ids=changed))
            continue
        report=assess_feasibility(candidate,**feasibility_inputs)
        results.append(dict(id=aid,status="proposal",rooms=candidate,changed_room_ids=changed,
            added_room_ids=added,requires_client_approval=bool(changed or added),
            feasibility=report,clear_area_saved_sqft=baseline["clear_area_sqft"]-report["clear_area_sqft"]))
    return dict(baseline=baseline,alternatives=results,selected=None,
                geometry_verified=False,construction_approval=False)
