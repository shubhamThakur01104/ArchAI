"""DXF generation tool for ArchAI agent.

Wraps the existing create_room function from main.py with validation
and safe file output to the output/ directory.
"""

import os
from pathlib import Path
from typing import Dict, Any

import ezdxf

# Import the existing create_room function
from main import create_room, DIMSTYLE_NAME, _configure_dimstyle
from .validation import (
    MAX_DIMENSION,
    ValidationError,
    sanitize_filename,
    validate_dimension,
    validate_output_path,
    validate_room_name,
)

OUTPUT_DIR = Path("output/floorplans")


def create_room_dxf(name: str, width: float, length: float) -> Dict[str, Any]:
    """Create a room DXF file and save it to output/ directory.

    Args:
        name: Room name (e.g., "Bedroom", "Kitchen")
        width: Room width in feet (positive, finite, <= 10000)
        length: Room length in feet (positive, finite, <= 10000)

    Returns:
        Dict with result info including file path and room details.

    Raises:
        ValidationError: If validation fails.
        OSError: If file cannot be written or too many files exist.
    """
    # Validate inputs using shared validation
    validated_name = validate_room_name(name)
    validated_width = validate_dimension("width", width)
    validated_length = validate_dimension("length", length)

    # Sanitize and prepare output path
    safe_name = sanitize_filename(validated_name)
    output_dir = OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename to prevent overwrites
    base_name = f"{safe_name}_{validated_width:.0f}x{validated_length:.0f}"
    file_path = output_dir / f"{base_name}.dxf"

    counter = 1
    while file_path.exists():
        file_path = output_dir / f"{base_name}_{counter}.dxf"
        counter += 1
        if counter > 1000:
            raise OSError("Too many existing files with similar names")

    # Validate output path is within output directory
    validate_output_path(output_dir, file_path)

    # Create the DXF document using existing function
    # Note: create_room expects the original values for text formatting
    doc = create_room(validated_name, validated_width, validated_length)

    # Save to file
    doc.saveas(str(file_path))

    area = validated_width * validated_length
    # Format area as integer when whole number (for backward compatibility with tests)
    area_display = int(area) if area == int(area) else area

    return {
        "success": True,
        "file_path": str(file_path),
        "room_name": validated_name,
        "width_ft": validated_width,
        "length_ft": validated_length,
        "area_sq_ft": area,
        "message": f"Created {validated_name} ({validated_width:.0f} x {validated_length:.0f} ft = {area_display} sq ft) at {file_path}",
    }


def calculate_area(width: float, length: float) -> Dict[str, Any]:
    """Calculate rectangle area in square feet.

    Args:
        width: Width in feet
        length: Length in feet

    Returns:
        Dict with area calculation.
    """
    # Use shared validation
    validated_width = validate_dimension("width", width)
    validated_length = validate_dimension("length", length)

    area = validated_width * validated_length
    return {
        "area": area,
        "unit": "sq ft",
        "width": validated_width,
        "length": validated_length,
    }


# Tool specifications for registry
TOOL_SPECS = [
    {
        "name": "calculate_area",
        "description": "Calculate the floor area of a rectangular room in square feet.",
        "parameters": {
            "type": "object",
            "properties": {
                "width": {"type": "number", "description": "Room width in feet"},
                "length": {"type": "number", "description": "Room length in feet"},
            },
            "required": ["width", "length"],
            "additionalProperties": False,
        },
        "function": calculate_area,
    },
    {
        "name": "create_room_dxf",
        "description": "Create a DXF drawing of a rectangular room with dimensions and labels. Returns the file path.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Room name (e.g., Bedroom, Kitchen)"},
                "width": {"type": "number", "description": "Room width in feet"},
                "length": {"type": "number", "description": "Room length in feet"},
            },
            "required": ["name", "width", "length"],
            "additionalProperties": False,
        },
        "function": create_room_dxf,
    },
]
