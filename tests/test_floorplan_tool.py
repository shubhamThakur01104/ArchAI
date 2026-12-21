"""Tests for the generate_floorplan tool.

Covers:
- Valid four-room layout
- Missing dimensions
- Negative and zero dimensions
- Duplicate room identifiers
- Impossible layout
- Solver timeout handling
- Output filename collision prevention
- Existing tool functionality
"""

import os
import sys
import json
import time
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools.floorplan_generator import generate_floorplan
from tools.registry import registry
from archai.layout.solver import solve_layout
from archai.layout.validator import validate_layout, validate_room_dimensions, validate_bounds, validate_no_overlaps


# ---------- Valid layout tests ----------

def test_valid_four_room_layout():
    """Valid four-room layout should succeed."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
        ],
    )

    assert result["success"] is True, f"Unexpected error: {result.get('error')}"
    assert result["status"] == "solved"
    assert len(result["rooms"]) == 4

    # Verify total area: 168 + 224 + 100 + 48 = 540 sq ft
    assert result["total_room_area_sq_ft"] == 540.0
    # Verify allocated plot percentage: 540 / 1200 * 100 = 45%
    assert abs(result["allocated_plot_percentage"] - 45.0) < 0.1

    # Verify output files exist
    assert "json_path" in result["output_files"]
    assert "dxf_path" in result["output_files"]
    assert os.path.exists(result["output_files"]["json_path"])
    assert os.path.exists(result["output_files"]["dxf_path"])

    # Verify JSON structure
    with open(result["output_files"]["json_path"]) as f:
        data = json.load(f)
    assert data["plot"]["width"] == 30.0
    assert data["plot"]["length"] == 40.0
    assert len(data["rooms"]) == 4


def test_valid_single_room_layout():
    """Single room layout should succeed."""
    result = generate_floorplan(
        plot_width=20.0,
        plot_length=16.0,  # 14 ft clear plus two 0.75 ft walls
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        ],
    )

    assert result["success"] is True
    assert result["status"] == "solved"
    assert len(result["rooms"]) == 1
    assert result["rooms"][0]["id"] == "bedroom"


def test_valid_room_dimension_preservation():
    """Solver must preserve exact room dimensions as specified."""
    result = generate_floorplan(
        plot_width=50.0,
        plot_length=50.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.5, "length": 14.5},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "living", "type": "living_room", "width": 14.0, "length": 16.0},
        ],
    )

    assert result["success"] is True

    # Verify exact dimension preservation
    placed = {r["id"]: r for r in result["rooms"]}
    assert abs(placed["bedroom"]["width"] - 12.5) < 0.01
    assert abs(placed["bedroom"]["length"] - 14.5) < 0.01
    assert abs(placed["kitchen"]["width"] - 10.0) < 0.01
    assert abs(placed["kitchen"]["length"] - 10.0) < 0.01

    # Verify coordinate presence
    for room in result["rooms"]:
        assert "x" in room, "Room missing x coordinate"
        assert "z" in room, "Room missing z coordinate"


# ---------- Missing dimensions tests ----------

def test_missing_plot_width():
    """Missing plot_width should return validation error."""
    # Simulate by calling with None
    result = generate_floorplan(
        plot_width=None,  # type: ignore
        plot_length=40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0}],
    )

    assert result["success"] is False
    assert result["status"] == "error"


def test_missing_room_dimensions():
    """Missing room dimensions should return validation error."""
    # Missing width
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "length": 14.0}],  # Missing width
    )

    assert result["success"] is False
    assert "missing required field" in result["error"].lower() or "width" in result["error"].lower()


def test_missing_room_type():
    """Missing room type should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"id": "bedroom", "width": 12.0, "length": 14.0}],  # Missing type
    )

    assert result["success"] is False


def test_missing_room_id():
    """Missing room id should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"type": "bedroom", "width": 12.0, "length": 14.0}],  # Missing id
    )

    assert result["success"] is False


def test_empty_rooms_list():
    """Empty rooms list should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[],
    )

    assert result["success"] is False
    assert "at least one room" in result["error"].lower()


# ---------- Negative and zero dimensions tests ----------

def test_negative_width():
    """Negative width should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "width": -12.0, "length": 14.0}],
    )

    assert result["success"] is False
    assert "positive" in result["error"].lower() or "negative" in result["error"].lower()


def test_zero_width():
    """Zero width should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "width": 0.0, "length": 14.0}],
    )

    assert result["success"] is False
    assert "positive" in result["error"].lower() or "zero" in result["error"].lower()


def test_negative_plot_length():
    """Negative plot length should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=-40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0}],
    )

    assert result["success"] is False


def test_nan_dimension():
    """NaN dimension should return validation error."""
    import math
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[{"id": "bedroom", "type": "bedroom", "width": math.nan, "length": 14.0}],
    )

    assert result["success"] is False
    assert "finite" in result["error"].lower()


# ---------- Duplicate room identifiers tests ----------

def test_duplicate_room_ids():
    """Duplicate room identifiers should return validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "bedroom", "type": "kitchen", "width": 10.0, "length": 10.0},  # Duplicate id
        ],
    )

    assert result["success"] is False
    assert "duplicate" in result["error"].lower()


