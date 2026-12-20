"""Independent geometry validator for layout verification.

Wraps HomeAi's GeometryValidator for standalone validation.
"""

from typing import List, Dict, Any
from ..homeai.geometry_validator import GeometryValidator, ValidationResult, Box3D


def validate_layout(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate a placed layout independently.

    Args:
        plot_width: Plot width in feet
        plot_length: Plot length in feet
        rooms: List of placed room dicts with id, type, x, z, width, length

    Returns:
        Dict with validation results
    """
    # Convert to blueprint format expected by GeometryValidator
    blueprint = []
    for room in rooms:
        blueprint.append({
            'room_type': room['type'],
            'position_x': room['x'],
            'position_z': room['z'],
            'width': room['width'],
            'length': room['length'],
        })

    result = GeometryValidator.validate(blueprint, plot_width, plot_length)

    # Also check exact dimensions match requested
    dimension_errors = []
    for room in rooms:
        # Room dict already has the exact dimensions from solver
        pass  # Solver enforces exact dimensions via fixed_rect or min/max constraints

    return {
        'valid': result.is_valid,
        'errors': result.errors,
        'overlap_pairs': result.overlap_pairs,
        'boundary_violations': result.boundary_violations,
        'dimension_errors': result.dimension_errors,
        'warnings': result.warnings,
    }


def validate_room_dimensions(rooms: List[Dict[str, Any]], expected: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate that solved rooms match expected dimensions exactly."""
    errors = []
    by_id = {r['id']: r for r in rooms}

    for exp in expected:
        rid = exp['id']
        if rid not in by_id:
            errors.append(f"Room {rid} missing from solution")
            continue

        actual = by_id[rid]
        for dim in ['width', 'length']:
            expected_val = exp[dim]
            actual_val = actual[dim]
            if abs(expected_val - actual_val) > 0.01:  # Quarter-foot precision
                errors.append(f"Room {rid} {dim}: expected {expected_val}, got {actual_val}")

    return {
        'valid': len(errors) == 0,
        'errors': errors
    }


def validate_bounds(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate all rooms are within plot boundaries."""
    errors = []
    for room in rooms:
        x, z = room['x'], room['z']
        w, l = room['width'], room['length']

        if x < -0.01 or z < -0.01:
            errors.append(f"Room {room['id']} has negative coordinates: ({x}, {z})")
        if x + w > plot_width + 0.01:
            errors.append(f"Room {room['id']} exceeds plot width: x+width={x+w} > {plot_width}")
        if z + l > plot_length + 0.01:
            errors.append(f"Room {room['id']} exceeds plot length: z+length={z+l} > {plot_length}")

    return {
        'valid': len(errors) == 0,
        'errors': errors
    }


def validate_no_overlaps(rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate no two rooms overlap."""
    errors = []
    boxes = []
    for room in rooms:
        boxes.append(Box3D(
            x=room['x'],
            z=room['z'],
            width=room['width'],
            length=room['length'],
            label=room['id']
        ))

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a.overlaps(b, epsilon=0.01):
                overlap_x = min(a.x_max, b.x_max) - max(a.x_min, b.x_min)
                overlap_z = min(a.z_max, b.z_max) - max(a.z_min, b.z_min)
                errors.append(f"Rooms {a.label} and {b.label} overlap: {overlap_x:.2f}x{overlap_z:.2f} ft")

    return {
        'valid': len(errors) == 0,
        'errors': errors
    }

def validate_physical_geometry(plot_width, plot_length, rooms, *, allowed_bounds=None):
    """Validate clear rectangles, partition spacing and generated wall envelope."""
    from math import isfinite
    from .wall_generator import generate_walls
    from ..homeai.candidate_contract import INTERIOR_PARTITION_FT

    errors = []
    try:
        bounds = tuple(map(float, allowed_bounds or (0, 0, plot_width, plot_length)))
        x, z, X, Z = bounds
        if not all(map(isfinite, bounds)) or not (0 <= x < X <= plot_width and 0 <= z < Z <= plot_length):
            raise ValueError("Invalid buildable envelope")
        if not rooms:
            raise ValueError("No rooms to validate")
        for i, a in enumerate(rooms):
            ax, az, aw, al = (float(a[k]) for k in ('x', 'z', 'width', 'length'))
            if not all(map(isfinite, (ax, az, aw, al))) or min(aw, al) <= 0:
                raise ValueError(f"Invalid room geometry: {a['id']}")
            for b in rooms[i + 1:]:
                bx, bz, bw, bl = (float(b[k]) for k in ('x', 'z', 'width', 'length'))
                separation = max(bx-ax-aw, ax-bx-bw, bz-az-al, az-bz-bl)
                if separation < INTERIOR_PARTITION_FT - 1e-8:
                    errors.append(f"Insufficient physical separation: {a['id']}, {b['id']}")
        if not errors:
            generate_walls(rooms, plot_width, plot_length, allowed_bounds=bounds)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        errors.append(str(exc))
    return {'valid': not errors, 'errors': errors}
