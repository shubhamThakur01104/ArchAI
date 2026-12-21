"""Conceptual structural coordination only, not structural analysis or design.

Coordinates and lengths are feet. Floor 0 denotes the lowest modeled level.
Columns are point references; beams are straight centerline connections.
No member capacity, load transfer, reinforcement or foundation sizing.
"""
from math import isfinite,hypot

def _number(v):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v):
        raise ValueError("Expected finite numeric coordinate")
    return float(v)

def assess_structure(columns, beams, *, alignment_tolerance_ft=0.01,
                     max_review_span_ft=None, future_floors=0, openings=()):
    """Screen caller-proposed geometry; optional span limit is advisory only.

    Columns: id, floor, x, z. Beams: id, start_column_id, end_column_id.
    Openings: id, floor, x, z, width, length (clear rectangular reservation).
    Missing support alignment flags transfer-system review, not proof of failure.
    """
    tol=_number(alignment_tolerance_ft)
    if tol<0: raise ValueError("Negative tolerance")
    limit=None if max_review_span_ft is None else _number(max_review_span_ft)
    if limit is not None and limit<=0: raise ValueError("Invalid review span")
    if type(future_floors) is not int or future_floors<0: raise ValueError("Invalid future floors")
    columns=list(columns); beams=list(beams); openings=list(openings)
    by_id={}
    for c in columns:
        if c["id"] in by_id: raise ValueError("Duplicate column ID")
        if type(c["floor"]) is not int or c["floor"]<0: raise ValueError("Invalid floor")
        by_id[c["id"]]=(c["floor"],_number(c["x"]),_number(c["z"]))
    if len({b["id"] for b in beams})!=len(beams): raise ValueError("Duplicate beam ID")
    if len({o["id"] for o in openings})!=len(openings): raise ValueError("Duplicate opening ID")
    rects=[]
    for o in openings:
        if type(o["floor"]) is not int or o["floor"]<0: raise ValueError("Invalid opening floor")
        x,z,w,l=(_number(o[k]) for k in ("x","z","width","length"))
        if min(w,l)<=0: raise ValueError("Invalid opening size")
        rects.append((o["id"],o["floor"],x,z,x+w,z+l))
    flags=[]; spans=[]; edges=set(); connected=set()
    def flag(kind,**data): flags.append(dict(kind=kind,**data))
    if not columns: flag("missing_column_grid")
    if not beams: flag("missing_beam_network")
    for i,(f,x,z) in by_id.items():
        if f>0 and not any(g==f-1 and hypot(x-u,z-v)<=tol for g,u,v in by_id.values()):
            flag("vertical_alignment_review",column_id=i)
        for oid,g,a,b,c,d in rects:
            if f==g and a<=x<=c and b<=z<=d: flag("column_opening_conflict",column_id=i,opening_id=oid)
    def intersects(x,z,u,v,a,b,c,d):
        lo,hi=0.,1.
        for p,q in ((-(u-x),x-a),(u-x,c-x),(-(v-z),z-b),(v-z,d-z)):
            if p==0:
                if q<0: return False
            else:
                t=q/p
                if p<0: lo=max(lo,t)
                else: hi=min(hi,t)
                if lo>hi: return False
        return True
    for beam in beams:
        i,j=beam["start_column_id"],beam["end_column_id"]
        if i not in by_id or j not in by_id or i==j: raise ValueError("Invalid beam endpoints")
        f,x,z=by_id[i]; g,u,v=by_id[j]
        if f!=g: raise ValueError("Beam endpoints must share floor")
        edge=frozenset((i,j))
        if edge in edges: flag("duplicate_beam_connection",beam_id=beam["id"])
        edges.add(edge); connected.update((i,j))
        span=hypot(x-u,z-v)
        if span<=tol: flag("coincident_beam_endpoints",beam_id=beam["id"])
        spans.append(dict(beam_id=beam["id"],centerline_span_ft=span))
        if limit is not None and span>limit: flag("span_review",beam_id=beam["id"],span_ft=span)
        for oid,h,a,b,c,d in rects:
            if f==h and intersects(x,z,u,v,a,b,c,d): flag("beam_opening_coordination",beam_id=beam["id"],opening_id=oid)
    for i in by_id:
        if i not in connected: flag("isolated_column_review",column_id=i)
    if future_floors: flag("future_expansion_engineering_review",additional_floors=future_floors)
    return dict(flags=flags,spans=spans,requires_review=True,
                geometric_flags_present=bool(flags),structural_safety_verified=False,
                construction_approval=False,
                limitations=["Centerline geometry only; no member dimensions or actual clear spans.",
                             "Connectivity and alignment do not establish a valid load path.",
                             "No slab, wall, lateral system, soil, load or capacity analysis.",
                             "Professional structural review required even with no geometric flags."])
