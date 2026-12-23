"""Floorplan generation tool for ArchAI agent.

Integrates the multi-room layout solver, validator, and DXF exporter
into a single tool for natural language floorplan generation.
"""

import json
import time
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Dict, Any, List

from archai.layout.solver import solve_layout, LayoutSolver
from archai.layout.validator import (
    validate_layout,
    validate_room_dimensions,
    validate_bounds,
    validate_physical_geometry,
    validate_no_overlaps,
)
from archai.layout.dxf_export import export_layout_dxf
from .validation import (
    ValidationError,
    validate_dimension,
    validate_room_name,
    sanitize_filename,
    validate_output_path,
    MAX_DIMENSION,
)

OUTPUT_DIR = Path("output")
MAX_ROOMS = 20
MAX_PLOT_DIMENSION = 5000  # feet


def _next_sequence(output_dir: Path) -> int:
    """Next sequential result number, taken from the highest existing result folder."""
    highest = 0
    if output_dir.is_dir():
        for child in output_dir.iterdir():
            if child.is_dir():
                prefix = child.name.split("_", 1)[0]
                if prefix.isdigit():
                    highest = max(highest, int(prefix))
    return highest + 1


def _build_result_folder(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]],
                         entrance_boundary: str, sequence: int) -> str:
    """Name a result using room types and the actual entrance direction."""
    types = [r["type"].strip().lower() for r in rooms]
    bedrooms = sum("bed" in t for t in types)
    complete_home = (bedrooms and any("living" in t for t in types)
                     and any("kitchen" in t for t in types)
                     and any("bath" in t or "toilet" in t for t in types))
    layout = f"{bedrooms}BHK" if complete_home else f"{len(rooms)}Room"
    facing = entrance_boundary.title()
    plot_size = f"{plot_width:g}x{plot_length:g}"
    return f"{sequence:02d}_{layout}_{plot_size}_{facing}"


