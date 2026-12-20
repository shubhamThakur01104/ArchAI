"""Expose conceptual exterior elevations for saved architectural floorplans."""
import json
from pathlib import Path
from uuid import uuid4
from .validation import validate_output_path
from archai.layout.dxf_export import verify_dxf_geometry
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.elevation import plan_elevation, export_elevation

OUTPUT_DIR=Path("output")


def generate_elevation(floorplan_folder, wall_height_ft, opening_levels, side=None, parapet_ft=0, features=()):
    if not isinstance(floorplan_folder,str) or not floorplan_folder or Path(floorplan_folder).name!=floorplan_folder:
        raise ValueError("Supply a result folder name only")
    folder=OUTPUT_DIR/floorplan_folder
    base=folder/(floorplan_folder+".dxf")
    source=folder/(floorplan_folder+".json")
    for path in (folder,base,source):
        validate_output_path(OUTPUT_DIR,path)
    data=json.loads(source.read_text(encoding="utf-8"))
    if data.get("status")!="solved":
        raise ValueError("A solved floorplan is required")
    report=data["drawing"]; rooms=report["rooms"]
    if not verify_dxf_geometry(base,rooms)["valid"]:
        raise ValueError("Saved room geometry does not match DXF")
    walls=generate_walls(rooms,data["plot"]["width"],data["plot"]["length"])
    cut=cut_openings(walls,report["openings"])
    if {o["id"]:tuple(o["bounds"]) for o in cut["openings"]}!={o["id"]:tuple(o["bounds"]) for o in report["openings"]}:
        raise ValueError("Reconstructed openings differ from saved geometry")
    model=plan_elevation(walls["walls"],cut["openings"],side or report["entrance_side"],
                         wall_height_ft,opening_levels,parapet_ft=parapet_ft,features=features)
    target=folder/("elevation_"+uuid4().hex[:12])
    validate_output_path(OUTPUT_DIR,target)
    target.mkdir(exist_ok=False)
    model["dxf_path"]=export_elevation(model,target/(model["side"]+"_elevation.dxf"))
    model["source_dxf"]=str(base)
    model["requires_review"]=True
    model["success"]=True
    model["limitations"].append("Wall geometry reconstructed with current default generator; not measured from DXF")
    path=target/"elevation_report.json"
    model["report_path"]=str(path)
    with path.open("x",encoding="utf-8") as stream:
        json.dump(model,stream,indent=2)
    return model


TOOL_SPEC={
    "name":"generate_elevation",
    "description":"Create a separate editable conceptual single-storey elevation from a saved floorplan. Ask for wall height and opening sill/head heights; front defaults to entrance side. Decorative features are explicit 2D outlines.",
    "function":generate_elevation,
    "parameters":{"type":"object","required":["floorplan_folder","wall_height_ft","opening_levels"],"properties":{
        "floorplan_folder":{"type":"string"},
        "wall_height_ft":{"type":"number"},
        "opening_levels":{"type":"object","additionalProperties":{"type":"object","required":["sill_ft","head_ft"],"properties":{"sill_ft":{"type":"number"},"head_ft":{"type":"number"}}}},
        "side":{"type":"string","enum":["south","north","east","west"]},
        "parapet_ft":{"type":"number"},
        "features":{"type":"array","items":{"type":"object","required":["kind","bounds"],"properties":{
            "kind":{"type":"string","enum":["balcony","pillar","grill","band"]},
            "bounds":{"type":"array","items":{"type":"number"},"minItems":4,"maxItems":4}}}}
    }}
}
