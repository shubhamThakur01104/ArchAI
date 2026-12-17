"""Automated tests for ArchAI tools and agent integration.

Run with: python -m pytest test_agent.py -v
Or: python test_agent.py
"""

import os
import sys
import json
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from tools.registry import registry, ToolRegistry
from tools.dxf_generator import calculate_area, create_room_dxf, TOOL_SPECS


def test_calculate_area():
    """Test calculate_area function."""
    print("Testing calculate_area...")

    # Valid inputs
    result = calculate_area(12, 14)
    assert result["area"] == 168
    assert result["unit"] == "sq ft"
    assert result["width"] == 12
    assert result["length"] == 14
    print("  ✓ 12 x 14 = 168 sq ft")

    # Float inputs
    result = calculate_area(10.5, 15.5)
    assert result["area"] == 162.75
    print("  ✓ 10.5 x 15.5 = 162.75 sq ft")

    # Invalid: negative
    try:
        calculate_area(-5, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "positive" in str(e).lower()
        print("  ✓ Rejects negative width")

    # Invalid: zero
    try:
        calculate_area(0, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "positive" in str(e).lower()
        print("  ✓ Rejects zero width")

    # Invalid: non-finite
    try:
        calculate_area(float('inf'), 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "finite" in str(e).lower()
        print("  ✓ Rejects infinite width")

    print("calculate_area tests PASSED\n")


def test_create_room_dxf():
    """Test create_room_dxf function."""
    print("Testing create_room_dxf...")

    # Ensure output dir exists
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    # Valid inputs
    result = create_room_dxf("Bedroom", 12, 14)
    assert result["success"] is True
    assert result["room_name"] == "Bedroom"
    assert result["width_ft"] == 12
    assert result["length_ft"] == 14
    assert result["area_sq_ft"] == 168
    assert Path(result["file_path"]).exists()
    print(f"  ✓ Created Bedroom 12x14 at {result['file_path']}")

    # Verify DXF geometry by reopening
    import ezdxf
    doc = ezdxf.readfile(result["file_path"])
    msp = doc.modelspace()

    # Check units
    assert doc.header.get("$INSUNITS") == 2

    # Check polyline
    polylines = [e for e in msp if e.dxftype() == "LWPOLYLINE"]
    assert len(polylines) == 1
    points = list(polylines[0].get_points("xy"))
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    assert abs(max(xs) - min(xs) - 12) < 0.001
    assert abs(max(ys) - min(ys) - 14) < 0.001
    assert polylines[0].closed
    print("  ✓ DXF geometry verified: 12 x 14 ft")

    # Check dimensions
    dims = [e for e in msp if e.dxftype() == "DIMENSION"]
    assert len(dims) >= 2
    print("  ✓ Dimensions present")

    # Check text
    texts = [e for e in msp if e.dxftype() in ("TEXT", "MTEXT")]
    text_contents = [e.text if e.dxftype() == "MTEXT" else e.dxf.text for e in texts]
    assert "Bedroom" in text_contents
    assert "Area: 168 sq ft" in text_contents
    print("  ✓ Room name and area text present")

    # Invalid: negative dimensions
    try:
        create_room_dxf("Test", -5, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "positive" in str(e).lower()
        print("  ✓ Rejects negative dimensions")

    # Invalid: zero
    try:
        create_room_dxf("Test", 0, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "positive" in str(e).lower()
        print("  ✓ Rejects zero dimensions")

    # Invalid: empty name
    try:
        create_room_dxf("", 10, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "non-empty" in str(e).lower() or "empty" in str(e).lower()
        print("  ✓ Rejects empty name")

    # Invalid: too large
    try:
        create_room_dxf("Test", 20000, 10)
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "large" in str(e).lower() or "unreasonably" in str(e).lower()
        print("  ✓ Rejects unreasonably large dimensions")

    print("create_room_dxf tests PASSED\n")


def test_registry_validation():
    """Test tool registry validation."""
    print("Testing tool registry validation...")

    # Create fresh registry for isolation
    test_registry = ToolRegistry()

    # Register test tool
    def dummy_tool(width: float, length: float) -> dict:
        return {"width": width, "length": length}

    test_registry.register(
        name="dummy",
        description="Test tool",
        parameters={
            "type": "object",
            "properties": {
                "width": {"type": "number"},
                "length": {"type": "number"},
            },
            "required": ["width", "length"],
            "additionalProperties": False,
        },
        function=dummy_tool,
    )

    # Valid args
    validated = test_registry.validate_args("dummy", {"width": 10, "length": 20})
    assert validated["width"] == 10
    assert validated["length"] == 20
    print("  ✓ Validates correct args")

    # Missing required
    try:
        test_registry.validate_args("dummy", {"width": 10})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "missing" in str(e).lower()
        print("  ✓ Rejects missing required arg")

    # Unexpected arg
    try:
        test_registry.validate_args("dummy", {"width": 10, "length": 20, "extra": 5})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "unexpected" in str(e).lower()
        print("  ✓ Rejects unexpected arg")

    # Invalid: negative
    try:
        test_registry.validate_args("dummy", {"width": -5, "length": 10})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "positive" in str(e).lower()
        print("  ✓ Rejects negative number")

    # Invalid: non-finite
    try:
        test_registry.validate_args("dummy", {"width": float('nan'), "length": 10})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "finite" in str(e).lower()
        print("  ✓ Rejects NaN")

    # Invalid: string for number
    try:
        test_registry.validate_args("dummy", {"width": "ten", "length": 10})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "number" in str(e).lower()
        print("  ✓ Rejects string for number")

    # Invalid: boolean for number
    try:
        test_registry.validate_args("dummy", {"width": True, "length": 10})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "boolean" in str(e).lower()
        print("  ✓ Rejects boolean for number")

    # String validation
    test_registry.register(
        name="string_tool",
        description="Test string tool",
        parameters={
            "type": "object",
            "properties": {
                "name": {"type": "string"},
            },
            "required": ["name"],
            "additionalProperties": False,
        },
        function=lambda name: {"name": name},
    )

    # Valid string
    validated = test_registry.validate_args("string_tool", {"name": "  Kitchen  "})
    assert validated["name"] == "Kitchen"
    print("  ✓ Strips whitespace from string")

    # Empty string
    try:
        test_registry.validate_args("string_tool", {"name": "   "})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "empty" in str(e).lower()
        print("  ✓ Rejects empty string")

    # Too long string
    try:
        test_registry.validate_args("string_tool", {"name": "x" * 101})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "long" in str(e).lower() or "100" in str(e)
        print("  ✓ Rejects too long string")

    print("Registry validation tests PASSED\n")


def test_tool_specs():
    """Test that TOOL_SPECS are correctly defined."""
    print("Testing TOOL_SPECS definitions...")

    assert len(TOOL_SPECS) == 2

    # calculate_area spec
    calc_spec = next(s for s in TOOL_SPECS if s["name"] == "calculate_area")
    assert calc_spec["function"] == calculate_area
    assert "width" in calc_spec["parameters"]["properties"]
    assert "length" in calc_spec["parameters"]["properties"]
    assert calc_spec["parameters"]["required"] == ["width", "length"]
    print("  ✓ calculate_area spec correct")

    # create_room_dxf spec
    create_spec = next(s for s in TOOL_SPECS if s["name"] == "create_room_dxf")
    assert create_spec["function"] == create_room_dxf
    assert "name" in create_spec["parameters"]["properties"]
    assert "width" in create_spec["parameters"]["properties"]
    assert "length" in create_spec["parameters"]["properties"]
    assert create_spec["parameters"]["required"] == ["name", "width", "length"]
    print("  ✓ create_room_dxf spec correct")

    print("TOOL_SPECS tests PASSED\n")


def test_registry_execution():
    """Test registry.execute with actual tools."""
    print("Testing registry execution...")

    # Register actual tools
    for spec in TOOL_SPECS:
        registry.register(
            name=spec["name"],
            description=spec["description"],
            parameters=spec["parameters"],
            function=spec["function"],
        )

    # Execute calculate_area
    result = registry.execute("calculate_area", {"width": 20, "length": 30})
    assert result["area"] == 600
    assert result["unit"] == "sq ft"
    print("  ✓ Registry executes calculate_area")

    # Execute create_room_dxf
    result = registry.execute("create_room_dxf", {"name": "TestRoom", "width": 8, "length": 6})
    assert result["success"] is True
    assert result["area_sq_ft"] == 48
    assert Path(result["file_path"]).exists()
    print(f"  ✓ Registry executes create_room_dxf -> {result['file_path']}")

    # Invalid tool
    try:
        registry.execute("nonexistent", {})
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "unknown" in str(e).lower()
        print("  ✓ Rejects unknown tool")

    print("Registry execution tests PASSED\n")


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("ArchAI Tool & Agent Tests")
    print("=" * 60)
    print()

    test_calculate_area()
    test_create_room_dxf()
    test_registry_validation()
    test_tool_specs()
    test_registry_execution()

    print("=" * 60)
    print("ALL TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
