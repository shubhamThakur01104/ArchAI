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


def generate_floorplan(
    plot_width: float,
    plot_length: float,
    rooms: List[Dict[str, Any]],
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

    Returns:
        Dict with structured results including:
        - success: boolean
        - status: "solved" | "infeasible" | "timeout" | "error"
        - plot: {width, length}
        - rooms: list of placed rooms with coordinates and dimensions
        - total_room_area_sq_ft: float
        - allocated_plot_percentage: float
        - validation: dict with validation results
        - output_files: {json_path, dxf_path}
        - solve_time_seconds: float
        - error: string (if failed)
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

        validated_rooms.append({
            "id": room_id,
            "type": room_type,
            "width": width,
            "length": length,
        })

    # ---- Solve layout ----
    solver = LayoutSolver(max_workers=1, max_time_seconds=30.0)
    try:
        result = solver.solve(validated_plot_width, validated_plot_length, validated_rooms)
    except Exception as e:
        return _error_result("error", f"Solver exception: {e}", start_time)

    solve_time = time.time() - start_time

    # Check solver status
    if result["status"] == "failed":
        # Distinguish infeasible from timeout
        validation = result.get("validation", {})
        if validation.get("timeout", False):
            return _error_result(
                "timeout",
                "Solver timed out - layout may be too constrained",
                start_time,
                plot={"width": validated_plot_width, "length": validated_plot_length},
                rooms=validated_rooms,
            )
        return _error_result(
            "infeasible",
            "Layout is infeasible - rooms cannot be placed without overlap or boundary violation",
            start_time,
            plot={"width": validated_plot_width, "length": validated_plot_length},
            rooms=validated_rooms,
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

    all_valid = (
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
        "overall_valid": all_valid,
    }

    if not all_valid:
        # Collect all errors
        all_errors = []
        for v in [geom_validation, dim_validation, bounds_validation, overlap_validation]:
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

    # Save JSON
    json_data = {
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": allocated_pct,
        "validation": validation_result,
        "solve_time_seconds": solve_time,
        "status": "solved",
    }
    json_path.write_text(json.dumps(json_data, indent=2))

    # Export DXF
    dxf_success = export_layout_dxf(validated_plot_width, validated_plot_length, placed_rooms, str(dxf_path))

    return {
        "success": True,
        "status": "solved",
        "plot": {"width": validated_plot_width, "length": validated_plot_length},
        "rooms": placed_rooms,
        "total_room_area_sq_ft": total_area,
        "allocated_plot_percentage": round(allocated_pct, 2),
        "validation": validation_result,
        "output_files": {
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
    "description": "Generate a multi-room floorplan layout on a rectangular plot. Returns placed room coordinates, validation results, and output file paths (JSON and DXF).",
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
                    },
                    "required": ["id", "type", "width", "length"],
                    "additionalProperties": False,
                },
                "minItems": 1,
                "maxItems": 20,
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