# ---------- Impossible layout tests ----------

def test_impossible_layout_exceeds_plot():
    """Rooms larger than plot should return infeasibility error."""
    result = generate_floorplan(
        plot_width=20.0,
        plot_length=20.0,
        rooms=[
            {"id": "too_big", "type": "bedroom", "width": 25.0, "length": 25.0},
        ],
    )

    assert result["success"] is False
    # Room larger than plot
    assert "exceed" in result["error"].lower() or "infeasible" in result["status"].lower()


def test_impossible_layout_total_area_exceeds():
    """Total room area exceeding plot area should fail."""
    result = generate_floorplan(
        plot_width=10.0,
        plot_length=10.0,
        rooms=[
            {"id": "big1", "type": "bedroom", "width": 10.0, "length": 10.0},
            {"id": "big2", "type": "kitchen", "width": 10.0, "length": 10.0},
        ],
    )

    assert result["success"] is False
    assert result["status"] in ["infeasible", "error"]


def test_impossible_layout_cannot_tile():
    """Rooms that cannot tile the plot should fail."""
    # Two 20x30 rooms cannot both fit inside a 30x40 plot without overlap
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "a", "type": "bedroom", "width": 20.0, "length": 30.0},
            {"id": "b", "type": "kitchen", "width": 20.0, "length": 30.0},
        ],
    )

    assert result["success"] is False


# ---------- Solver timeout handling ----------

def test_solver_timeout_handling():
    """Solver timeout should be distinguishable from infeasible layouts."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "big1", "type": "bedroom", "width": 25.0, "length": 35.0},
            {"id": "big2", "type": "kitchen", "width": 25.0, "length": 35.0},
        ],
    )

    # Should fail (infeasible or timeout)
    assert result["success"] is False
    assert "solve_time_seconds" in result


# ---------- Output filename collision prevention ----------

def test_output_filename_collision_prevention(tmp_path):
    """Multiple calls should generate unique filenames."""
    output_dir = Path("output")

    # First call
    result1 = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        ],
    )

    # Second call with same dimensions
    result2 = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
        ],
    )

    # Filenames should be different
    json1 = result1["output_files"]["json_path"]
    json2 = result2["output_files"]["json_path"]

    assert json1 != json2, "Filenames should be unique"


# ---------- Existing tool functionality preservation ----------

def test_calculate_area_function():
    """calculate_area function should still work."""
    # Import the function directly
    from tools.dxf_generator import calculate_area

    result = calculate_area(12.0, 14.0)

    assert result["area"] == 168.0
    assert result["unit"] == "sq ft"
    assert result["width"] == 12.0
    assert result["length"] == 14.0


def test_create_room_dxf_function():
    """create_room_dxf function should still work."""
    from tools.dxf_generator import create_room_dxf

    result = create_room_dxf("TestRoom", 12.0, 14.0)

    assert result["success"] is True
    assert result["room_name"] == "TestRoom"
    assert result["width_ft"] == 12.0
    assert result["length_ft"] == 14.0
    assert result["area_sq_ft"] == 168.0
    assert os.path.exists(result["file_path"])


def test_registry_contains_generate_floorplan():
    """generate_floorplan should be registered in the tool registry."""
    spec = registry.get("generate_floorplan")
    assert spec is not None
    assert spec.name == "generate_floorplan"


# ---------- Comprehensive end-to-end test ----------

def test_four_room_layout_comprehensive():
    """Comprehensive test for four-room layout with full validation."""
    rooms = [
        {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
        {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
        {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
    ]

    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=rooms,
    )

    assert result["success"] is True, f"Failed: {result.get('error')}"

    # Verify rooms
    assert len(result["rooms"]) == 4

    # Verify independent validation
    validation = result["validation"]
    assert validation["overall_valid"] is True
    assert validation["geometry"]["valid"] is True
    assert validation["dimensions"]["valid"] is True
    assert validation["bounds"]["valid"] is True
    assert validation["overlaps"]["valid"] is True

    # Verify DXF export validity
    dxf_path = result["output_files"]["dxf_path"]
    assert dxf_path is not None
    from archai.layout.dxf_export import verify_dxf_geometry
    dxf_verify = verify_dxf_geometry(dxf_path, result["rooms"])
    assert dxf_verify["valid"], f"DXF verification failed: {dxf_verify['errors']}"


def test_tool_registration_and_invocation():
    """Test that the tool can be invoked via the registry."""
    # Register generate_floorplan should already be done in agent.py
    from tools.registry import registry

    spec = registry.get("generate_floorplan")
    assert spec is not None

    # Execute via registry
    args = {
        "plot_width": 30.0,
        "plot_length": 40.0,
        "rooms": [
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        ],
    }

    result = registry.execute("generate_floorplan", args)
    assert result["success"] is True
    assert "rooms" in result
    assert len(result["rooms"]) == 1


def test_solve_time_seconds_reported():
    """Solver execution time should be reported."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        ],
    )

    assert "solve_time_seconds" in result
    assert result["solve_time_seconds"] >= 0


