"""Detect contradictions in normalized constraints, not arbitrary natural language."""
from math import isfinite
from collections import defaultdict

def detect_conflicts(requirements):
    """Records: id, subject, metric, operator, value, category, description.
    Numeric operators min/max/exact; access operators required/forbidden
    use metric='access' and value=target room ID.
    """
    groups=defaultdict(list); edges=defaultdict(list); seen=set()
    for r in requirements:
        rid=r["id"]; subject=r["subject"]; metric=r["metric"]; op=r["operator"]; v=r["value"]
        if any(not isinstance(x,str) or not x.strip() for x in (rid,subject,metric)) or rid in seen:
            raise ValueError("Invalid or duplicate constraint ID")
        seen.add(rid)
        if metric=="access":
            if op not in ("required","forbidden") or not isinstance(v,str) or not v.strip() or v==subject:
                raise ValueError("Invalid access constraint")
            edges[tuple(sorted((subject,v)))].append(r)
        else:
            if op not in ("min","max","exact") or isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v):
                raise ValueError("Invalid numeric constraint")
            groups[(subject,metric)].append(r)
    conflicts=[]; pairs=set()
    def add(a,b,reason):
        ids=tuple(sorted((a["id"],b["id"])))
        if ids not in pairs:
            pairs.add(ids)
            conflicts.append(dict(id="conflict-"+str(len(conflicts)+1),requirement_ids=list(ids),reason=reason))
    for (subject,metric),items in sorted(groups.items()):
        lower=[r for r in items if r["operator"] in ("min","exact")]
        upper=[r for r in items if r["operator"] in ("max","exact")]
        for a in lower:
            for b in upper:
                if a["value"]>b["value"]:
                    add(a,b,f"Incompatible bounds for {subject}: {metric}")
    for edge,items in sorted(edges.items()):
        for a in items:
            for b in items:
                if a["operator"]=="required" and b["operator"]=="forbidden":
                    add(a,b,"Required and forbidden access for the same room pair")
    return dict(conflicts=conflicts,requires_review=bool(conflicts),
                completeness_verified=False,feasibility_verified=False)
