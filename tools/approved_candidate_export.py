"""Session-approved architectural DXF export; no solver or opening relocation."""
from copy import deepcopy
from pathlib import Path
from tempfile import mkdtemp
import json
import shutil

def export_selected_candidate(selection, request, *, conceptual_geometry_only=False):
    """Internal session API, not a model-callable approval endpoint."""
    if selection.get("client_approved") is not True:
        raise ValueError("Explicit selection required")
    candidate=deepcopy(selection["selected"])
    rooms=candidate["rooms"]; specs=candidate["openings"]
    opts=request["solver_options"]
    pw,pl=opts["plot_width"],opts["plot_length"]
    bounds=opts["allowed_bounds"]
    from archai.homeai.trusted_candidate_validation import validate_candidate
    from archai.layout.wall_generator import generate_walls
    from archai.layout.drawing_intent import plan_drawing_inputs
    from archai.layout.opening_geometry import cut_openings
    from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry
    from archai.layout.architectural_symbols import draw_door, draw_window
    import ezdxf
    walls=generate_walls(rooms,pw,pl,allowed_bounds=bounds)
    intent=plan_drawing_inputs(rooms,pw,pl,entrance_room=opts["entry_room_id"],
        road_side=opts["entrance_boundary"],allowed_bounds=bounds)
    doors=[dict(d,partition_id=d["wall_id"]) for d in specs
           if d["kind"]=="door" and d["id"]!="main_entrance"]
    audit=validate_candidate(rooms,request["rooms"],plot_width=pw,plot_length=pl,
        allowed_bounds=bounds,entry_room_id=opts["entry_room_id"],doors=doors,
        owners=intent["ensuite_owners"],rules=request["rules"],jurisdiction=request.get("jurisdiction"))
    required=("requirements","dimensions","overlap","physical_geometry","internal_openings","circulation","configured_rules")
    if conceptual_geometry_only:
        required=tuple(k for k in required if k!="configured_rules")
        if audit["checks"].get("configured_rules")=="fail":
            raise ValueError("Configured rules failed")
    if any(audit["checks"].get(k)!="pass" for k in required):
        raise ValueError("Selected geometry failed revalidation")
    if any(candidate["checks"].get(k)!="pass" for k in ("entrance_realization","window_realization")):
        raise ValueError("Missing approved opening checks")
    if len([s for s in specs if s["id"]=="main_entrance" and s["kind"]=="door"])!=1:
        raise ValueError("Missing unique entrance")
    # Reproduce the deterministic opening policy for verification only.
    # Never substitute regenerated openings for the approved snapshot.
    from archai.layout.door_placement import place_doors
    from archai.layout.entrance_placement import place_entrance
    from archai.layout.window_placement import place_windows
    expected_doors=place_doors(walls,intent["connections"],entrance_room=opts["entry_room_id"],
        room_ids=[r["id"] for r in rooms],private_rooms=intent["private_rooms"],ensuite_owners=intent["ensuite_owners"])
    expected_entry=place_entrance(rooms,walls,opts["entry_room_id"],opts["entrance_boundary"],pw,pl,existing_openings=expected_doors)
    expected_windows=place_windows(rooms,walls,intent["window_requests"],
        existing_openings=expected_doors+[expected_entry],blocked_sides=request.get("blocked_sides",()))
    refined=bool((candidate.get("quality") or {}).get("refinement",{}).get("accepted"))
    if refined:
        original={d["id"]:d for d in expected_doors}
        actual={d["id"]:d for d in specs if d["kind"]=="door" and d["id"]!="main_entrance"}
        if set(original)!=set(actual):
            raise ValueError("Refinement changed door identities")
        for rid,d in actual.items():
            if any(d.get(k)!=original[rid].get(k) for k in ("wall_id","width_ft","kind","style")):
                raise ValueError("Refinement changed door host or width")
        if next(d for d in specs if d["id"]=="main_entrance")!=expected_entry:
            raise ValueError("Refinement changed entrance")
        expected_windows=place_windows(rooms,walls,intent["window_requests"],
            existing_openings=[d for d in specs if d["kind"]=="door"],blocked_sides=request.get("blocked_sides",()))
        if [d for d in specs if d["kind"]=="window"]!=expected_windows:
            raise ValueError("Refined windows failed placement verification")
    elif specs!=expected_doors+[expected_entry]+expected_windows:
        raise ValueError("Approved opening snapshot differs from current placement policy; fresh review required")
    cut=cut_openings(walls,specs)
    quality=candidate.get("quality")
    furniture={"placed":[],"unplaced":[]}
    if quality is not None:
        from archai.layout.furniture_geometry import audit_furniture
        from archai.layout.circulation_analysis import analyze_circulation
        from archai.layout.door_collision import detect_collisions
        furniture=quality["furniture"]
        if furniture["unplaced"] or {f["id"] for f in furniture["placed"]}!={f["id"] for f in intent["furniture_requests"]}:
            raise ValueError("Approved furniture schedule incomplete")
        if audit_furniture(rooms,cut,furniture["placed"])["issues"] or detect_collisions(cut,furniture["placed"]):
            raise ValueError("Approved furniture failed geometry checks")
        circulation=analyze_circulation(dict(rooms=rooms,openings=cut["openings"],furniture=furniture))
        if circulation["requires_review"] or any(not d["all_doorways_connected"] for d in circulation["rooms"].values()):
            raise ValueError("Approved furniture failed circulation checks")
    root=Path(__file__).resolve().parents[1]/"output"/"approved_candidates"
    root.mkdir(parents=True,exist_ok=True)
    out=Path(mkdtemp(prefix="layout_",dir=root))
    try:
        path=out/"floorplan.dxf"
        export_layout_dxf(pw,pl,rooms,path,walls_data=cut,
                          annotation_obstacles=[o["bounds"] for o in cut["openings"]]+[f["bounds"] for f in furniture["placed"]])
        doc=ezdxf.readfile(path); m=doc.modelspace()
        for o in cut["openings"]:
            args=dict(origin=o["origin"],width=o["width_ft"],wall_thickness=o["wall_thickness"],rotation=o["rotation"])
            if o["kind"]=="door":
                draw_door(m,**args,kind=o.get("style","single"),swing=o.get("swing",1),hinge=o.get("hinge","left"))
            elif o["kind"]=="window":
                draw_window(m,**args,kind=o.get("style","fixed"))
            else: raise ValueError("Unsupported opening")
        if quality is not None:
            from archai.layout.furniture_assets import render_furniture
            render_furniture(doc,furniture["placed"])
        doc.saveas(path)
        check=verify_dxf_geometry(path,rooms)
        if not check["valid"]: raise ValueError("DXF geometry audit failed")
        report=dict(candidate_id=candidate["id"],rooms=rooms,openings=cut["openings"],
            opening_specs=specs,plot_width=pw,plot_length=pl,entrance_side=opts["entrance_boundary"],
            dxf_check=check,conceptual=True,requires_review=True,construction_approval=False,
            furniture=furniture,furniture_evaluated=quality is not None,quality=quality,
            visual_verified=False,solver_rerun=False,
            configured_rules_verified=audit['checks'].get('configured_rules')=='pass')
        (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    except Exception:
        # Only remove the newly allocated, unpublished export directory.
        shutil.rmtree(out)
        raise
    return dict(status="conceptual_dxf_exported",dxf_path=str(path),report_path=str(out/"report.json"),
                candidate_id=candidate["id"],visual_verified=False,construction_approval=False,
                solver_rerun=False,configured_rules_verified=audit['checks'].get('configured_rules')=='pass')
