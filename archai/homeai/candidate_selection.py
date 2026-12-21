"""Rank evaluated candidates without treating missing checks as success."""
from math import isfinite
from copy import deepcopy

def rank_candidates(candidates, *, required_checks, weights):
    required=list(required_checks)
    if not required or len(set(required))!=len(required) or any(not isinstance(k,str) or not k.strip() for k in required):
        raise ValueError("Explicit unique required checks needed")
    if not weights or any(isinstance(w,bool) or not isinstance(w,(int,float)) or not isfinite(w) or w<=0 for w in weights.values()):
        raise ValueError("Positive finite weights required")
    total=sum(weights.values())
    if not isfinite(total): raise ValueError("Weight overflow")
    eligible=[]; rejected=[]; seen=set()
    for c in candidates:
        cid=c["id"]
        if not isinstance(cid,str) or not cid.strip() or cid in seen: raise ValueError("Invalid candidate ID")
        seen.add(cid)
        checks=c.get("checks",{})
        blockers=[k for k in required if checks.get(k)!="pass"]
        if blockers:
            rejected.append(dict(id=cid,blockers=blockers)); continue
        metrics=c.get("metrics",{})
        missing=[]; score=0
        for k,w in weights.items():
            v=metrics.get(k)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or not 0<=v<=1:
                missing.append(k)
            else: score+=v*(w/total)
        eligible.append(dict(id=cid,score=None if missing else score,missing_metrics=missing,
                             candidate=deepcopy(c)))
    eligible.sort(key=lambda c:(c["score"] is None,-(c["score"] or 0),c["id"]))
    return dict(eligible=eligible,rejected=rejected,selected=None,
                checks_authenticated=False,construction_approval=False)

def select_candidate(report, candidate_id, *, client_approved=False):
    if client_approved is not True: raise ValueError("Explicit client approval required")
    matches=[c for c in report["eligible"] if c["id"]==candidate_id]
    if len(matches)!=1 or matches[0]["score"] is None:
        raise ValueError("Candidate not eligible for selection")
    return dict(selected=deepcopy(matches[0]["candidate"]),client_approved=True,
                construction_approval=False)
