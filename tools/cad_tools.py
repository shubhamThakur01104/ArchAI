"""CAD tools for ArchAI agent - drawing creation, modification, and inspection.

Provides tools for AI-driven CAD operations with stable entity identification.
Uses ezdxf with XDATA for persistent entity tracking across save/load cycles.
"""

import os
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import ezdxf

from .validation import (
    MAX_DIMENSION,
    validate_dimension,
    validate_output_path,
    validate_room_name,
    sanitize_filename,
    ValidationError,
)

OUTPUT_DIR = Path("output/floorplans")
LIBRECAD_EXE = r"G:\Architect\LibreCAD\LibreCAD.exe"

# Module-level state for tracking managed LibreCAD process
_librecad_proc: Optional[subprocess.Popen] = None
_librecad_file: Optional[str] = None

# XDATA app ID for ArchAI entity tracking
APP_ID = "ARCHAI"


def _ensure_app_id(doc: ezdxf.Document) -> None:
    """Ensure the ARCHAI app ID exists in the document."""
    if APP_ID not in doc.appids:
        doc.appids.new(APP_ID)


def _get_active_drawing_path() -> Optional[Path]:
    """Get the path of the most recently created/modified drawing."""
    dxf_files = list(OUTPUT_DIR.glob("*.dxf"))
    if not dxf_files:
        return None
    return max(dxf_files, key=lambda p: p.stat().st_mtime)


def _load_drawing(path: Path) -> ezdxf.Document:
    """Load an existing DXF drawing."""
    return ezdxf.readfile(str(path))


def _find_entity_by_id(doc: ezdxf.Document, entity_id: str) -> Optional[Tuple[Any, str]]:
    """Find an entity by its ARCHAI XDATA ID. Returns (entity, handle) or None."""
    msp = doc.modelspace()
    for entity in msp:
        try:
            xdata = entity.get_xdata(APP_ID)
            if xdata:
                for tag in xdata:
                    if tag[0] == 1000 and tag[1] == entity_id:
                        return entity, entity.dxf.handle
        except Exception:
            continue
    return None


def _get_all_rooms(doc: ezdxf.Document) -> List[Dict[str, Any]]:
    """Extract all rooms from the drawing."""
    msp = doc.modelspace()
    rooms = []
    for entity in msp:
        if entity.dxftype() == "LWPOLYLINE":
            try:
                xdata = entity.get_xdata(APP_ID)
                entity_id = None
                entity_type = None
                if xdata:
                    for tag in xdata:
                        if tag[0] == 1000:
                            if tag[1].startswith("room_"):
                                entity_id = tag[1]
                            elif tag[1] in ("wall", "room_outline"):
                                entity_type = tag[1]

                if entity_id:
                    points = list(entity.get_points("xy"))
                    xs = [p[0] for p in points]
                    ys = [p[1] for p in points]
                    width = max(xs) - min(xs)
                    length = max(ys) - min(ys)
                    area = width * length

                    # Find associated label
                    label = None
                    for e in msp:
                        if e.dxftype() == "MTEXT":
                            try:
                                label_xdata = e.get_xdata(APP_ID)
                                if label_xdata:
                                    for tag in label_xdata:
                                        if tag[0] == 1000 and tag[1] == f"label_{entity_id}":
                                            label = e.text
                                            break
                            except Exception:
                                pass

                    rooms.append({
                        "id": entity_id,
                        "handle": entity.dxf.handle,
                        "width": width,
                        "length": length,
                        "area": area,
                        "label": label,
                        "points": points,
                    })
            except Exception:
                continue
    return rooms


