"""Necessary feasibility checks and bounded alternative search without solver changes."""
from copy import deepcopy
from math import isfinite
import json
from pathlib import Path
from tools.floorplan_generator import generate_floorplan, MAX_ROOMS, MAX_PLOT_DIMENSION
from tools.validation import validate_dimension

def assess_feasibility(request):
    errors=[]
    w=validate_dimension("plot_width",request["plot_width"])
    l=validate_dimension("plot_length",request["plot_length"])
    setbacks=request.get("setbacks") or {}
    if set(setbacks)-{"north","south","east","west"}:
        raise ValueError("Use cardinal setback keys")
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<0 for v in setbacks.values()):
        raise ValueError("Invalid setbacks")
    cw=w-setbacks.get("west",0)-setbacks.get("east",0)-1.5
    cl=l-setbacks.get("south",0)-setbacks.get("north",0)-1.5
    if min(cw,cl)<=0: errors.append("No clear building envelope")
    rooms=request["rooms"]
    if not 1<=len(rooms)<=MAX_ROOMS or max(w,l)>MAX_PLOT_DIMENSION:
        errors.append("Request exceeds generator limits")
    area=0
    ids=set()
    for r in rooms:
        a=validate_dimension("room width",r["width"])
        b=validate_dimension("room length",r["length"])
        area+=a*b
        if r["id"] in ids: errors.append("Duplicate room ID")
        ids.add(r["id"])
        if a>cw or b>cl: errors.append(f"{r['id']} exceeds clear envelope")
    available=max(0,cw)*max(0,cl)
    if area>available+1e-6: errors.append("Requested room area exceeds clear envelope")
    pairs=[]
    for key in ("required_adjacencies","forbidden_adjacencies"):
        group=set()
        for edge in request.get(key) or []:
            a,b=edge["source"],edge["target"]
            if a==b or a not in ids or b not in ids: errors.append("Invalid adjacency reference")
            group.add(tuple(sorted((a,b))))
        pairs.append(group)
    if pairs[0]&pairs[1]: errors.append("Contradictory adjacency requirements")
    return dict(success=True,status="blocked" if errors else "necessary_checks_passed",
                errors=errors,clear_width_ft=cw,clear_length_ft=cl,
                clear_area_ft2=available,requested_area_ft2=area,
                remaining_area_ft2=available-area,
                limitations=["Area and dimension checks are necessary only; partitions, circulation and packing may make the request infeasible."])

def _signature(rooms):
    return tuple(sorted((r["id"],*(round(float(r[k]),2) for k in ("x","z","width","length"))) for r in rooms))

def generate_layout_alternatives(request, count=3, *, vastu_mode='off', north_angle_deg=90, weights=None):
    if isinstance(count,bool) or not isinstance(count,int) or not 2<=count<=4:
        raise ValueError("Request 2 to 4 alternatives")
    preflight=assess_feasibility(request)
    if preflight["errors"]:
        return dict(success=False,feasibility=preflight,alternatives=[],attempts=[])
    rooms=request["rooms"]
    orders=[list(rooms),list(reversed(rooms)),sorted(rooms,key=lambda r:(-r["width"]*r["length"],r["id"])),sorted(rooms,key=lambda r:(r["type"],r["id"]))]
    seen_orders=set(); seen_layouts=set(); alternatives=[]; attempts=[]
    for order in orders:
        if len(alternatives)>=count: break
        key=tuple(r["id"] for r in order)
        if key in seen_orders: continue
        seen_orders.add(key)
        args=deepcopy(request); args["rooms"]=deepcopy(order)
        result=generate_floorplan(**args)
        attempt=dict(status=result.get("status"),error=result.get("error"),output_files=result.get("output_files",{}))
        attempts.append(attempt)
        if not result.get("success") or not result.get("validation",{}).get("overall_valid") or not result.get("adjacency_validation",{}).get("passed"):
            continue
        sig=_signature(result["rooms"])
        if sig in seen_layouts:
            attempt["duplicate"]=True
            continue
        seen_layouts.add(sig)
        report=json.loads(Path(result["output_files"]["report_path"]).read_text(encoding="utf-8"))
        metrics=dict(missing_windows=len(report["missing_windows"]),collisions=len(report["collisions"]),
                     unplaced_furniture=len(report["furniture"]["unplaced"]),
                     auto_added_area_ft2=sum(r["width"]*r["length"] for r in result.get("auto_added_rooms",[])))
        from archai.homeai.layout_scoring import score_layout
        scoring=score_layout(result['rooms'],report,(0,0,request['plot_width'],request['plot_length']),vastu_mode=vastu_mode,north_angle_deg=north_angle_deg,weights=weights)
        if not scoring['accepted']:
            attempt['vastu_rejected']=scoring['vastu']['violations']
            continue
        rank_key=[int(bool(report["requires_review"])),metrics["missing_windows"],metrics["collisions"],metrics["unplaced_furniture"],metrics["auto_added_area_ft2"],-(scoring["score"] or 0)]
        alternatives.append(dict(result=result,metrics=metrics,scoring=scoring,rank_key=rank_key,requires_review=report["requires_review"]))
    alternatives.sort(key=lambda a:a["rank_key"])
    for i,a in enumerate(alternatives,1): a["rank"]=i
    return dict(success=bool(alternatives),requested_count=count,unique_count=len(alternatives),
                feasibility=preflight,alternatives=alternatives,attempts=attempts,
                limitations=["At most four room-order permutations; solver may return identical layouts.",
                             "Ranking prioritizes review flags, missing windows, collisions, unplaced furniture, then added circulation area; not architectural certification.",
                             "Duplicate generated files are retained; no destructive cleanup."])


