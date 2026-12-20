"""Floorplan generation tool for ArchAI agent.

Integrates the multi-room layout solver, validator, and DXF exporter
into a single tool for natural language floorplan generation.
"""

import json
import time
import uuid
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

OUTPUT_DIR = Path("output/floorplans")
MAX_ROOMS = 20
MAX_PLOT_DIMENSION = 5000  # feet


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
) -> Dict[str, Any]:
    """Generate a multi-room floorplan layout on a rectangular plot.

    Args:
        plot_width: Plot width in feet (positive, finite, <= 5000)
        plot_length: Plot length in feet (positive, finite, <= 5000)
        rooms: List of room dicts with:
            - id: Unique room identifier (string, required)
            - type: Room type (string, required, e.g., "bedroom", "living_room", "kitchen", "bathroom")
            - width: Room width in feet (positive, finite)
            - length: Room length in feet (positive, finite)
        required_adjacencies: Optional list of adjacency dicts with 'source' and 'target' room IDs
            that MUST be adjacent (share >= 1ft wall). Corner contact does not qualify.
        forbidden_adjacencies: Optional list of adjacency dicts with 'source' and 'target' room IDs
            that must NOT be adjacent (no shared boundary).
        entrance_room_id: Optional room ID designated as the entrance room.
        entrance_boundary: Optional plot boundary for entrance ("north", "south", "east", "west",
            "front", "back", "left", "right", or "z=0", "z=40", "x=0", "x=30" format).
        opening_width_ft: Configurable conceptual opening width for entrance validation (default 3.0 ft).
        conceptual_design_mode: When True, treats architectural defaults as recommendations
            for rooms with exact user-specified dimensions, returning warnings instead
            of hard constraints. Disabled by default for backward compatibility.
            Results are labeled as conceptual and not verified for building-code compliance.

    Returns:
        Dict with structured results including:
        - success: boolean
        - status: "solved" | "infeasible" | "timeout" | "error"
        - plot: {width, length}
        - rooms: list of placed rooms with coordinates and dimensions
        - total_room_area_sq_ft: float
        - allocated_plot_percentage: float
        - validation: dict with validation results
        - adjacency_validation: dict with required/forbidden adjacency results including shared boundary lengths
        - output_files: {json_path, dxf_path}
        - solve_time_seconds: float
        - error: string (if failed)
        - conceptual_warnings: list of warnings when conceptual_design_mode is enabled
        - conceptual_mode: boolean indicating if conceptual design mode was used
    """
    start_time = time.time()

    # ---- Input validation ----
    try:
        validated_plot_width = validate_dimension("plot_width", plot_width)
        validated_plot_length = validate_dimension("plot_length", plot_length)
    except ValidationError as e:
        return _error_result("error", str(e), start_time)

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
    solver = LayoutSolver(max_workers=1, max_time_seconds=30.0)
    try:
        result = solver.solve_with_adjacencies(
            validated_plot_width,
            validated_plot_length,
            validated_rooms,
            required_adjacencies or [],
            forbidden_adjacencies or [],
            entrance_room_id,
            entrance_boundary,
            opening_width_ft,
            conceptual_design_mode,
            allowed_bounds=allowed_bounds,
        )
    except Exception as e:
        return _error_result("error", f"Solver exception: {e}", start_time)

    solve_time = time.time() - start_time

    # Check solver status
    if result["status"] == "failed":
        # Preserve actual solver diagnostics instead of masking them.
        validation = dict(result.get("validation", {}))
        validation["topology_attempts"] = result.get("topology_attempts", [])
        details = "; ".join(str(e) for e in validation.get("errors", []))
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
            details or "No valid layout found within the attempted topologies",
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

    placed_rooms = result["rooms"]

    # ---- Independent validation ----
    # 1. Validate layout with GeometryValidator
    geom_validation = validate_layout(validated_plot_width, validated_plot_length, placed_rooms)

    # 2. Validate exact dimensions match
    dim_validation = validate_room_dimensions(placed_rooms, validated_rooms)

    # 3. Validate bounds
    bounds_validation = validate_bounds(validated_plot_width, validated_plot_length, placed_rooms)

    # 4. Validate no overlaps
    overlap_validation = validate_no_overlaps(placed_rooms)

    envelope = result.get('allowed_bounds', allowed_bounds)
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
        "overall_valid": all_valid,
    }

    if not all_valid:
        # Collect all errors
        all_errors = []
        for v in [geom_validation, dim_validation, bounds_validation, overlap_validation, physical_validation]:
            all_errors.extend(v.get("errors", []))
        return _error_result(
            "error",
            f"Post-solver validation failed: {'; '.join(all_errors)}",
            start_time,
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=placed_rooms,
            validation=validation_result,
        )

    # ---- Calculate metrics ----
    total_area = sum(r["width"] * r["length"] for r in placed_rooms)
    plot_area = validated_plot_width * validated_plot_length
    allocated_pct = (total_area / plot_area) * 100

    # ---- Generate output files ----
    output_dir = OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    # Unique base name
    base_name = f"floorplan_{validated_plot_width:.0f}x{validated_plot_length:.0f}_{len(placed_rooms)}rooms_{uuid.uuid4().hex[:8]}"
    json_path = output_dir / f"{base_name}.json"
    dxf_path = output_dir / f"{base_name}.dxf"

    validate_output_path(output_dir, json_path)
    validate_output_path(output_dir, dxf_path)

    # Include adjacency validation in results
    adjacency_validation = result.get("adjacency_validation", {"passed": True, "errors": []})
    conceptual_warnings = result.get("conceptual_warnings", [])

    # Build the actual architectural drawing before publishing success.
    from archai.layout.drawing_intent import plan_drawing_inputs
    from archai.layout.drawing_pipeline import build_drawing
    drawing_dir = output_dir / base_name
    validate_output_path(output_dir, drawing_dir / 'floorplan.dxf')
    try:
        inputs = plan_drawing_inputs(
            placed_rooms, validated_plot_width, validated_plot_length,
            entrance_room=entrance_room_id, road_side=entrance_boundary,
            allowed_bounds=envelope, ownership=explicit_ownership)
        drawing = build_drawing(
            validated_plot_width, validated_plot_length, placed_rooms, drawing_dir,
            allowed_bounds=envelope, **inputs)
    except Exception as exc:
        return _error_result("error", f"Architectural drawing failed: {exc}", start_time,
                             rooms=placed_rooms, validation=validation_result)
    dxf_path = drawing_dir / 'floorplan.dxf'
    dxf_success = dxf_path.is_file()
    if not dxf_success:
        return _error_result("error", "DXF export failed", start_time)

    # Save JSON
    json_data = {
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": allocated_pct,
        "validation": validation_result,
        "adjacency_validation": adjacency_validation,
        "solve_time_seconds": solve_time,
        "status": "solved",
        "conceptual_warnings": conceptual_warnings,
        "conceptual_mode": conceptual_design_mode,
    }
    json_data['drawing'] = drawing
    json_data['auto_added_rooms'] = result.get('auto_added_rooms', [])
    json_path.write_text(json.dumps(json_data, indent=2), encoding='utf-8')

    return {
        "success": True,
        "status": "solved",
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": round(allocated_pct, 2),
        "validation": validation_result,
        "adjacency_validation": adjacency_validation,
        "conceptual_warnings": conceptual_warnings,
        "conceptual_mode": conceptual_design_mode,
        "drawing_requires_review": drawing["requires_review"],
        "auto_added_rooms": result.get("auto_added_rooms", []),
        "output_files": {
            "report_path": str(drawing_dir / "report.json"),
            "svg_path": str(drawing_dir / "floorplan.svg"),
            "html_path": str(drawing_dir / "floorplan.html"),
            "json_path": str(json_path),
            "dxf_path": str(dxf_path) if dxf_success else None,
        },
        "solve_time_seconds": round(solve_time, 3),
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


# Tool specification for registry
TOOL_SPEC = {
    "name": "generate_floorplan",
    "description": "Generate a multi-room floorplan layout on a rectangular plot. Returns placed room coordinates, validation results, and output file paths (JSON and DXF). Supports optional required and forbidden room adjacency constraints, entrance planning, and circulation validation.",
    "parameters": {
        "type": "object",
        "properties": {
            "plot_width": {
                "type": "number",
                "description": "Plot width in feet (positive, max 5000)"
            },
            "plot_length": {
                "type": "number",
                "description": "Plot length in feet (positive, max 5000)"
            },
            "rooms": {
                "type": "array",
                "description": "List of rooms to place",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "Unique room identifier"},
                        "type": {"type": "string", "description": "Room type (e.g., bedroom, living_room, kitchen, bathroom)"},
                        "width": {"type": "number", "description": "Room width in feet (positive)"},
                        "length": {"type": "number", "description": "Room length in feet (positive)"},
                        "bathroom_role": {"type": "string", "enum": ["attached", "common"], "description": "Optional: for bathrooms, 'attached' means ensuite with explicit owner via assigned_to/attached_to_id; 'common' means accessible from circulation"},
                        "assigned_to": {"type": "string", "description": "Optional: for attached bathrooms, the room ID of the owner bedroom"},
                        "attached_to_id": {"type": "string", "description": "Optional: alternative field for attached bathroom owner bedroom ID"},
                    },
                    "required": ["id", "type", "width", "length"],
                    "additionalProperties": False,
                },
                "minItems": 1,
                "maxItems": 20,
            },
            "required_adjacencies": {
                "type": "array",
                "description": "Optional list of required room adjacencies. Each item is an object with 'source' and 'target' room IDs that MUST share a wall (>= 1ft). Corner contact does not qualify.",
                "items": {
                    "type": "object",
                    "properties": {
                        "source": {"type": "string", "description": "Source room ID"},
                        "target": {"type": "string", "description": "Target room ID"},
                    },
                    "required": ["source", "target"],
                    "additionalProperties": False,
                },
            },
            "forbidden_adjacencies": {
                "type": "array",
                "description": "Optional list of forbidden room adjacencies. Each item is an object with 'source' and 'target' room IDs that must NOT share any wall.",
                "items": {
                    "type": "object",
                    "properties": {
                        "source": {"type": "string", "description": "Source room ID"},
                        "target": {"type": "string", "description": "Target room ID"},
                    },
                    "required": ["source", "target"],
                    "additionalProperties": False,
                },
            },
            "entrance_room_id": {
                "type": "string",
                "description": "Optional room ID designated as the entrance room (must touch specified boundary)"
            },
            "entrance_boundary": {
                "type": "string",
                "description": "Optional plot boundary for entrance (e.g., 'south', 'north', 'east', 'west', 'front', 'back', 'left', 'right', 'z=0', 'x=30')"
            },
            "opening_width_ft": {
                "type": "number",
                "description": "Configurable conceptual opening width for entrance validation (default 3.0 ft)",
                "default": 3.0
            },
            "setbacks": {
                "type": "object",
                "description": "Optional setbacks in feet from each plot edge.",
                "properties": {
                    "south": {"type": "number", "minimum": 0},
                    "north": {"type": "number", "minimum": 0},
                    "west": {"type": "number", "minimum": 0},
                    "east": {"type": "number", "minimum": 0}
                },
                "additionalProperties": False
            },
            "conceptual_design_mode": {
                "type": "boolean",
                "description": "When true, treats architectural defaults as recommendations for rooms with exact user-specified dimensions, returning warnings instead of hard constraints. Results are labeled as conceptual and not verified for building-code compliance. Default: false.",
                "default": False
            },
        },
        "required": ["plot_width", "plot_length", "rooms"],
        "additionalProperties": False,
    },
    "function": generate_floorplan,
}

# Auto-register when module is imported
from .registry import registry
registry.register(
    name=TOOL_SPEC["name"],
    description=TOOL_SPEC["description"],
    parameters=TOOL_SPEC["parameters"],
    function=TOOL_SPEC["function"],
)