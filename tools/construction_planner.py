"""Conceptual structural drafting and preliminary takeoff for saved floorplans."""
import json
from pathlib import Path
from uuid import uuid4
from .validation import validate_output_path, validate_dimension
from archai.layout.dxf_export import verify_dxf_geometry
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings, intersection
from archai.layout.structural_pipeline import plan_structure
from archai.layout.structural_export import export_structural_dxf
from archai.layout.quantity_estimation import estimate_quantities
from archai.layout.cost_estimation import estimate_cost

OUTPUT_DIR = Path("output")


def generate_construction_plan(floorplan_folder, structure=None, estimate=None):
    """Use explicit designer geometry and rates; never size structural members."""
    if structure is None and estimate is None:
        raise ValueError("Request structure, estimate, or both")
    if not isinstance(floorplan_folder, str) or not floorplan_folder or Path(floorplan_folder).name != floorplan_folder:
        raise ValueError("Supply a result folder name only")
    folder = OUTPUT_DIR / floorplan_folder
    base = folder / (floorplan_folder + ".dxf")
    source = folder / (floorplan_folder + ".json")
    for path in (folder, base, source):
        validate_output_path(OUTPUT_DIR, path)
    data = json.loads(source.read_text(encoding="utf-8"))
    if data.get("status") != "solved":
        raise ValueError("A solved floorplan is required")
    report = data["drawing"]
    rooms = report["rooms"]
    if not verify_dxf_geometry(base, rooms)["valid"]:
        raise ValueError("Saved room geometry does not match DXF")
    width, length = (validate_dimension(k, data["plot"][k]) for k in ("width", "length"))
    target = folder / ("construction_" + uuid4().hex[:12])
    validate_output_path(OUTPUT_DIR, target)
    target.mkdir(exist_ok=False)
    results = {}
    if structure is not None:
        try:
            opts = dict(structure)
            allowed = {"x_grid","z_grid","allowed_bounds","column_size","beam_size",
                       "slab_bounds","slab_thickness","footing_size","openings","omit_columns","omit_beams"}
            if set(opts)-allowed:
                raise ValueError("Unknown structural options")
            x_grid, z_grid = opts.pop("x_grid"), opts.pop("z_grid")
            x,z,X,Z = opts["allowed_bounds"]
            if not (0 <= x < X <= width and 0 <= z < Z <= length):
                raise ValueError("Structural envelope outside plot")
            model = plan_structure(x_grid, z_grid, rooms=rooms, **opts)
            for column in model["columns"]:
                for obstacle in report["openings"] + report["furniture"]["placed"]:
                    if intersection(column["bounds"], obstacle["bounds"]):
                        model["issues"].append(f"{column['id']}: intersects {obstacle['id']}")
            if not model["columns"]:
                model["issues"].append("No columns in proposed model")
            if not model["issues"]:
                model["dxf_path"] = export_structural_dxf(base, target / "structure.dxf", model)
            results["structure"] = dict(status="conflicts" if model["issues"] else "generated", **model)
        except Exception as exc:
            results["structure"] = dict(status="error", error=str(exc))
    if estimate is not None:
        try:
            opts = dict(estimate)
            allowed = {"wall_height_ft","opening_heights","brick_module_ft","tile_size_ft",
                       "waste_fraction","concrete","rates","currency","contingency_fraction"}
            if set(opts)-allowed:
                raise ValueError("Unknown estimation options")
            rates = opts.pop("rates", None)
            currency = opts.pop("currency", "INR")
            contingency = opts.pop("contingency_fraction", 0)
            # Current architectural reports omit wall cells. Reconstruct with
            # the same generator and saved opening specifications; reject drift.
            walls = generate_walls(rooms, width, length)
            cut = cut_openings(walls, report["openings"])
            expected = {o["id"]:tuple(o["bounds"]) for o in report["openings"]}
            actual = {o["id"]:tuple(o["bounds"]) for o in cut["openings"]}
            if expected != actual:
                raise ValueError("Reconstructed opening geometry differs from saved report")
            model = estimate_quantities(rooms, cut, **opts)
            model["cost"] = None if rates is None else estimate_cost(
                model["quantities"], rates, currency=currency, contingency_fraction=contingency)
            model["limitations"].append("Wall cells reconstructed using current default wall generator; not a measured DXF takeoff")
            model["limitations"].append("Concrete quantities use explicit supplied components only; no automatic structural volume aggregation")
            results["estimate"] = dict(status="generated", **model)
        except Exception as exc:
            results["estimate"] = dict(status="error", error=str(exc))
    result = dict(success=all(r["status"]=="generated" for r in results.values()),
                  conceptual=True, requires_review=True, requires_engineering_review=True,
                  source_dxf=str(base), results=results)
    path = target / "construction_report.json"
    result["report_path"] = str(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    return result


_NUM = {"type":"number"}
_ARRAY = {"type":"array","items":_NUM}
TOOL_SPEC = {
    "name":"generate_construction_plan",
    "description":"Generate conceptual structural overlay and/or preliminary quantities and costs for a saved floorplan. Require designer grid and member sizes, opening heights and supplied unit rates. Never claim engineering approval.",
    "function":generate_construction_plan,
    "parameters":{"type":"object","required":["floorplan_folder"],"properties":{
        "floorplan_folder":{"type":"string"},
        "structure":{"type":"object","required":["x_grid","z_grid","allowed_bounds","column_size","beam_size","slab_bounds","slab_thickness"],"properties":{
            **{k:_ARRAY for k in ("x_grid","z_grid","allowed_bounds","column_size","beam_size","slab_bounds","footing_size")},
            "slab_thickness":_NUM,
            "openings":{"type":"array","items":_ARRAY},
            "omit_columns":{"type":"array","items":{"type":"string"}},
            "omit_beams":{"type":"array","items":{"type":"array","items":{"type":"string"}}}}},
        "estimate":{"type":"object","required":["wall_height_ft","opening_heights"],"properties":{
            "wall_height_ft":_NUM,"opening_heights":{"type":"object","additionalProperties":_NUM},
            "brick_module_ft":_ARRAY,"tile_size_ft":_ARRAY,"waste_fraction":_NUM,
            "concrete":{"type":"array","items":{"type":"object","required":["width","length","height"],"properties":{k:_NUM for k in ("width","length","height","count")}}},
            "rates":{"type":"object","additionalProperties":{"type":"object","properties":{"material":_NUM,"labour":_NUM}}},
            "currency":{"type":"string"},"contingency_fraction":_NUM}}
    }}
}
