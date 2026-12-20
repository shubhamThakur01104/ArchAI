"""Coordinate saved architectural floors and export conceptual stair overlays."""
import json
from pathlib import Path
from uuid import uuid4
from math import isfinite
from .validation import validate_output_path, validate_dimension
from archai.layout.multistorey import plan_building
from archai.layout.staircase_export import export_floor_stairs
from archai.layout.dxf_export import verify_dxf_geometry
from archai.layout.opening_geometry import intersection

OUTPUT_DIR = Path("output")


def generate_multistorey_plan(floors, connections):
    """Coordinate independently solved floors in a common plot coordinate system."""
    if not isinstance(floors, list) or not 2 <= len(floors) <= 10:
        raise ValueError("Provide two to ten saved floors")
    models, sources, reports = [], {}, {}
    plot = None
    for floor in floors:
        fid, name = floor["id"], floor["floorplan_folder"]
        if not isinstance(fid, str) or not fid.strip() or fid in sources:
            raise ValueError("Floor IDs must be unique nonempty strings")
        if not isinstance(name, str) or not name or Path(name).name != name:
            raise ValueError("Supply a result folder name only")
        folder = OUTPUT_DIR / name
        base, data_path = folder / (name + ".dxf"), folder / (name + ".json")
        for path in (folder, base, data_path):
            validate_output_path(OUTPUT_DIR, path)
        data = json.loads(data_path.read_text(encoding="utf-8"))
        if data.get("status") != "solved":
            raise ValueError("Every floor must be solved")
        report = data["drawing"]
        if not verify_dxf_geometry(base, report["rooms"])["valid"]:
            raise ValueError(f"Room geometry mismatch on {fid}")
        dims = tuple(validate_dimension(k, data["plot"][k]) for k in ("width", "length"))
        if plot is not None and dims != plot:
            raise ValueError("Floors must share plot dimensions and coordinate origin")
        plot = dims
        elevation = floor["elevation_ft"]
        if isinstance(elevation, bool) or not isinstance(elevation, (int, float)) or not isfinite(elevation):
            raise ValueError("Invalid floor elevation")
        bounds = tuple(float(v) for v in floor["bounds"])
        if len(bounds) != 4 or not all(map(isfinite, bounds)):
            raise ValueError("Invalid floor bounds")
        x,z,X,Z = bounds
        if not (0 <= x < X <= plot[0] and 0 <= z < Z <= plot[1]):
            raise ValueError("Floor bounds must lie inside plot")
        models.append(dict(id=fid, elevation_ft=elevation, bounds=bounds, rooms=report["rooms"]))
        sources[fid], reports[fid] = base, report
    if not isinstance(connections, list):
        raise ValueError("Connections must be a list")
    building = plan_building(models, connections)
    # The core planner checks room overlap; additionally reject physical walls,
    # openings and furniture from the saved drawing wherever bounds are available.
    for fid, reservations in building["reservations"].items():
        report = reports[fid]
        walls = report.get("walls", [])
        if isinstance(walls, dict):
            walls = walls.get("walls", [])
        obstacles = list(walls) + list(report["openings"]) + list(report["furniture"]["placed"])
        for reservation in reservations:
            for obstacle in obstacles:
                if "bounds" in obstacle and intersection(reservation, obstacle["bounds"]):
                    raise ValueError(f"Stair reservation intersects drawing obstacle on {fid}: {obstacle.get('id')}")
    target = OUTPUT_DIR / ("multistorey_" + uuid4().hex[:12])
    validate_output_path(OUTPUT_DIR, target)
    target.mkdir(exist_ok=False)
    outputs = []
    for index, floor in enumerate(building["floors"]):
        fid = floor["id"]
        try:
            path = export_floor_stairs(sources[fid], target / f"floor_{index:02d}_stairs.dxf", building, fid)
            outputs.append(dict(floor_id=fid, status="generated", path=path))
        except Exception as exc:
            outputs.append(dict(floor_id=fid, status="error", error=str(exc)))
    result = dict(success=all(o["status"]=="generated" for o in outputs),
                  conceptual=True, requires_review=True, requires_engineering_review=True,
                  building=building, outputs=outputs,
                  source_drawings={fid:str(path) for fid,path in sources.items()},
                  limitations=["Common coordinate alignment is designer-confirmed",
                               "No automatic room rearrangement or slab cutting",
                               "Headroom, access, egress and structural safety require review"])
    path = target / "building_report.json"
    result["report_path"] = str(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    return result


TOOL_SPEC = {
    "name": "generate_multistorey_plan",
    "description": "Coordinate saved floors with explicit aligned stair reservations; export separate conceptual stair DXFs. Ask for floor elevations, footprint bounds and stair origins; no automatic room rearrangement.",
    "function": generate_multistorey_plan,
    "parameters": {"type": "object", "required": ["floors", "connections"], "properties": {
        "floors": {"type": "array", "items": {"type": "object",
            "required": ["id", "floorplan_folder", "elevation_ft", "bounds"],
            "properties": {"id": {"type": "string"}, "floorplan_folder": {"type": "string"},
                "elevation_ft": {"type": "number"},
                "bounds": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}}}},
        "connections": {"type": "array", "items": {"type": "object",
            "required": ["lower", "upper", "options"],
            "properties": {"lower": {"type": "string"}, "upper": {"type": "string"},
                "options": {"type": "object", "required": ["origin"], "properties": {
                    "origin": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
                    "kind": {"type": "string", "enum": ["straight", "L", "U"]},
                    "width_ft": {"type": "number"}, "max_riser_ft": {"type": "number"},
                    "tread_ft": {"type": "number"}, "landing_ft": {"type": "number"}}}}}}
    }}
}