def consult_constraints(request, context=None, failure=None):
    """Read-only design consultation. Options are proposals, never approved changes."""
    context = context or {}
    failure = failure or {}
    try:
        feasibility = assess_feasibility(request)
    except (KeyError, TypeError, ValueError) as exc:
        feasibility = dict(status="incomplete", errors=[str(exc)])
    available = feasibility.get("clear_area_ft2")
    requested = feasibility.get("requested_area_ft2")
    deficit = max(0, requested - available) if available is not None and requested is not None else None
    options = []
    def add(key, title, benefit, consequence, decision):
        options.append(dict(id=key, title=title, benefit=benefit, consequences=consequence,
                            client_decision=decision, feasibility="not_verified"))
    if feasibility["status"] == "incomplete":
        add("complete_brief", "Complete the design brief", "Avoid guessing mandatory constraints",
            "Additional information is needed before geometry can be assessed.",
            "Confirm missing plot, room or setback information; allow architect-proposed room sizes if desired.")
    else:
        add("compact", "Review flexible room sizes", "Potentially reduce required floor area",
            "Smaller rooms may reduce furniture clearance, comfort and storage; minimum standards must be checked.",
            "Which room dimensions may be revised?")
        add("combine", "Combine compatible functions", "Potentially reduce partitions and circulation",
            "Less separation and acoustic privacy; mandatory functions must remain.",
            "May living/dining or kitchen/storage share space?")
        add("additional_floor", "Consider an additional floor", "Potentially retain more room area and privacy",
            "Higher cost, stairs, structural design and local height/FAR approval required.",
            "Would the client consider another floor and a revised budget?")
        add("phased", "Phase flexible or future requirements", "Potentially reduce initial construction scope",
            "Deferred facilities and future construction disruption; structural provision requires review.",
            "Which explicitly flexible or future requirements can be deferred?")
    budget = context.get("budget")
    rate = budget.get("rate_per_sqft_inr") if isinstance(budget, dict) else None
    for option in options:
        if option["id"] == "additional_floor":
            option["cost_basis"] = dict(rate_per_sqft_inr=rate,
                additional_area_ft2=None, estimated_cost_inr=None,
                note="Additional gross floor area, stair and structural costs must be established before estimating.")
    return dict(status="awaiting_client_decision", feasibility=feasibility,
                area_deficit_ft2=deficit, generation_failure=failure.get("error") or failure.get("status"),
                alternatives=options, question="Which trade-off is acceptable: room size, shared functions, budget or phased construction?",
                requirements_changed=False, requires_approval=True,
                limitations=["Area screening is not proof of geometric feasibility.",
                             "A failed search does not establish global infeasibility.",
                             "No mandatory room, setback, budget or floor count is changed automatically."])