def generate_floorplan(
    plot_width: float,
    plot_length: float,
    rooms: List[Dict[str, Any]],
    required_adjacencies: List[Dict[str, str]] = None,
    forbidden_adjacencies: List[Dict[str, str]] = None,
    entrance_room_id: str = None,
    entrance_boundary: str = None,
    opening_width_ft: float = 3.0,
    conceptual_design_mode: bool = False,
    setbacks: Dict[str, float] = None,
    *, site_polygon=None, site_grid_ft=0.5, blocked_window_sides=(), opening_details=None, vastu_mode='off', north_angle_deg=90,
) -> Dict[str, Any]:
    """Generate a multi-room floorplan layout on a rectangular plot.

    Args:
        plot_width: Plot width in feet (positive, finite, <= 5000)
        plot_length: Plot length in feet (positive, finite, <= 5000)
        rooms: List of rooms to place, each with:
            - id: Unique room identifier (string, required)
            - type: Room type (string, required, e.g., "bedroom", "living_room", "kitchen", "bathroom")
            - width: Room width in feet (positive, finite)
            - length: Room length in feet (positive, finite)
        required_adjacencies: Optional list of adjacency dicts with 'source' and 'target' room IDs
            that MUST be adjacent (share >= 1ft wall). Corner contact does not qualify.
        forbidden_adjacencies: Optional list of adjacency dicts with 'source' and 'target' room IDs
            that must NOT be adjacent.
        entrance_room_id: Optional room ID where the main entrance should be placed.
        entrance_boundary: Optional plot boundary for the entrance ("north", "south", "east", "west").
        opening_width_ft: Width of the entrance opening in feet (default 3.0).
        conceptual_design_mode: If True, treat architectural defaults as recommendations only;
            not verified for building-code compliance.
        setbacks: Optional dict with 'south', 'north', 'west', 'east' keys in feet.

    Returns:
        Dict with floorplan results including room coordinates, validation results, and
        output file paths (report_path, svg_path, html_path, json_path, dxf_path).
    """
    start_time = time.time()

    # ---- Input validation ----
    try:
        validated_plot_width = validate_dimension("plot_width", plot_width)
        validated_plot_length = validate_dimension("plot_length", plot_length)
    except ValidationError as e:
        return _error_result("error", str(e), start_time)

    site_grid = None
    if site_polygon is not None:
        from archai.homeai.plot_geometry import PlotGeometry
        try:
            if not isinstance(site_polygon, PlotGeometry) or setbacks is not None:
                raise ValueError('Use PlotGeometry with its own setbacks, not cardinal setbacks')
            x,z,X,Z=site_polygon.bounds
            if abs(x)>1e-8 or abs(z)>1e-8 or abs(X-validated_plot_width)>1e-8 or abs(Z-validated_plot_length)>1e-8:
                raise ValueError('Normalize survey vertices to origin and supply matching bounding dimensions')
            if not entrance_boundary or entrance_boundary not in ('south','north','east','west'):
                raise ValueError('Explicit cardinal entrance direction required; verify road access manually')
            site_grid=site_polygon.buildable_grid(site_grid_ft)
            if site_grid['rectangle_bounds_ft'] is None:
                raise ValueError('No conservative buildable rectangle found at selected resolution')
            a,c,A,C=site_grid['rectangle_bounds_ft']
            setbacks={'west':a,'south':c,'east':X-A,'north':Z-C}
        except (ValueError,TypeError,OverflowError) as exc:
            return _error_result('error',str(exc),start_time)

    # Validate plot dimensions are within reasonable limits
    if validated_plot_width > MAX_PLOT_DIMENSION or validated_plot_length > MAX_PLOT_DIMENSION:
        return _error_result(
            "error",
            f"Plot dimensions exceed maximum ({MAX_PLOT_DIMENSION} feet)",
            start_time,
        )

    if not isinstance(rooms, list):
        return _error_result("error", "rooms must be a list", start_time)

    if len(rooms) == 0:
        return _error_result("error", "At least one room is required", start_time)

    if len(rooms) > MAX_ROOMS:
        return _error_result("error", f"Too many rooms (max {MAX_ROOMS})", start_time)

    # Validate adjacency lists if provided
    if required_adjacencies is not None:
        if not isinstance(required_adjacencies, list):
            return _error_result("error", "required_adjacencies must be a list", start_time)
        for i, adj in enumerate(required_adjacencies):
            if not isinstance(adj, dict):
                return _error_result("error", f"required_adjacencies[{i}]: must be an object", start_time)
            if "source" not in adj or "target" not in adj:
                return _error_result("error", f"required_adjacencies[{i}]: missing 'source' or 'target'", start_time)
            if not isinstance(adj["source"], str) or not isinstance(adj["target"], str):
                return _error_result("error", f"required_adjacencies[{i}]: source and target must be strings", start_time)

    if forbidden_adjacencies is not None:
        if not isinstance(forbidden_adjacencies, list):
            return _error_result("error", "forbidden_adjacencies must be a list", start_time)
        for i, adj in enumerate(forbidden_adjacencies):
            if not isinstance(adj, dict):
                return _error_result("error", f"forbidden_adjacencies[{i}]: must be an object", start_time)
            if "source" not in adj or "target" not in adj:
                return _error_result("error", f"forbidden_adjacencies[{i}]: missing 'source' or 'target'", start_time)
            if not isinstance(adj["source"], str) or not isinstance(adj["target"], str):
                return _error_result("error", f"forbidden_adjacencies[{i}]: source and target must be strings", start_time)

    # Validate each room
    validated_rooms = []
    seen_ids = set()
    for i, room in enumerate(rooms):
        if not isinstance(room, dict):
            return _error_result("error", f"Room {i}: must be an object", start_time)

        # Required fields
        for field in ["id", "type", "width", "length"]:
            if field not in room:
                return _error_result("error", f"Room {i}: missing required field '{field}'", start_time)

        # Validate and sanitize id
        room_id = room["id"]
        if not isinstance(room_id, str) or not room_id.strip():
            return _error_result("error", f"Room {i}: id must be a non-empty string", start_time)
        room_id = room_id.strip()
        if room_id in seen_ids:
            return _error_result("error", f"Duplicate room id: '{room_id}'", start_time)
        seen_ids.add(room_id)

        # Validate type
        room_type = room["type"]
        if not isinstance(room_type, str) or not room_type.strip():
            return _error_result("error", f"Room {room_id}: type must be a non-empty string", start_time)
        room_type = room_type.strip()

        # Validate dimensions
        try:
            width = validate_dimension(f"rooms[{i}].width", room["width"])
            length = validate_dimension(f"rooms[{i}].length", room["length"])
        except ValidationError as e:
            return _error_result("error", str(e), start_time)

        # Check room fits in plot
        if width > validated_plot_width or length > validated_plot_length:
            return _error_result(
                "error",
                f"Room '{room_id}' dimensions ({width}x{length}) exceed plot ({validated_plot_width}x{validated_plot_length})",
                start_time,
            )

        # Validate and preserve ensuite ownership metadata
        bathroom_role = room.get("bathroom_role")
        if bathroom_role is not None:
            if not isinstance(bathroom_role, str):
                return _error_result("error", f"Room '{room_id}': bathroom_role must be a string", start_time)
            bathroom_role = bathroom_role.strip()
            if bathroom_role not in ("attached", "common", ""):
                return _error_result("error", f"Room '{room_id}': bathroom_role must be 'attached' or 'common'", start_time)
            if bathroom_role == "":
                bathroom_role = None

        assigned_to = room.get("assigned_to")
        if assigned_to is not None:
            if not isinstance(assigned_to, str):
                return _error_result("error", f"Room '{room_id}': assigned_to must be a string", start_time)
            assigned_to = assigned_to.strip()
            if assigned_to == "":
                assigned_to = None

        attached_to_id = room.get("attached_to_id")
        if attached_to_id is not None:
            if not isinstance(attached_to_id, str):
                return _error_result("error", f"Room '{room_id}': attached_to_id must be a string", start_time)
            attached_to_id = attached_to_id.strip()
            if attached_to_id == "":
                attached_to_id = None

        # Cross-validate ownership fields: if bathroom_role="attached", require explicit owner
        if bathroom_role == "attached":
            if not assigned_to and not attached_to_id:
                return _error_result("error", f"Room '{room_id}': bathroom_role='attached' requires 'assigned_to' or 'attached_to_id' specifying the owner bedroom", start_time)

        validated_room = {
            "id": room_id,
            "type": room_type,
            "width": width,
            "length": length,
        }
        # Preserve validated ownership metadata
        if bathroom_role:
            validated_room["bathroom_role"] = bathroom_role
        if assigned_to:
            validated_room["assigned_to"] = assigned_to
        if attached_to_id:
            validated_room["attached_to_id"] = attached_to_id

        validated_rooms.append(validated_room)

    # Cross-validate ownership across all rooms: invalid owners and conflicting ownership
    validated_rooms_by_id = {r['id']: r for r in validated_rooms}
    for room in validated_rooms:
        room_type = room.get('type', '').lower()
        if 'bath' in room_type or 'toilet' in room_type:
            bathroom_role = room.get('bathroom_role')
            assigned_to = room.get('assigned_to')
            attached_to_id = room.get('attached_to_id')

            if bathroom_role == "attached":
                owner_id = assigned_to or attached_to_id
                if owner_id:
                    # Check owner exists
                    if owner_id not in validated_rooms_by_id:
                        return _error_result("error", f"Room '{room['id']}': assigned owner '{owner_id}' does not exist", start_time)
                    # Check owner is a bedroom
                    owner_room = validated_rooms_by_id[owner_id]
                    owner_type = owner_room.get('type', '').lower()
                    if 'bed' not in owner_type:
                        return _error_result("error", f"Room '{room['id']}': assigned owner '{owner_id}' is not a bedroom (type: {owner_room['type']})", start_time)

    # Check for conflicting ownership: multiple bathrooms assigned to same bedroom is OK,
    # but a single bathroom assigned to multiple bedrooms should be rejected
    # First, build explicit ownership map from metadata
    explicit_ownership = {}
    for room in validated_rooms:
        room_type = room.get('type', '').lower()
        if ('bath' in room_type or 'toilet' in room_type) and room.get('bathroom_role') == 'attached':
            owner_id = room.get('assigned_to') or room.get('attached_to_id')
            if owner_id:
                explicit_ownership[room['id']] = owner_id

    # Check required_adjacencies for conflicting ownership
    if required_adjacencies:
        for adj in required_adjacencies:
            source = adj['source']
            target = adj['target']
            # Check if this adjacency involves an explicitly assigned ensuite
            if source in explicit_ownership and explicit_ownership[source] != target:
                return _error_result("error", f"Room '{source}': bathroom explicitly assigned to '{explicit_ownership[source]}' but required adjacency demands '{target}'", start_time)
            if target in explicit_ownership and explicit_ownership[target] != source:
                return _error_result("error", f"Room '{target}': bathroom explicitly assigned to '{explicit_ownership[target]}' but required adjacency demands '{source}'", start_time)

    # Setbacks are distances from the four plot edges, in feet.
    allowed_bounds = None
    if setbacks is not None:
        from math import isfinite
        try:
            if not isinstance(setbacks, dict) or set(setbacks) - {'south', 'north', 'west', 'east'}:
                raise ValueError("Setbacks must use south, north, west, east")
            values = {side: float(setbacks.get(side, 0)) for side in ('south', 'north', 'west', 'east')}
            if any(not isfinite(v) or v < 0 for v in values.values()):
                raise ValueError("Setbacks must be finite and nonnegative")
            allowed_bounds = (values['west'], values['south'],
                              validated_plot_width-values['east'], validated_plot_length-values['north'])
            if allowed_bounds[2]-allowed_bounds[0] <= 1.5 or allowed_bounds[3]-allowed_bounds[1] <= 1.5:
                raise ValueError("Setbacks leave no clear interior after exterior walls")
        except (ValueError, TypeError, OverflowError) as exc:
            return _error_result("error", str(exc), start_time)

    # ---- Solve layout ----
    from archai.homeai.production_solver_adapter import solve_architectural_layout
    try:
        result = solve_architectural_layout(
            validated_plot_width,
            validated_plot_length,
            validated_rooms,
            required_adjacencies or [],
            forbidden_adjacencies or [],
            entrance_room_id,
            entrance_boundary,
            opening_width_ft,
            conceptual_design_mode,
            allowed_bounds=allowed_bounds, require_window_hosts=True,
            blocked_window_sides=blocked_window_sides,
        )
    except Exception as e:
        return _error_result("error", f"Solver exception: {e}", start_time)

    # Check solver status
    if result["status"] == "failed":
        # Preserve actual solver diagnostics instead of masking them.
        validation = dict(result.get("validation", {}))
        validation["topology_attempts"] = result.get("topology_attempts", [])
        details = "; ".join(str(e) for e in validation.get("errors", []))
        attempts = validation["topology_attempts"]
        counts = {}
        for attempt in attempts:
            stage = attempt.get("rejection_stage", "post_solve")
            status = attempt.get("cp_sat_status", "UNKNOWN")
            key = f"{stage}:{status}"
            counts[key] = counts.get(key, 0) + 1
        validation["attempt_summary"] = counts
        preflight = validation.get("preflight", {})
        if validation.get("failure_stage") == "area_preflight":
            return _error_result(
                "infeasible", preflight.get("message", details), start_time,
                plot={"width": validated_plot_width, "length": validated_plot_length},
                rooms=validated_rooms, validation=validation,
            )
        if preflight:
            details = preflight["message"] + " Bounded topology search found no valid layout; global infeasibility is not established. " + details

        if validation.get("timeout", False):
            return _error_result(
                "timeout",
                "Solver time budget exceeded" + (f": {details}" if details else ""),
                start_time,
                plot={"width": validated_plot_width, "length": validated_plot_length},
                rooms=validated_rooms,
                validation=validation,
            )
        return _error_result(
            "infeasible",
            details or "No valid layout found within the attempted topologies; global infeasibility is not established",
            start_time,
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=validated_rooms,
            validation=validation,
        )

    if result["status"] == "validation_failed":
        # Return validation errors from the solver (unknown room IDs, contradictions, etc.)
        validation_errors = result.get("validation", {}).get("errors", ["Solver validation failed"])
        return _error_result(
            "validation_failed",
            "; ".join(validation_errors),
            start_time,
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=validated_rooms,
            validation=result.get("validation"),
        )

    if not result["rooms"]:
        return _error_result(
            "infeasible",
            "Solver returned no placed rooms",
            start_time,
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=validated_rooms,
        )

    placed_rooms = result.get("rooms")

    # Preserve solver-validated coordinates; wall spacing is encoded in CP-SAT.
    # Do not mutate geometry after adjacency and opening feasibility checks.

    # ---- Post-solver validation ----
    geom_validation = validate_layout(validated_plot_width, validated_plot_length, placed_rooms)
    dim_validation = validate_room_dimensions(placed_rooms, validated_rooms)

    bounds_validation = validate_bounds(validated_plot_width, validated_plot_length, placed_rooms)
    overlap_validation = validate_no_overlaps(placed_rooms)

    envelope = result.get('allowed_bounds', allowed_bounds)
    if allowed_bounds is not None and (envelope is None or any(abs(a-b)>1e-7 for a,b in zip(allowed_bounds,envelope))):
        return _error_result('error', 'Solver changed requested setback envelope', start_time)
    physical_validation = validate_physical_geometry(validated_plot_width, validated_plot_length, placed_rooms, allowed_bounds=envelope)

    all_valid = (
        physical_validation['valid'] and
        geom_validation["valid"]
        and dim_validation["valid"]
        and bounds_validation["valid"]
        and overlap_validation["valid"]
    )

    validation_result = {
        "geometry": geom_validation,
        "dimensions": dim_validation,
        "bounds": bounds_validation,
        "overlaps": overlap_validation,
        "physical": physical_validation,
        "allowed_bounds": envelope,
        "requested_allowed_bounds": allowed_bounds,
        "topology_attempts": result.get("topology_attempts", []),
        "overall_valid": all_valid,
    }

    if not all_valid:
        all_errors = []
        for v in [geom_validation, dim_validation, bounds_validation, overlap_validation, physical_validation]:
            all_errors.extend(v.get("errors", []))
        return _error_result(
            "error",
            f"Post-solver validation failed: {'; '.join(all_errors)}",
            start_time=time.time(),
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=placed_rooms,
            validation=validation_result,
        )

    # A solved rectangle schedule must still contain every requested room.
    requested_ids = {r["id"] for r in validated_rooms}
    placed_ids = {r["id"] for r in placed_rooms}
    missing_ids = sorted(requested_ids - placed_ids)
    requirement_review = dict(schedule_complete=not missing_ids,
                              missing_room_ids=missing_ids,
                              client_brief_verified=False,
                              parking_verified=False,
                              scope="Submitted room schedule only; original client brief and parking require separate verification")
    if missing_ids:
        return _error_result("error", "Required rooms missing from solved layout: " + ", ".join(missing_ids),
                             start_time, rooms=placed_rooms, validation=requirement_review)

    # ---- Calculate metrics ----
    total_area = sum(r["width"] * r["length"] for r in placed_rooms)
    plot_area = site_polygon.area_sqft if site_polygon is not None else validated_plot_width * validated_plot_length
    allocated_pct = (total_area / plot_area) * 100

    from archai.homeai.vastu import assess_vastu
    try:
        vastu=assess_vastu(placed_rooms,(0,0,validated_plot_width,validated_plot_length),mode=vastu_mode,north_angle_deg=site_polygon.north_angle_deg if site_polygon is not None else north_angle_deg)
        if not vastu.get('accepted',True):
            return _error_result('error','Selected layout conflicts with strict Vastu: '+', '.join(vastu['violations']),start_time)
    except (ValueError,TypeError) as exc:
        return _error_result('error',str(exc),start_time)

    # ---- Generate output files ----
    output_dir = OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    adjacency_validation = result.get("adjacency_validation", {"passed": True, "errors": []})
    conceptual_warnings = result.get("conceptual_warnings", [])

    from archai.layout.drawing_intent import plan_drawing_inputs
    from archai.layout.drawing_pipeline import build_drawing
    try:
        inputs = plan_drawing_inputs(
            placed_rooms, validated_plot_width, validated_plot_length,
            entrance_room=entrance_room_id, road_side=entrance_boundary,
            allowed_bounds=envelope, ownership=explicit_ownership)
        # Stage only this run's files; failed drawing attempts leave no result folder.
        with TemporaryDirectory(prefix=".pending_", dir=output_dir) as staging:
            stage = Path(staging)
            drawing = build_drawing(
                validated_plot_width, validated_plot_length, placed_rooms, stage,
                allowed_bounds=envelope, site_polygon=site_polygon, blocked_window_sides=blocked_window_sides, opening_details=opening_details,
                optimization_reuse=result.get('_drawing_reuse'), **inputs)
            if not (stage / "floorplan.dxf").is_file():
                raise ValueError("DXF export failed")
            sequence = _next_sequence(output_dir)
            for _ in range(10):
                folder_name = _build_result_folder(
                    validated_plot_width, validated_plot_length, placed_rooms,
                    drawing["entrance_side"], sequence)
                result_dir = output_dir / folder_name
                validate_output_path(output_dir, result_dir)
                try:
                    result_dir.mkdir(exist_ok=False)
                    break
                except FileExistsError:
                    sequence = _next_sequence(output_dir)
            else:
                raise ValueError("Could not reserve a unique result folder")
            for old, new in (
                ("floorplan.dxf", f"{folder_name}.dxf"),
                ("floorplan.svg", f"{folder_name}.svg"),
                ("floorplan.html", f"{folder_name}.html"),
                ("report.json", f"{folder_name}_report.json"),
            ):
                (stage / old).rename(result_dir / new)
    except Exception as exc:
        return _error_result("error", f"Architectural drawing failed: {exc}", start_time,
                             rooms=placed_rooms, validation=validation_result)
    drawing_dir = result_dir
    dxf_path = result_dir / f"{folder_name}.dxf"
    dxf_success = dxf_path.is_file()

    # Preserve editable diagnostic output, but distinguish export from design acceptance.
    failed_rules = drawing.get("architectural_rules", {}).get("failed", [])
    circulation = drawing.get("circulation", {})
    architectural_valid = not (failed_rules or drawing.get("collisions") or
                               circulation.get("unreachable_rooms") or
                               any(d.get("inaccessible_fixtures") or not d.get("all_doorways_connected", True)
                                   for d in circulation.get("rooms", {}).values()) or
                               drawing.get("furniture", {}).get("unplaced") or
                               any(v == "circulation_unresolved" for v in drawing.get("furniture", {}).get("room_statuses", {}).values()))
    design_status = "solved" if architectural_valid else "architectural_review_required"
    review_reasons = []
    if failed_rules:
        review_reasons.append(f"Failed architectural rules: {failed_rules}")
    if drawing.get("collisions"):
        review_reasons.append(f"Collisions: {drawing['collisions']}")
    if circulation.get("unreachable_rooms"):
        review_reasons.append(f"Unreachable rooms: {circulation['unreachable_rooms']}")
    for rid, detail in circulation.get("rooms", {}).items():
        if detail.get("inaccessible_fixtures"):
            review_reasons.append(f"{rid}: inaccessible fixtures {detail['inaccessible_fixtures']}")
        if not detail.get("all_doorways_connected", True):
            review_reasons.append(f"{rid}: disconnected doorways")
    if drawing.get("furniture", {}).get("unplaced"):
        review_reasons.append(f"Unplaced furniture: {drawing['furniture']['unplaced']}")
    for rid, status in drawing.get("furniture", {}).get("room_statuses", {}).items():
        if status == "circulation_unresolved":
            review_reasons.append(f"{rid}: circulation unresolved")
    review_error = "; ".join(review_reasons) if not architectural_valid else None


    # Save JSON
    json_data = {
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": allocated_pct,
        "validation": validation_result,
        "adjacency_validation": adjacency_validation,
        "solve_time_seconds": round(time.time() - start_time, 3),
        "status": design_status,
        "error": review_error,
        "architectural_valid": architectural_valid,
        "failed_architectural_rules": failed_rules,
        "conceptual_warnings": conceptual_warnings,
        "conceptual_mode": conceptual_design_mode,
    }
    if site_polygon is not None:
        json_data['survey_plot']=site_polygon.describe()
        json_data['site_grid']=site_grid
    json_data['requirement_review']=requirement_review
    json_data['vastu']=vastu
    json_data['drawing'] = drawing
    json_data['auto_added_rooms'] = result.get('auto_added_rooms', [])
    json_path = result_dir / f"{folder_name}.json"
    validate_output_path(output_dir, json_path)
    json_path.write_text(json.dumps(json_data, indent=2), encoding='utf-8')

    return {
        "success": architectural_valid,
        "error": review_error,
        "dxf_generated": dxf_success,
        "survey_plot": site_polygon.describe() if site_polygon is not None else None,
        "site_grid": site_grid,
        "vastu": vastu,
        "requirement_review": requirement_review,
        "status": design_status,
        "architectural_valid": architectural_valid,
        "failed_architectural_rules": failed_rules,
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": round(allocated_pct, 2),
        "validation": validation_result,
        "adjacency_validation": adjacency_validation,
        "conceptual_warnings": conceptual_warnings,
        "conceptual_mode": conceptual_design_mode,
        "solve_time_seconds": round(time.time() - start_time, 3),
        "drawing_requires_review": drawing["requires_review"],
        "auto_added_rooms": result.get("auto_added_rooms", []),
        "output_files": {
            "report_path": str(drawing_dir / f"{folder_name}_report.json"),
            "svg_path": str(drawing_dir / f"{folder_name}.svg"),
            "html_path": str(drawing_dir / f"{folder_name}.html"),
            "json_path": str(json_path),
            "dxf_path": str(dxf_path) if dxf_success else None,
        },
    }


