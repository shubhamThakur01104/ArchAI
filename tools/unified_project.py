"""Coordinate existing drawing engines without modifying their source geometry."""
import json
from pathlib import Path
from uuid import uuid4
from tools.floorplan_generator import generate_floorplan
from tools.building_services import generate_building_services
from tools.construction_planner import generate_construction_plan
from tools.elevation_generator import generate_elevation
from tools.validation import validate_output_path
from archai.layout.dxf_export import verify_dxf_geometry

def generate_project_package(request, options=None):
    options = options or {}
    modules = ("electrical", "plumbing", "structure", "estimate", "elevation")
    if not isinstance(options, dict) or set(options)-set(modules):
        raise ValueError("Unknown package options")
    if any(not isinstance(v,dict) or "floorplan_folder" in v for v in options.values()):
        raise ValueError("Module options must be objects without source overrides")
    result = generate_floorplan(**request)
    stages = {"architecture": result}
    summary = dict(success=False, status="architecture_failed", stages=stages,
                   conceptual=True, requires_review=True, requires_engineering_review=True)
    if not result.get("success") or not (result.get("validation") or {}).get("overall_valid") or not (result.get("adjacency_validation") or {}).get("passed"):
        stages.update({k:{"status":"blocked"} for k in modules})
        return summary
    base = Path(result["output_files"]["dxf_path"])
    validate_output_path(Path("output"),base)
    if not verify_dxf_geometry(base,result["rooms"])["valid"]:
        stages.update({k:{"status":"blocked"} for k in modules})
        summary["error"]="Architectural DXF verification failed"
        return summary
    saved=json.loads(Path(result["output_files"]["report_path"]).read_text(encoding="utf-8"))
    rules=saved.get("architectural_rules")
    summary["architectural_rules"]=rules
    if not rules or rules["known_violations"]:
        stages.update({k:{"status":"blocked"} for k in (*modules,"cost")})
        summary["status"]="architectural_review_required"
        summary["source_dxf"]=str(base)
        return summary
    folder=base.parent.name
    summary["source_dxf"]=str(base)
    summary["floorplan_folder"]=folder
    # Independent stages retain partial results; never regenerate the base.
    for kind in modules:
        if kind not in options:
            stages[kind]={"status":"needs_inputs"}
            continue
        try:
            opts=options[kind]
            if kind in ("electrical","plumbing"):
                response=generate_building_services(folder,**{kind:opts})
                stage=response["services"][kind]
            elif kind in ("structure","estimate"):
                response=generate_construction_plan(folder,**{kind:opts})
                stage=response["results"][kind]
            else:
                response=generate_elevation(folder,**opts)
                stage=dict(response,status="generated" if response.get("success") else "error")
            stages[kind]=dict(stage,report_path=response.get("report_path"))
        except Exception as exc:
            stages[kind]={"status":"error","error":str(exc)}
    estimate=stages["estimate"]
    stages["cost"]={"status":"generated","cost":estimate["cost"]} if estimate.get("status")=="generated" and estimate.get("cost") is not None else {"status":"needs_inputs" if estimate.get("status") in ("generated","needs_inputs") else "blocked"}
    complete=all(stages[k]["status"]=="generated" for k in (*modules,"cost"))
    summary.update(success=complete,status="generated_requires_review" if complete else "partial",
                   limitations=["Single-storey conceptual package only.",
                                "Designer inputs are required for services, structural geometry, elevations and rates.",
                                "Shared architectural source does not establish cross-discipline clash clearance or engineering compliance."])
    path=base.parent/("package_"+uuid4().hex[:12]+".json")
    validate_output_path(Path("output"),path)
    summary["report_path"]=str(path)
    with path.open("x",encoding="utf-8") as stream:
        json.dump(summary,stream,indent=2)
    return summary
