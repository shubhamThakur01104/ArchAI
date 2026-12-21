"""Explicit adapters for the conceptual planning review stage."""
from inspect import signature
from .planning_coordinator import PlanningCoordinator, PlanningModule
from .accessibility import assess_accessibility
from .hazard_resilience import assess_hazards
from .construction_feasibility import assess_construction
from .structural_planning import assess_structure
from .rule_engine import evaluate_rules
from .daylight_solar import assess_daylight
from .climate_intelligence import assess_climate
from .site_program import assess_site_program
from .vastu import assess_vastu
from .project_model import prepare_project
from .location_intelligence import assess_location
from .client_planning import assess_client_program
from .planning_rules import validate_access_graph
from .layout_scoring import score_layout
from ..layout.ventilation_analysis import assess_ventilation
from .plot_geometry import PlotGeometry

def _adapter(key, fn, classify):
    def run(project, previous):
        if key not in project:
            return dict(status="unknown",issues=["Missing "+key+" inputs"])
        args=project[key]
        if not isinstance(args,dict):
            return dict(status="unknown",issues=["Expected object for "+key],reason="invalid_input")
        try:
            signature(fn).bind(**args)
        except TypeError as exc:
            return dict(status="unknown",issues=[key+": "+str(exc)],reason="input_contract")
        if any(k in args and not args[k] for k in ("rooms","rules","elements","requirements")):
            return dict(status="unknown",issues=["Empty required evidence for "+key],reason="missing_evidence")
        data=fn(**args)
        status,issues=classify(data)
        return dict(status=status,issues=issues,data=data)
    return run

def _review(data):
    return ("unknown",["Review or evidence outstanding"]) if data["requires_review"] else ("pass",[])

def _rules(data):
    return ("pass",[]) if data["accepted"] else ("fail" if any(c["status"]=="fail" for c in data["blockers"]) else "unknown",["Required rule checks unresolved"])

def _access(data):
    return ("pass",[]) if data["accepted"] else ("fail" if any(c["status"]=="fail" for c in data["checks"]) else "unknown",["Accessibility requirements unresolved"])

def _site(data):
    return ("fail",list(data["errors"])) if data["errors"] else ("pass",[])

def _daylight(data):
    return ("unknown",["Daylight evidence incomplete"]) if not data["rooms"] or any(r["requires_review"] for r in data["rooms"]) else ("pass",[])

def _vastu(data):
    return ("fail",["Directional preferences conflict: "+", ".join(data["violations"])]) if data["violations"] else ("pass",[])

def _structure(data):
    return ("unknown",["Professional structural review required"])

def _plot(project, previous):
    if "plot" not in project: return dict(status="unknown",issues=["Missing survey plot"])
    args=dict(project["plot"])
    grid=args.pop("grid_step_ft",0.5)
    if "width_ft" in args or "depth_ft" in args:
        if "vertices" in args or not {"width_ft","depth_ft"}<=args.keys():
            return dict(status="unknown",issues=["Provide either vertices or both rectangular dimensions"])
        width,depth=args.pop("width_ft"),args.pop("depth_ft")
        plot=PlotGeometry.rectangle(width,depth,**args)
    else:
        plot=PlotGeometry(**args)
    data=plot.describe()
    data.update(plot.buildable_grid(step_ft=grid))
    data["site_bounds_ft"]=plot.bounds
    return dict(status="pass" if data["rectangle_bounds_ft"] else "unknown",
                issues=[] if data["rectangle_bounds_ft"] else ["No conservative grid rectangle found"],data=data)

def _client(data):
    return ("fail",data["conflicts"]) if data["conflicts"] else ("unknown",data["questions"]) if data["questions"] else ("pass",[])

def _budget(data):
    if data["estimate"] is None: return "unknown",["Missing complete budget estimate"]
    if data["estimate"]["remaining_inr"]<0: return "fail",["Budget exceeded"]
    return "pass",[]

def _access_graph(rooms, connections, entry, owners=None):
    return dict(errors=validate_access_graph(rooms,connections,entry,owners))

def _score(data):
    return ("fail",["Strict directional constraint failed"]) if not data["accepted"] else ("unknown",["Layout score incomplete or review required"]) if data["score"] is None or data["requires_review"] else ("pass",[])

