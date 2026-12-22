"""Opt-in 2D elevation package; does not rerun the architectural solver."""
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
from .validation import validate_output_path
from archai.layout.dxf_export import verify_dxf_geometry
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.elevation_multistorey import plan_all_elevations
from archai.layout.elevation_export import export_elevation_set
from archai.layout.elevation_climate import review_elevation_climate
from archai.layout.facade_styles import propose_style_options
from archai.layout.facade_targets import derive_facade_inputs

OUTPUT_DIR=Path("output")


def generate_elevation_package(storeys, *, plinth_ft, location,
                               parapet_ft=0, roof_options=None,
                               climate_evidence=None, facade_options=None,
                               alignment_confirmed=False, automatic_facade=None):
    """Ordered saved floorplans with explicit vertical dimensions and opening levels.

    All storeys must already share a common plan coordinate system.
    Optional facade_options supplies explicit spans, keepouts, bounds,
    component specifications and anchors for one selected style.
    """
    if not 1<=len(storeys)<=10:
        raise ValueError("Expected 1–10 storeys")
    if len(storeys)>1 and alignment_confirmed is not True:
        raise ValueError('Confirm common storey coordinate alignment before export')
    prepared=[]; sources=[]
    for spec in storeys:
        name=spec["floorplan_folder"]
        if not isinstance(name,str) or not name or name in (".","..") or Path(name).name!=name or "/" in name or "\\" in name:
            raise ValueError("Supply a result folder name only")
        folder=OUTPUT_DIR/name
        base=folder/(name+".dxf"); source=folder/(name+".json")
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
        expected={o["id"]:tuple(o["bounds"]) for o in report["openings"]}
        actual={o["id"]:tuple(o["bounds"]) for o in cut["openings"]}
        if len(expected)!=len(report["openings"]) or actual!=expected:
            raise ValueError("Reconstructed openings differ from saved geometry")
        prepared.append(dict(id=spec["id"],wall_height_ft=spec["wall_height_ft"],
            slab_thickness_ft=spec["slab_thickness_ft"],walls=walls["walls"],
            openings=cut["openings"],opening_levels=spec["opening_levels"]))
        sources.append(dict(storey_id=spec["id"],dxf=str(base),json=str(source),
                            entrance_side=report["entrance_side"]))
    models=plan_all_elevations(prepared,plinth_ft=plinth_ft,
                              parapet_ft=parapet_ft,roof_options=roof_options)
    if automatic_facade is not None:
        if facade_options is not None:
            raise ValueError('Choose explicit or automatic facade inputs, not both')
        options=dict(automatic_facade)
        style=options.pop('style')
        derived=derive_facade_inputs(prepared,models,side=options.pop('side'),
            storey_id=options.pop('storey_id'),
            opening_clearance_ft=options.pop('opening_clearance_ft'),
            component_specs=options['component_specs'],style=style)
        facade_options=dict(options,styles=[style],**derived)
    facade=None; components=[]
    if facade_options is not None:
        if len(facade_options.get("styles",()))!=1:
            raise ValueError("Select exactly one facade style for export")
        facade=propose_style_options(**facade_options)["options"][0]
        if facade["status"]!="proposed":
            raise ValueError("Facade inputs or placements unresolved: "+json.dumps({"missing":facade["missing_component_inputs"],"unresolved":facade["placement"]["unresolved"]}))
        components=facade["placement"]["placed"]
        # Check proposed protrusions against every reconstructed wall, not
        # only against opening reservations and other facade components.
        levels={level["id"]:level for level in models["south"]["schedule"]["storeys"]}
        for component in components:
            for b in component["solids"]:
                for s in prepared:
                    level=levels[s["id"]]
                    if min(b[4],level["ceiling_ft"])-max(b[1],level["floor_ft"])<=1e-7:
                        continue
                    for wall in s["walls"]:
                        x,z,X,Z=wall["bounds"]
                        if min(b[3],X)-max(b[0],x)>1e-7 and min(b[5],Z)-max(b[2],z)>1e-7:
                            raise ValueError("Facade component overlaps reconstructed wall: "+component["id"])
    climate=review_elevation_climate(location,evidence=climate_evidence,
                                     roof=models["south"]["roof"],components=components)
    target=OUTPUT_DIR/("elevation_"+uuid4().hex[:12])
    validate_output_path(OUTPUT_DIR,target)
    # Validate serializability before creating any files.
    report=dict(sources=sources,models=models,facade=facade,climate=climate,
                front_side=sources[0]["entrance_side"],conceptual=True,
                requires_review=True,limitations=[
                    "Walls reconstructed with current default generator, not measured from DXF",
                    "Storey registration and facade spans/keepouts require caller verification",
                    "Roof and slab projections are conceptual proxies",
                    "No 3D model or rendering generated"])
    json.dumps(report,allow_nan=False)
    OUTPUT_DIR.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix=".elevation_stage_",dir=OUTPUT_DIR) as staging:
        staged=Path(staging)/"package"
        paths=export_elevation_set(models,staged,components=components)
        report.update(dxf_paths={side:str(target/Path(path).name) for side,path in paths.items()},
                      success=True,report_path=str(target/"elevation_report.json"))
        with (staged/"elevation_report.json").open("x",encoding="utf-8") as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
        if target.exists():
            raise FileExistsError(target)
        staged.rename(target)
    return report

