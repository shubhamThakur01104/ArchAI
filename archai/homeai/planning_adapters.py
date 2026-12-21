"""Explicit adapters for the conceptual planning review stage."""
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

def _adapter(key, fn, classify):
    def run(project, previous):
        if key not in project:
            return dict(status="unknown",issues=["Missing "+key+" inputs"])
        data=fn(**project[key])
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

def build_coordinator(*, vastu_strict=False, accessibility_required=True):
    """Default review policy; no automatic approval or solver mutation.

    Strict Vastu is a client constraint, not a safety override. Callers
    must set the policy explicitly and supply matching mode in input.
    """
    modules=[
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
        data=assess_vastu(**args)
        status,issues=_vastu(data)
        if vastu_strict and not data["checks"]: status,issues="unknown",["No applicable directional checks"]
        return dict(status=status,issues=issues,data=data)
    modules.append(PlanningModule("vastu",vastu,vastu_strict))
    required=[m.name for m in modules if m.mandatory]
    return PlanningCoordinator(modules,required_modules=required)
