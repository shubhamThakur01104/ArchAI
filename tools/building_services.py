"""Generate separate conceptual service drawings from a saved ArchAI floorplan."""
import json
from pathlib import Path
from uuid import uuid4
from .validation import validate_output_path, validate_dimension
from archai.layout.dxf_export import verify_dxf_geometry
from archai.layout.electrical_pipeline import build_electrical_plan
from archai.layout.plumbing_pipeline import build_plumbing_plan

OUTPUT_DIR = Path("output")


def generate_building_services(floorplan_folder, electrical=None, plumbing=None, *, minimum_separation_ft=None):
    """Use a completed floorplan; explicit service options are designer inputs."""
    if electrical is None and plumbing is None:
        raise ValueError("Request electrical, plumbing, or both")
    if not isinstance(floorplan_folder, str) or Path(floorplan_folder).name != floorplan_folder:
        raise ValueError("Supply the result folder name only")
    folder = OUTPUT_DIR / floorplan_folder
    validate_output_path(OUTPUT_DIR, folder)
    base = folder / (floorplan_folder + ".dxf")
    data_path = folder / (floorplan_folder + ".json")
    for path in (base, data_path):
        validate_output_path(OUTPUT_DIR, path)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    if data.get("status") != "solved":
        raise ValueError("A solved architectural floorplan is required")
    report = data["drawing"]
    check = verify_dxf_geometry(base, report["rooms"])
    if not check["valid"]:
        raise ValueError("Base DXF does not match saved room geometry")
    width = validate_dimension("plot_width", data["plot"]["width"])
    length = validate_dimension("plot_length", data["plot"]["length"])
    options = {}
    allowed = {
        "electrical": {"board_room", "board_origin", "fan_rooms", "socket_requests",
                       "switch_rooms", "light_area_ft2", "clearance_ft", "grid_ft", "show_associations", "routing"},
        "plumbing": {"requests", "tank_location", "drain_location", "tank_level",
                     "placement_options", "show_associations", "fixture_ports", "supply_routing", "drainage_routing"},
    }
    for kind, supplied, required in (
        ("electrical", electrical, {"board_room", "board_origin"}),
        ("plumbing", plumbing, {"requests", "tank_location", "drain_location"}),
    ):
        if supplied is None:
            continue
        if not isinstance(supplied, dict) or set(supplied)-allowed[kind] or required-set(supplied):
            raise ValueError(f"Invalid or missing {kind} options")
        options[kind] = dict(supplied)
    # A unique subfolder preserves earlier outputs and the architectural source.
    target = folder / ("services_" + uuid4().hex[:12])
    validate_output_path(OUTPUT_DIR, target)
    target.mkdir(exist_ok=False)
    results = {}
    for kind, opts in options.items():
        try:
            if kind == "electrical":
                result = build_electrical_plan(report, base_dxf=base,
                    output_dxf=target / "electrical.dxf", **opts)
            else:
                requests = opts.pop("requests")
                result = build_plumbing_plan(report, width, length, requests,
                    base_path=base, output_path=target / "plumbing.dxf", **opts)
            results[kind] = dict(status="generated", **result)
        except Exception as exc:
            results[kind] = dict(status="error", error=str(exc), requires_review=True)
    summary = dict(success=all(r["status"]=="generated" for r in results.values()),
                   conceptual=True, requires_engineering_review=True,
                   requires_review=True, source_dxf=str(base), services=results)
    pl=results.get("plumbing",{})
    el=results.get("electrical",{})
    supply=pl.get("supply_routing")
    drainage=pl.get("drainage_routing")
    wiring=el.get("routing")
    route_reports=[r for r in (supply,drainage,wiring) if r is not None]
    if route_reports:
        try:
            from archai.layout.service_clashes import audit_service_clashes
            from archai.layout.service_route_export import export_service_routes
            clashes=audit_service_clashes(supply,drainage,wiring,
                                         minimum_separation_ft=minimum_separation_ft)
            summary["clashes"]=clashes
            # Use the original architecture for a combined route-only overlay.
            summary["route_export"]=export_service_routes(base,target/"service_routes.dxf",
                                                          route_reports,clashes=clashes)
        except Exception as exc:
            summary["success"]=False
            summary["route_export"]=dict(status="error",error=str(exc))
    report_path = target / "services_report.json"
    summary["report_path"] = str(report_path)
    with report_path.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2)
    return summary


_POINT = {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}
_IDS = {"type": "array", "items": {"type": "string"}}
TOOL_SPEC = {
    "name": "generate_building_services",
    "description": "Create separate conceptual electrical and/or plumbing DXFs from a saved floorplan. Ask for explicit board, tank, drain and fixture inputs. Dashed associations are not installation routes.",
    "function": generate_building_services,
    "parameters": {
        "type": "object",
        "required": ["floorplan_folder"],
        "properties": {
            "floorplan_folder": {"type": "string", "description": "Existing result folder name under output"},
            "electrical": {"type": "object", "required": ["board_room", "board_origin"],
                "properties": {"board_room": {"type": "string"}, "board_origin": _POINT,
                    "fan_rooms": _IDS, "switch_rooms": _IDS,
                    "socket_requests": {"type": "object", "additionalProperties": {"type": "integer"}},
                    "show_associations": {"type": "boolean"}}},
            "plumbing": {"type": "object", "required": ["requests", "tank_location", "drain_location"],
                "properties": {"tank_location": _POINT, "drain_location": _POINT,
                    "tank_level": {"type": "string"},
                    "requests": {"type": "array", "items": {"type": "object",
                        "required": ["id", "room_id", "kind"],
                        "properties": {"id": {"type": "string"}, "room_id": {"type": "string"},
                            "kind": {"type": "string", "enum": ["toilet", "sink", "shower", "kitchen_sink"]},
                            "width": {"type": "number"}, "length": {"type": "number"}}}},
                    "show_associations": {"type": "boolean"}}}
        }
    }
}