TOOL_SPEC={
    "name":"generate_elevation_package",
    "description":"Generate four editable conceptual 2D elevations from saved solved floorplans. Obtain explicit vertical dimensions and opening levels; confirm common alignment for multiple floors. No 3D or construction approval.",
    "function":generate_elevation_package,
    "parameters":{"type":"object","required":["storeys","plinth_ft","location"],
        "properties":{
            "storeys":{"type":"array","minItems":1,"maxItems":10,"items":{
                "type":"object","required":["id","floorplan_folder","wall_height_ft","slab_thickness_ft","opening_levels"],
                "properties":{"id":{"type":"string"},"floorplan_folder":{"type":"string"},
                    "wall_height_ft":{"type":"number","exclusiveMinimum":0},
                    "slab_thickness_ft":{"type":"number","exclusiveMinimum":0},
                    "opening_levels":{"type":"object","additionalProperties":{
                        "type":"object","required":["sill_ft","head_ft"],
                        "properties":{"sill_ft":{"type":"number"},"head_ft":{"type":"number"}}}}}}},
            "plinth_ft":{"type":"number","minimum":0},"location":{"type":"string"},
            "alignment_confirmed":{"type":"boolean"},
            "parapet_ft":{"type":"number","minimum":0},
            "roof_options":{"type":"object","required":["kind"],"properties":{
                "kind":{"type":"string","enum":["flat","shed","gable","hip"]},
                "pitch_deg":{"type":"number"},"overhang_ft":{"type":"number"},
                "ridge_axis":{"type":"string","enum":["x","z"]}}},
            "climate_evidence":{"type":"object"},
            "automatic_facade":{"type":"object","additionalProperties":False,"required":["style","side","storey_id","opening_clearance_ft","allowed_bounds","component_specs"],"properties":{"style":{"type":"string","enum":["modern","minimalist","traditional","luxury","economical"]},"side":{"type":"string","enum":["south","north","east","west"]},"storey_id":{"type":"string"},"opening_clearance_ft":{"type":"number","exclusiveMinimum":0},"allowed_bounds":{"type":"array","minItems":4,"maxItems":4,"items":{"type":"number"}},"component_specs":{"type":"object","additionalProperties":{"type":"object","additionalProperties":False,"required":["width_ft","height_ft","depth_ft"],"properties":{"width_ft":{"type":"number","exclusiveMinimum":0},"height_ft":{"type":"number","exclusiveMinimum":0},"depth_ft":{"type":"number","exclusiveMinimum":0},"member_ft":{"type":"number","exclusiveMinimum":0},"count":{"type":"integer","minimum":2,"maximum":100}}}}}}
        }}
}