def _layout_score(project, previous):
    args=dict(project.get("layout_score",{}))
    plot=previous.get("plot",{}).get("data",{})
    if "site_bounds_ft" in plot: args.setdefault("bounds",plot["site_bounds_ft"])
    if "rooms" not in args or "bounds" not in args:
        return dict(status="unknown",issues=["Missing placed rooms or site bounds"])
    report=dict(args.get("report",{}))
    ventilation=previous.get("ventilation",{})
    if "data" in ventilation: report["ventilation"]=ventilation["data"]
    report["requires_review"]=bool(report.get("requires_review")) or ventilation.get("status")!="pass"
    args["report"]=report
    return _adapter("layout_score",score_layout,_score)({"layout_score":args},previous)

def evaluate_project(project, **policy):
    p=prepare_project(project)
    if "location_assessment" in p: raise ValueError("Derived location assessment cannot be supplied by caller")
    if "location_evidence" in p:
        report=assess_location(p.get("location",{}),p["location_evidence"])
        hazards=p.setdefault("hazards",{})
        if "site_assessments" in hazards and hazards["site_assessments"]!=report["hazard_inputs"]:
            raise ValueError("Conflicting location hazard evidence")
        hazards["site_assessments"]=report["hazard_inputs"]
    return build_coordinator(**policy).evaluate(p)

def _location(project, previous):
    if "location_evidence" not in project: return dict(status="unknown",issues=["Missing location evidence"])
    data=assess_location(project.get("location",{}),project["location_evidence"])
    status,issues=_review(data)
    return dict(status=status,issues=issues,data=data)

def build_coordinator(*, vastu_strict=False, accessibility_required=True):
    """Default review policy; no automatic approval or solver mutation.

    Strict Vastu is a client constraint, not a safety override. Callers
    must set the policy explicitly and supply matching mode in input.
    """
    modules=[
        PlanningModule("location",_location),
        PlanningModule("plot",_plot),
        PlanningModule("client",_adapter("client",assess_client_program,_client)),
        PlanningModule("budget",_adapter("client",assess_client_program,_budget)),
        PlanningModule("architecture",_adapter("architecture",_access_graph,_site)),
        PlanningModule("ventilation",_adapter("ventilation",assess_ventilation,_review),False),
        PlanningModule("layout_score",_layout_score,False,("plot",)),
        PlanningModule("hazards",_adapter("hazards",assess_hazards,_review)),
        PlanningModule("construction",_adapter("construction",assess_construction,_review)),
        PlanningModule("structure",_adapter("structure",assess_structure,_structure)),
        PlanningModule("rules",_adapter("rules",evaluate_rules,_rules)),
        PlanningModule("accessibility",_adapter("accessibility",assess_accessibility,_access),accessibility_required),
        PlanningModule("site_program",_adapter("site_program",assess_site_program,_site)),
        PlanningModule("daylight",_adapter("daylight",assess_daylight,_daylight),False),
        PlanningModule("climate",_adapter("climate",assess_climate,_review),False),
    ]
    def vastu(project,previous):
        args=project.get("vastu")
        if args is None:
            return dict(status="unknown" if vastu_strict else "pass",issues=["Missing strict Vastu inputs"] if vastu_strict else [])
        args=dict(args)
        if vastu_strict: args["mode"]="strict"
        bounds=previous.get("plot",{}).get("data",{}).get("site_bounds_ft")
        if bounds is not None: args.setdefault("bounds",bounds)
        if args.get("mode","off")=="off":
            return dict(status="pass",issues=[])
        if not args.get("rooms") or "bounds" not in args:
            return dict(status="unknown",issues=["Missing placed rooms or site bounds for Vastu"])
        data=assess_vastu(**args)
        status,issues=_vastu(data)
        if vastu_strict and not data["checks"]: status,issues="unknown",["No applicable directional checks"]
        return dict(status=status,issues=issues,data=data)
    modules.append(PlanningModule("vastu",vastu,vastu_strict))
    required=[m.name for m in modules if m.mandatory]
    return PlanningCoordinator(modules,required_modules=required)