def _error_result(
    status: str,
    message: str,
    start_time: float,
    plot: Dict[str, float] = None,
    rooms: List[Dict[str, Any]] = None,
    validation: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Create a standardized error result."""
    return {
        "success": False,
        "status": status,
        "error": message,
        "plot": plot,
        "rooms": rooms,
        "total_room_area_sq_ft": sum(r["width"] * r["length"] for r in rooms) if rooms else 0,
        "allocated_plot_percentage": 0.0,
        "validation": validation,
        "output_files": {},
        "solve_time_seconds": round(time.time() - start_time, 3),
    }

# Public tool contract; registration is shared by direct callers and the agent.
from .registry import registry

TOOL_SPEC = {
    "name": "generate_floorplan",
    "description": "Generate an editable architectural floorplan from approved room dimensions and constraints in feet.",
    "parameters": {
        "type": "object",
        "properties": {
            "plot_width": {
                "type": "number"
            },
            "plot_length": {
                "type": "number"
            },
            "rooms": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {
                            "type": "string"
                        },
                        "type": {
                            "type": "string"
                        },
                        "width": {
                            "type": "number"
                        },
                        "length": {
                            "type": "number"
                        },
                        "bathroom_role": {
                            "type": "string",
                            "enum": [
                                "attached",
                                "common"
                            ]
                        },
                        "assigned_to": {
                            "type": "string"
                        },
                        "attached_to_id": {
                            "type": "string"
                        }
                    },
                    "required": [
                        "id",
                        "type",
                        "width",
                        "length"
                    ],
                    "additionalProperties": False
                }
            },
            "required_adjacencies": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string"
                        },
                        "target": {
                            "type": "string"
                        }
                    },
                    "required": [
                        "source",
                        "target"
                    ],
                    "additionalProperties": False
                }
            },
            "forbidden_adjacencies": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "source": {
                            "type": "string"
                        },
                        "target": {
                            "type": "string"
                        }
                    },
                    "required": [
                        "source",
                        "target"
                    ],
                    "additionalProperties": False
                }
            },
            "entrance_room_id": {
                "type": "string"
            },
            "entrance_boundary": {
                "type": "string"
            },
            "opening_width_ft": {
                "type": "number"
            },
            "conceptual_design_mode": {
                "type": "boolean"
            },
            "setbacks": {
                "type": "object",
                "properties": {
                    "south": {
                        "type": "number",
                        "minimum": 0
                    },
                    "north": {
                        "type": "number",
                        "minimum": 0
                    },
                    "west": {
                        "type": "number",
                        "minimum": 0
                    },
                    "east": {
                        "type": "number",
                        "minimum": 0
                    }
                },
                "additionalProperties": False
            }
        },
        "required": [
            "plot_width",
            "plot_length",
            "rooms"
        ],
        "additionalProperties": False
    },
    "function": generate_floorplan,
}
if registry.get(TOOL_SPEC["name"]) is None:
    registry.register(**TOOL_SPEC)
