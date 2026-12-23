"""Opt-in conceptual planning pipeline. Never exports or approves construction."""
from copy import deepcopy
from .solver_constraints import compile_constraints
from .design_feasibility import assess_feasibility
from .intelligent_candidate_generation import generate_candidates
from .trusted_candidate_validation import validate_candidate
from .multiobjective_optimization import optimize_candidates
from .candidate_quality import evaluate_candidate_quality, evaluate_spatial_composition
from ..layout.wall_generator import generate_walls
from ..layout.drawing_intent import plan_drawing_inputs
from ..layout.door_placement import place_doors
from ..layout.entrance_placement import place_entrance
from ..layout.window_placement import place_windows
from ..layout.opening_geometry import cut_openings

def plan_candidates(rooms, requirements, *, solver_options, feasibility_inputs,
                    rules, jurisdiction=None, plot_geometry=None, blocked_sides=(),
                    weights=None, generation_options=None, geometry_only=False):
    """Return conceptual proposals; required checks are fixed, not caller flags."""
    rooms=deepcopy(list(rooms)); requirements=deepcopy(list(requirements))
    rules=deepcopy(list(rules)); opts=deepcopy(solver_options)
    blocked_sides=tuple(blocked_sides)
    if set(blocked_sides)-{"north","south","east","west"}: raise ValueError("Invalid blocked facade")
    weights={"compactness":1,"ventilation":1} if weights is None else dict(weights)
    if not weights or set(weights)-{"compactness","ventilation","privacy","furniture"}:
        raise ValueError("Only measured compactness, window coverage, privacy and furniture fit supported")
    x,z,X,Z=opts["allowed_bounds"]
    feasibility_inputs=dict(feasibility_inputs)
    capacity=(X-x)*(Z-z)
    if feasibility_inputs["buildable_area_sqft"]>capacity+1e-8:
        raise ValueError("Area capacity exceeds solver envelope")
    compiled=compile_constraints(requirements)
    feasibility=assess_feasibility(rooms,**feasibility_inputs)
    report=dict(status="review_required",compiled=compiled,feasibility=feasibility,
                generation=None,validation=[],optimization=None,selected=None,
                construction_approval=False)
    geometry_preflight = (geometry_only and not feasibility["blockers"]
                          and set(feasibility["missing"]) <= {"budget"})
    blockers=[]
    if not compiled["ready_for_solver"]:
        blockers.append("Constraint compilation requires review")
    if feasibility["status"]!="necessary_checks_passed" and not geometry_preflight:
        blockers.append("Feasibility preflight requires review")
    if not rules and not geometry_only:
        blockers.append("Configured rules required")
    report["preflight"]=dict(status="blocked" if blockers else "passed",
        blockers=blockers, geometry_only=geometry_only)
    if blockers: return report
    opts["require_window_hosts"]=True
    opts["blocked_window_sides"]=blocked_sides
    generated=generate_candidates(rooms,requirements,solver_options=opts,**(generation_options or {}))
    report["generation"]=generated
    required=["requirements","dimensions","overlap","physical_geometry","internal_openings",
              "circulation","configured_rules","entrance_realization","window_realization"]
    if geometry_only and not rules:
        required.remove("configured_rules")
    if plot_geometry is not None: required.append("polygon_containment")
    required.extend(["privacy","furniture_fit","usable_circulation"])
    evaluated=[]
    for proposal in generated["candidates"]:
        placed=deepcopy(proposal["rooms"])
        # Restore approved ownership metadata rather than trusting solver mirrors.
        expected=rooms+deepcopy(proposal.get("auto_added_rooms", []))
        original={r["id"]:r for r in expected}
        for r in placed:
            for key in ("bathroom_role","assigned_to","attached_to_id"):
                r.pop(key,None)
                if key in original[r["id"]]: r[key]=original[r["id"]][key]
        checks={k:"unknown" for k in required}; metrics={}; issues={}; openings=[]; quality=None
        try:
            pw,pl=opts["plot_width"],opts["plot_length"]
            bounds=opts["allowed_bounds"]; entry=opts["entry_room_id"]; side=opts["entrance_boundary"]
            walls=generate_walls(placed,pw,pl,allowed_bounds=bounds)
            intent=plan_drawing_inputs(placed,pw,pl,entrance_room=entry,road_side=side,allowed_bounds=bounds)
            doors=place_doors(walls,intent["connections"],entrance_room=entry,
                room_ids=[r["id"] for r in placed],private_rooms=intent["private_rooms"],ensuite_owners=intent["ensuite_owners"])
            entrance=place_entrance(placed,walls,entry,side,pw,pl,existing_openings=doors)
            windows=place_windows(placed,walls,intent["window_requests"],existing_openings=doors+[entrance],blocked_sides=blocked_sides)
            openings=doors+[entrance]+windows
            cut=cut_openings(walls,openings)
            audit=validate_candidate(placed,expected,plot_width=pw,plot_length=pl,
                allowed_bounds=bounds,entry_room_id=entry,owners=intent["ensuite_owners"],
                doors=[dict(d,partition_id=d["wall_id"]) for d in doors],
                rules=rules,jurisdiction=jurisdiction,plot_geometry=plot_geometry)
            checks.update(audit["checks"]); issues.update(audit["issues"])
            for k in ("entrance_realization","window_realization"):
                checks[k]="pass"; issues[k]=[]
            # Fixed windows establish coverage only, not openable area or airflow.
            requested=set(intent["window_requests"])
            covered={w["room_id"] for w in windows}
            if requested!=covered:
                checks["window_realization"]="fail"; issues["window_realization"]=["Window schedule mismatch"]
            metrics={"ventilation":len(covered&requested)/len(requested) if requested else None}
            composition=evaluate_spatial_composition(placed)
            metrics["compactness"]=composition["footprint_fill"]*composition["perimeter_efficiency"]
            # The shared solver already evaluated its winning geometry.
            # Never reuse a winner's furniture for a different portfolio variant.
            seed=(proposal.get("solver_result") or {}).get("_drawing_reuse") or {}
            matches=all(seed.get(k)==v for k,v in (
                ("rooms",placed),("walls",walls),("specs",doors+[entrance]),
                ("requests",intent["furniture_requests"]),("passage_ft",2.5),("grid_ft",.25)))
            optimized=seed.get("optimized") if matches else None
            quality=evaluate_candidate_quality(placed,cut,intent,audit["connections"] or [],
                blocked_sides=blocked_sides,optimized=optimized)
            quality["solver_optimization_reused"]=optimized is not None
            metrics.update(quality["metrics"])
            # Refine only before approval, preserving room rectangles and door hosts.
            refinement={"attempted":False,"accepted":False}
            if any(quality["checks"][k]=="fail" for k in ("furniture_fit","usable_circulation")):
                from ..layout.drawing_pipeline import _optimize_joint
                refinement["attempted"]=True
                try:
                    trial_doors, optimization = _optimize_joint(
                        placed,walls,doors+[entrance],intent["furniture_requests"],
                        max_attempts=3,passage_ft=2.5,grid_ft=.25)
                    trial_windows=place_windows(placed,walls,intent["window_requests"],
                        existing_openings=trial_doors,blocked_sides=blocked_sides)
                    trial_specs=trial_doors+trial_windows
                    trial_cut=cut_openings(walls,trial_specs)
                    trial_audit=validate_candidate(placed,expected,plot_width=pw,plot_length=pl,
                        allowed_bounds=bounds,entry_room_id=entry,owners=intent["ensuite_owners"],
                        doors=[dict(d,partition_id=d["wall_id"]) for d in trial_doors if d["id"]!="main_entrance"],
                        rules=rules,jurisdiction=jurisdiction,plot_geometry=plot_geometry)
                    trial_quality=evaluate_candidate_quality(placed,trial_cut,intent,trial_audit["connections"] or [],blocked_sides=blocked_sides,optimized=optimization)
                    if (all(trial_quality["checks"][k]=="pass" for k in quality["checks"])
                        and all(trial_audit["checks"].get(k)=="pass" for k in required
                            if k not in ("entrance_realization","window_realization","privacy","furniture_fit","usable_circulation"))
                        and next((d for d in trial_doors if d["id"]=="main_entrance"),None)==entrance
                        and {w["room_id"] for w in trial_windows}==requested):
                        openings=trial_specs
                        checks["window_realization"]="pass"
                        issues["window_realization"]=[]
                        metrics["ventilation"]=1.0 if requested else None
                        quality=trial_quality
                        metrics.update(quality["metrics"])
                        checks.update({k:v for k,v in trial_audit["checks"].items() if k not in ("entrance_realization","window_realization")})
                        refinement["accepted"]=True
                except (ValueError,KeyError,TypeError,RuntimeError) as exc:
                    refinement["error"]=str(exc)
            quality["spatial_composition"]=composition
            quality["refinement"]=refinement
            checks.update(quality["checks"])
            issues["privacy"]=quality["privacy_errors"]
            issues["furniture_fit"]=quality["furniture_audit"]["issues"]+list(quality["collisions"])+list(quality["furniture"]["unplaced"])
            issues["usable_circulation"]=[quality["circulation"]] if checks["usable_circulation"]!="pass" else []
        except (ValueError,KeyError,TypeError,RuntimeError) as exc:
            checks["internal_openings"]="fail"; issues["pipeline"]=[str(exc)]
        evaluated.append(dict(id=proposal["id"],rooms=placed,auto_added_rooms=deepcopy(proposal.get("auto_added_rooms", [])),checks=checks,metrics=metrics,openings=openings,issues=issues,quality=quality))
    report["validation"]=evaluated
    report["optimization"]=optimize_candidates(evaluated,required_checks=required,weights=weights)
    report["optimization"]["shortlist"]=[c["id"] for c in report["optimization"]["ranking"]["eligible"] if c["score"] is not None][:3]
    report["status"]="conceptual_proposals_ready" if report["optimization"]["recommended_id"] and not geometry_only else "review_required"
    report["geometry_only"]=geometry_only
    return report