def create_drawing(name: str = "drawing") -> Dict[str, Any]:
    """Create a new empty drawing context.

    Args:
        name: Base name for the drawing file

    Returns:
        Dict with drawing info including file path
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    safe_name = sanitize_filename(name)
    base_name = f"{safe_name}"
    file_path = OUTPUT_DIR / f"{base_name}.dxf"

    counter = 1
    while file_path.exists():
        file_path = OUTPUT_DIR / f"{base_name}_{counter}.dxf"
        counter += 1
        if counter > 1000:
            raise OSError("Too many existing files with similar names")

    validate_output_path(OUTPUT_DIR, file_path)

    # Create new DXF document
    doc = ezdxf.new("R2010")
    _ensure_app_id(doc)

    # Set units to feet
    doc.header["$INSUNITS"] = 2

    # Configure dimension style
    DIMSTYLE_NAME = "RoomFeet"
    DIM_STYLE = {
        "dimasz": 0.18,
        "dimtxt": 0.25,
        "dimexo": 0.083,
        "dimdli": 0.375,
        "dimexe": 0.18,
        "dimscale": 1.0,
        "dimdec": 2,
        "dimtad": 1,
        "dimtix": 0,
        "dimjust": 0,
    }
    if DIMSTYLE_NAME in doc.dimstyles:
        dimstyle = doc.dimstyles[DIMSTYLE_NAME]
    else:
        dimstyle = doc.dimstyles.new(DIMSTYLE_NAME)
    for attr, value in DIM_STYLE.items():
        setattr(dimstyle.dxf, attr, value)

    # Create layers
    doc.layers.new("WALLS", dxfattribs={"color": 7})
    doc.layers.new("DIMENSIONS", dxfattribs={"color": 6})
    doc.layers.new("ROOM_LABELS", dxfattribs={"color": 7})

    doc.saveas(str(file_path))

    return {
        "success": True,
        "file_path": str(file_path),
        "drawing_name": safe_name,
        "message": f"Created new drawing: {file_path}",
    }


def add_rectangle(
    width: float,
    length: float,
    entity_id: str,
    x: float = 0.0,
    y: float = 0.0,
    label: Optional[str] = None,
    drawing_path: Optional[str] = None
) -> Dict[str, Any]:
    """Add a rectangle (room) to a drawing.

    Args:
        width: Rectangle width in feet
        length: Rectangle length in feet
        entity_id: Stable identifier for this rectangle (e.g., "room_1", "bedroom")
        x: X coordinate of lower-left corner (default 0)
        y: Y coordinate of lower-left corner (default 0)
        label: Optional room label text
        drawing_path: Path to drawing file (uses most recent if not specified)

    Returns:
        Dict with result info
    """
    validated_width = validate_dimension("width", width)
    validated_length = validate_dimension("length", length)
    validated_entity_id = validate_room_name(entity_id)

    if drawing_path:
        path = Path(drawing_path)
    else:
        path = _get_active_drawing_path()
        if not path:
            return {"error": "No active drawing. Create a drawing first."}

    if not path.exists():
        return {"error": f"Drawing not found: {path}"}

    validate_output_path(OUTPUT_DIR, path)

    doc = _load_drawing(path)
    _ensure_app_id(doc)
    msp = doc.modelspace()

    # Check if entity_id already exists
    existing = _find_entity_by_id(doc, validated_entity_id)
    if existing:
        return {"error": f"Entity with ID '{validated_entity_id}' already exists. Use modify_rectangle to change it."}

    # Rectangle corners
    p1 = (x, y)
    p2 = (x + validated_width, y)
    p3 = (x + validated_width, y + validated_length)
    p4 = (x, y + validated_length)

    # Add rectangle polyline
    rect = msp.add_lwpolyline([p1, p2, p3, p4], close=True, dxfattribs={"layer": "WALLS"})

    # Tag with ARCHAI XDATA
    rect.set_xdata(APP_ID, [(1000, validated_entity_id), (1000, "room_outline")])

    # Add dimensions
    DIM_OFFSET = 0.5
    DIMSTYLE_NAME = "RoomFeet"

    # Width dimension (bottom)
    msp.add_linear_dim(
        base=(x + validated_width / 2, y - DIM_OFFSET),
        p1=(x, y),
        p2=(x + validated_width, y),
        dimstyle=DIMSTYLE_NAME,
    ).render()

    # Length dimension (left)
    msp.add_linear_dim(
        base=(x - DIM_OFFSET, y + validated_length / 2),
        p1=(x, y),
        p2=(x, y + validated_length),
        dimstyle=DIMSTYLE_NAME,
    ).render()

    # Add label if provided
    if label:
        center_x = x + validated_width / 2
        center_y = y + validated_length / 2
        text = msp.add_mtext(
            label,
            dxfattribs={
                "insert": (center_x, center_y),
                "char_height": 0.8,
                "attachment_point": 5,
                "layer": "ROOM_LABELS",
            },
        )
        text.set_xdata(APP_ID, [(1000, f"label_{validated_entity_id}")])

        # Add area text
        area = validated_width * validated_length
        area_display = int(area) if area == int(area) else area
        msp.add_mtext(
            f"Area: {area_display} sq ft",
            dxfattribs={
                "insert": (center_x, center_y - 1.5),
                "char_height": 0.4,
                "attachment_point": 5,
                "layer": "ROOM_LABELS",
            },
        ).set_xdata(APP_ID, [(1000, f"label_{validated_entity_id}")])

    doc.saveas(str(path))

    return {
        "success": True,
        "file_path": str(path),
        "entity_id": validated_entity_id,
        "handle": rect.dxf.handle,
        "width": validated_width,
        "length": validated_length,
        "area": validated_width * validated_length,
        "x": x,
        "y": y,
        "label": label,
        "message": f"Added rectangle '{validated_entity_id}' ({validated_width} x {validated_length} ft) at ({x}, {y})",
    }


def modify_rectangle(
    entity_id: str,
    width: Optional[float] = None,
    length: Optional[float] = None,
    x: Optional[float] = None,
    y: Optional[float] = None,
    label: Optional[str] = None,
    drawing_path: Optional[str] = None
) -> Dict[str, Any]:
    """Modify an existing rectangle in the drawing.

    Args:
        entity_id: Stable identifier of the rectangle to modify
        width: New width in feet (optional)
        length: New length in feet (optional)
        x: New X coordinate of lower-left corner (optional)
        y: New Y coordinate of lower-left corner (optional)
        label: New room label text (optional)
        drawing_path: Path to drawing file (uses most recent if not specified)

    Returns:
        Dict with result info
    """
    if drawing_path:
        path = Path(drawing_path)
    else:
        path = _get_active_drawing_path()
        if not path:
            return {"error": "No active drawing."}

    if not path.exists():
        return {"error": f"Drawing not found: {path}"}

    doc = _load_drawing(path)
    _ensure_app_id(doc)
    msp = doc.modelspace()

    # Find the rectangle entity
    result = _find_entity_by_id(doc, entity_id)
    if not result:
        return {"error": f"Entity with ID '{entity_id}' not found in drawing."}

    rect, handle = result

    if rect.dxftype() != "LWPOLYLINE":
        return {"error": f"Entity '{entity_id}' is not a rectangle."}

    # Get current geometry
    points = list(rect.get_points("xy"))
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    current_x = min(xs)
    current_y = min(ys)
    current_width = max(xs) - min(xs)
    current_length = max(ys) - min(ys)

    # Apply modifications
    new_x = x if x is not None else current_x
    new_y = y if y is not None else current_y
    new_width = validate_dimension("width", width) if width is not None else current_width
    new_length = validate_dimension("length", length) if length is not None else current_length

    # Update rectangle points
    p1 = (new_x, new_y)
    p2 = (new_x + new_width, new_y)
    p3 = (new_x + new_width, new_y + new_length)
    p4 = (new_x, new_y + new_length)

    # Clear and rebuild polyline
    rect.clear()
    for pt in [p1, p2, p3, p4]:
        rect.append_vertex(pt[0], pt[1])

    # Update dimensions - remove old dimensions associated with this room
    dims_to_remove = []
    for entity in msp:
        if entity.dxftype() == "DIMENSION":
            try:
                defpoint = entity.dxf.defpoint
                if (current_x - 1 <= defpoint.x <= current_x + current_width + 1 and
                    current_y - 1 <= defpoint.y <= current_y + current_length + 1):
                    dims_to_remove.append(entity)
            except Exception:
                pass

    for dim in dims_to_remove:
        msp.delete_entity(dim)

    # Add new dimensions
    DIM_OFFSET = 0.5
    DIMSTYLE_NAME = "RoomFeet"

    msp.add_linear_dim(
        base=(new_x + new_width / 2, new_y - DIM_OFFSET),
        p1=(new_x, new_y),
        p2=(new_x + new_width, new_y),
        dimstyle=DIMSTYLE_NAME,
    ).render()

    msp.add_linear_dim(
        base=(new_x - DIM_OFFSET, new_y + new_length / 2),
        p1=(new_x, new_y),
        p2=(new_x, new_y + new_length),
        dimstyle=DIMSTYLE_NAME,
    ).render()

    # Update label if provided
    if label is not None:
        # Remove old label
        for entity in msp:
            if entity.dxftype() == "MTEXT":
                try:
                    xdata = entity.get_xdata(APP_ID)
                    if xdata:
                        for tag in xdata:
                            if tag[0] == 1000 and tag[1] == f"label_{entity_id}":
                                msp.delete_entity(entity)
                                break
                except Exception:
                    pass

        # Add new label
        center_x = new_x + new_width / 2
        center_y = new_y + new_length / 2
        text = msp.add_mtext(
            label,
            dxfattribs={
                "insert": (center_x, center_y),
                "char_height": 0.8,
                "attachment_point": 5,
                "layer": "ROOM_LABELS",
            },
        )
        text.set_xdata(APP_ID, [(1000, f"label_{entity_id}")])

        # Add area text
        area = new_width * new_length
        area_display = int(area) if area == int(area) else area
        msp.add_mtext(
            f"Area: {area_display} sq ft",
            dxfattribs={
                "insert": (center_x, center_y - 1.5),
                "char_height": 0.4,
                "attachment_point": 5,
                "layer": "ROOM_LABELS",
            },
        ).set_xdata(APP_ID, [(1000, f"label_{entity_id}")])

    doc.saveas(str(path))

    return {
        "success": True,
        "file_path": str(path),
        "entity_id": entity_id,
        "handle": handle,
        "width": new_width,
        "length": new_length,
        "area": new_width * new_length,
        "x": new_x,
        "y": new_y,
        "label": label,
        "message": f"Modified rectangle '{entity_id}' to {new_width} x {new_length} ft at ({new_x}, {new_y})",
    }


def inspect_drawing(drawing_path: Optional[str] = None) -> Dict[str, Any]:
    """Inspect the active drawing and list all entities.

    Args:
        drawing_path: Path to drawing file (uses most recent if not specified)

    Returns:
        Dict with drawing info and list of rooms
    """
    if drawing_path:
        path = Path(drawing_path)
    else:
        path = _get_active_drawing_path()
        if not path:
            return {"error": "No active drawing."}

    if not path.exists():
        return {"error": f"Drawing not found: {path}"}

    doc = _load_drawing(path)
    rooms = _get_all_rooms(doc)

    # Get all entities count
    msp = doc.modelspace()
    entity_counts = {}
    for entity in msp:
        etype = entity.dxftype()
        entity_counts[etype] = entity_counts.get(etype, 0) + 1

    return {
        "success": True,
        "file_path": str(path),
        "drawing_name": path.stem,
        "entity_counts": entity_counts,
        "rooms": rooms,
        "total_rooms": len(rooms),
        "message": f"Drawing '{path.name}' has {len(rooms)} room(s): " +
                   ", ".join([f"{r['id']} ({r['width']}x{r['length']})" for r in rooms]),
    }


def open_in_librecad(drawing_path: Optional[str] = None, wait_seconds: int = 3) -> Dict[str, Any]:
    """Open a drawing in LibreCAD GUI (non-blocking, prevents duplicate instances).

    Args:
        drawing_path: Path to drawing file (uses most recent if not specified)
        wait_seconds: Ignored (kept for compatibility). Launch is non-blocking.

    Returns:
        Dict with result info including whether LibreCAD was already running.
    """
    global _librecad_proc, _librecad_file

    if drawing_path:
        path = Path(drawing_path)
    else:
        path = _get_active_drawing_path()
        if not path:
            return {"error": "No active drawing."}

    if not path.exists():
        return {"error": f"Drawing not found: {path}"}

    file_str = str(path.resolve())

    # Check if we already have a managed LibreCAD process for this file
    if _librecad_proc is not None:
        if _librecad_proc.poll() is None:
            # Process is still running
            # Normalize paths for comparison
            current_file = Path(_librecad_file).resolve() if _librecad_file else None
            requested_file = path.resolve()
            if current_file == requested_file:
                return {
                    "success": True,
                    "file_path": file_str,
                    "pid": _librecad_proc.pid,
                    "already_running": True,
                    "message": f"LibreCAD already running for {path.name} (PID: {_librecad_proc.pid})",
                }
            else:
                return {
                    "error": f"LibreCAD is already open with a different drawing ({Path(_librecad_file).name}). Close it first or specify the same drawing.",
                    "already_running": True,
                    "pid": _librecad_proc.pid,
                    "current_file": Path(_librecad_file).name,
                    "requested_file": path.name,
                }
        else:
            # Process has exited, clear state
            _librecad_proc = None
            _librecad_file = None

    try:
        # Non-blocking launch - do NOT wait
        proc = subprocess.Popen([LIBRECAD_EXE, file_str])
        _librecad_proc = proc
        _librecad_file = file_str
        return {
            "success": True,
            "file_path": file_str,
            "pid": proc.pid,
            "already_running": False,
            "message": f"Launched LibreCAD for {path.name} (PID: {proc.pid}). Window may take a few seconds to appear.",
        }
    except Exception as e:
        return {"error": f"Failed to launch LibreCAD: {e}"}


def verify_drawing(drawing_path: Optional[str] = None) -> Dict[str, Any]:
    """Verify drawing geometry by re-reading the DXF file.

    Args:
        drawing_path: Path to drawing file (uses most recent if not specified)

    Returns:
        Dict with verification results
    """
    if drawing_path:
        path = Path(drawing_path)
    else:
        path = _get_active_drawing_path()
        if not path:
            return {"error": "No active drawing."}

    if not path.exists():
        return {"error": f"Drawing not found: {path}"}

    doc = _load_drawing(path)
    msp = doc.modelspace()

    results = {
        "valid": True,
        "errors": [],
        "file_path": str(path),
        "units": doc.header.get("$INSUNITS", 0),
        "rooms": [],
    }

    # Check units
    if results["units"] != 2:
        results["valid"] = False
        results["errors"].append(f"Units: expected 2 (feet), got {results['units']}")

    rooms = _get_all_rooms(doc)
    results["rooms"] = rooms
    results["room_count"] = len(rooms)

    for room in rooms:
        room_verification = {
            "id": room["id"],
            "width": room["width"],
            "length": room["length"],
            "area": room["area"],
            "label": room["label"],
            "valid": True,
            "errors": [],
        }

        results["rooms"].append(room_verification)

    if results["valid"]:
        results["message"] = f"Drawing verified: {len(rooms)} room(s) with correct geometry"
    else:
        results["message"] = "Drawing verification failed: " + "; ".join(results["errors"])

    return results


# Tool specifications for registry
TOOL_SPECS = [
    {
        "name": "create_drawing",
        "description": "Create a new empty CAD drawing context.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Base name for the drawing file"},
            },
            "required": ["name"],
            "additionalProperties": False,
        },
        "function": create_drawing,
    },
    {
        "name": "add_rectangle",
        "description": "Add a rectangle (room) to the active drawing with a stable entity ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "width": {"type": "number", "description": "Rectangle width in feet"},
                "length": {"type": "number", "description": "Rectangle length in feet"},
                "entity_id": {"type": "string", "description": "Stable identifier for this rectangle (e.g., 'room_1', 'bedroom')"},
                "x": {"type": "number", "description": "X coordinate of lower-left corner (default 0)"},
                "y": {"type": "number", "description": "Y coordinate of lower-left corner (default 0)"},
                "label": {"type": "string", "description": "Optional room label text"},
                "drawing_path": {"type": "string", "description": "Path to drawing file (uses most recent if not specified)"},
            },
            "required": ["width", "length", "entity_id"],
            "additionalProperties": False,
        },
        "function": add_rectangle,
    },
    {
        "name": "modify_rectangle",
        "description": "Modify an existing rectangle in the drawing by its stable entity ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_id": {"type": "string", "description": "Stable identifier of the rectangle to modify"},
                "width": {"type": "number", "description": "New width in feet (optional)"},
                "length": {"type": "number", "description": "New length in feet (optional)"},
                "x": {"type": "number", "description": "New X coordinate of lower-left corner (optional)"},
                "y": {"type": "number", "description": "New Y coordinate of lower-left corner (optional)"},
                "label": {"type": "string", "description": "New room label text (optional)"},
                "drawing_path": {"type": "string", "description": "Path to drawing file (uses most recent if not specified)"},
            },
            "required": ["entity_id"],
            "additionalProperties": False,
        },
        "function": modify_rectangle,
    },
    {
        "name": "inspect_drawing",
        "description": "Inspect the active drawing and list all rooms and entities.",
        "parameters": {
            "type": "object",
            "properties": {
                "drawing_path": {"type": "string", "description": "Path to drawing file (uses most recent if not specified)"},
            },
            "required": [],
            "additionalProperties": False,
        },
        "function": inspect_drawing,
    },
    {
        "name": "open_in_librecad",
        "description": "Open the drawing in LibreCAD GUI for visual inspection (non-blocking, prevents duplicate instances).",
        "parameters": {
            "type": "object",
            "properties": {
                "drawing_path": {"type": "string", "description": "Path to drawing file (uses most recent if not specified)"},
                "wait_seconds": {"type": "integer", "description": "Ignored for compatibility. Launch is non-blocking."},
            },
            "required": [],
            "additionalProperties": False,
        },
        "function": open_in_librecad,
    },
    {
        "name": "verify_drawing",
        "description": "Verify drawing geometry by re-reading the DXF file.",
        "parameters": {
            "type": "object",
            "properties": {
                "drawing_path": {"type": "string", "description": "Path to drawing file (uses most recent if not specified)"},
            },
            "required": [],
            "additionalProperties": False,
        },
        "function": verify_drawing,
    },
]