# ---------- Adjacency constraint tests (Phase 3.2) ----------

def test_valid_required_adjacency_tool_args():
    """Tool accepts valid required_adjacencies and returns solved layout."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
        ],
        required_adjacencies=[
            {"source": "kitchen", "target": "living_room"},
        ],
    )

    assert result["success"] is True, f"Failed: {result.get('error')}"
    assert result["status"] == "solved"
    assert "adjacency_validation" in result
    assert result["adjacency_validation"]["passed"] is True


def test_valid_forbidden_adjacency_tool_args():
    """Tool accepts valid forbidden_adjacencies and returns solved layout."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
        ],
        forbidden_adjacencies=[
            {"source": "kitchen", "target": "bathroom"},
        ],
    )

    assert result["success"] is True, f"Failed: {result.get('error')}"
    assert result["status"] == "solved"
    assert "adjacency_validation" in result
    assert result["adjacency_validation"]["passed"] is True


def test_request_without_adjacency_constraints():
    """Requests without adjacency constraints still work (backward compatibility)."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
        ],
    )

    assert result["success"] is True, f"Failed: {result.get('error')}"
    assert result["status"] == "solved"
    assert "adjacency_validation" in result
    assert result["adjacency_validation"]["passed"] is True


def test_unknown_room_id_in_required_adjacency():
    """Unknown room ID in required_adjacencies returns validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
        ],
        required_adjacencies=[
            {"source": "unknown_room", "target": "kitchen"},
        ],
    )

    assert result["success"] is False
    assert result["status"] == "validation_failed"
    assert any("Unknown room ID" in e and "source" in e for e in result["validation"]["errors"])


def test_unknown_room_id_in_forbidden_adjacency():
    """Unknown room ID in forbidden_adjacencies returns validation error."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
        ],
        forbidden_adjacencies=[
            {"source": "kitchen", "target": "unknown_room"},
        ],
    )

    assert result["success"] is False
    assert result["status"] == "validation_failed"
    assert any("Unknown room ID" in e and "target" in e for e in result["validation"]["errors"])


def test_contradictory_relationships_rejected():
    """Contradictory required and forbidden adjacencies are rejected."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
        ],
        required_adjacencies=[
            {"source": "kitchen", "target": "living_room"},
        ],
        forbidden_adjacencies=[
            {"source": "kitchen", "target": "living_room"},
        ],
    )

    assert result["success"] is False
    assert result["status"] == "validation_failed"
    assert any("Contradictory" in e for e in result["validation"]["errors"])


def test_ambiguous_room_reference_validation():
    """Self-referential adjacency is rejected at tool level."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
        ],
        required_adjacencies=[
            {"source": "kitchen", "target": "kitchen"},
        ],
    )

    assert result["success"] is False
    assert result["status"] == "validation_failed"
    assert any("Self-referential" in e for e in result["validation"]["errors"])


def test_impossible_hard_constraints_reported():
    """Impossible hard constraints (rooms too large to fit with adjacency) are reported."""
    result = generate_floorplan(
        plot_width=20.0,
        plot_length=20.0,
        rooms=[
            {"id": "room1", "type": "bedroom", "width": 15.0, "length": 18.0},
            {"id": "room2", "type": "living_room", "width": 15.0, "length": 18.0},
        ],
        required_adjacencies=[
            {"source": "room1", "target": "room2"},
        ],
    )

    assert result["success"] is False
    assert result["status"] in ["infeasible", "error", "timeout"]


def test_adjacency_results_in_json_output():
    """Adjacency validation results are included in JSON export."""
    result = generate_floorplan(
        plot_width=30.0,
        plot_length=40.0,
        rooms=[
            {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
            {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
            {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
        ],
        required_adjacencies=[
            {"source": "kitchen", "target": "living_room"},
        ],
        forbidden_adjacencies=[
            {"source": "kitchen", "target": "bathroom"},
        ],
    )

    assert result["success"] is True

    # Check JSON file includes adjacency_validation
    json_path = result["output_files"]["json_path"]
    with open(json_path) as f:
        data = json.load(f)

    assert "adjacency_validation" in data
    assert data["adjacency_validation"]["passed"] is True


def test_existing_tools_remain_functional():
    """Existing tools (calculate_area, create_room_dxf) remain functional."""
    from tools.dxf_generator import calculate_area, create_room_dxf
    from tools.registry import registry

    # Test calculate_area
    area_result = calculate_area(12.0, 14.0)
    assert area_result["area"] == 168.0

    # Test create_room_dxf
    dxf_result = create_room_dxf("TestRoom", 12.0, 14.0)
    assert dxf_result["success"] is True

    # Test generate_floorplan via registry
    spec = registry.get("generate_floorplan")
    assert spec is not None

    tool_result = registry.execute("generate_floorplan", {
        "plot_width": 20.0,
        "plot_length": 20.0,
        "rooms": [{"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0}],
    })
    assert tool_result["success"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])