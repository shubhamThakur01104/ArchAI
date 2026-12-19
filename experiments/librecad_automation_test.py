"""LibreCAD Automation Proof of Concept

Investigates programmatic CAD operations using:
1. Native LibreCAD automation (CLI, scripting)
2. External DXF manipulation with ezdxf (current approach)

This script demonstrates the ezdxf-based approach and its limitations.
"""

import ezdxf
import os
import subprocess
import time
from pathlib import Path


LIBRECAD_EXE = r"G:\Architect\LibreCAD\LibreCAD.exe"
OUTPUT_DIR = Path("output/floorplans")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def open_in_librecad(dxf_path: str, wait_seconds: int = 3) -> subprocess.Popen:
    """Open a DXF file in LibreCAD and return the process handle."""
    proc = subprocess.Popen([LIBRECAD_EXE, str(dxf_path)])
    time.sleep(wait_seconds)
    return proc


def kill_librecad():
    """Kill all LibreCAD processes."""
    subprocess.run(["taskkill", "/F", "/IM", "LibreCAD.exe"],
                   capture_output=True, text=True)


def create_rectangle_dxf(width: float, length: float, label: str, output_path: str) -> ezdxf.Document:
    """Create a rectangle DXF with label and dimensions using ezdxf."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    doc.header["$INSUNITS"] = 2  # Feet

    # Rectangle corners
    p1 = (0, 0)
    p2 = (width, 0)
    p3 = (width, length)
    p4 = (0, length)

    # Draw walls as closed polyline
    msp.add_lwpolyline([p1, p2, p3, p4], close=True, dxfattribs={'layer': 'WALLS', 'color': 7})

    # Room label at center
    center_x = width / 2
    center_y = length / 2
    msp.add_mtext(
        label,
        dxfattribs={
            "insert": (center_x, center_y),
            "char_height": 0.8,
            "attachment_point": 5,
        },
    )

    # Area text
    area = width * length
    area_display = int(area) if area == int(area) else area
    msp.add_mtext(
        f"Area: {area_display} sq ft",
        dxfattribs={
            "insert": (center_x, center_y - 1.5),
            "char_height": 0.4,
            "attachment_point": 5,
        },
    )

    doc.saveas(output_path)
    return doc


def verify_dxf(dxf_path: str, expected_width: float, expected_length: float, expected_label: str) -> dict:
    """Verify DXF geometry by reopening with ezdxf."""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    results = {
        'valid': True,
        'errors': [],
        'width': None,
        'length': None,
        'area': None,
        'label_found': False,
        'area_text_found': False
    }

    # Check units
    units = doc.header.get("$INSUNITS", 0)
    if units != 2:
        results['valid'] = False
        results['errors'].append(f"Units: expected 2 (feet), got {units}")

    # Find rectangle polyline
    for entity in msp.query('LWPOLYLINE'):
        points = list(entity.get_points("xy"))
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        width = max(xs) - min(xs)
        length = max(ys) - min(ys)
        results['width'] = width
        results['length'] = length
        results['area'] = width * length

        if abs(width - expected_width) > 0.001:
            results['valid'] = False
            results['errors'].append(f"Width mismatch: expected {expected_width}, got {width}")
        if abs(length - expected_length) > 0.001:
            results['valid'] = False
            results['errors'].append(f"Length mismatch: expected {expected_length}, got {length}")

    # Check text
    for entity in msp.query('MTEXT'):
        if entity.text == expected_label:
            results['label_found'] = True
        if f"Area: {int(expected_width * expected_length)} sq ft" in entity.text:
            results['area_text_found'] = True

    if not results['label_found']:
        results['valid'] = False
        results['errors'].append(f"Label '{expected_label}' not found")

    return results


def modify_dxf_rectangle(dxf_path: str, new_width: float, new_length: float, new_label: str, output_path: str):
    """Modify an existing DXF by recreating it with new dimensions."""
    # Read original to verify
    orig_results = verify_dxf(dxf_path, 12, 14, "Bedroom")
    print(f"Original verification: {orig_results}")

    # Create new with modified dimensions
    create_rectangle_dxf(new_width, new_length, new_label, output_path)

    # Verify new
    new_results = verify_dxf(output_path, new_width, new_length, new_label)
    print(f"Modified verification: {new_results}")

    return new_results


def main():
    print("=" * 60)
    print("LibreCAD Automation Proof of Concept")
    print("=" * 60)

    # Step 1: Create initial 12x14 ft bedroom
    print("\n[Step 1] Creating 12x14 ft Bedroom DXF...")
    dxf_v1 = OUTPUT_DIR / "bedroom_v1.dxf"
    create_rectangle_dxf(12, 14, "Bedroom", str(dxf_v1))
    print(f"Created: {dxf_v1}")

    # Step 2: Verify geometry
    print("\n[Step 2] Verifying geometry with ezdxf...")
    v1_results = verify_dxf(str(dxf_v1), 12, 14, "Bedroom")
    print(f"Verification: {v1_results}")

    # Step 3: Open in LibreCAD
    print("\n[Step 3] Opening in LibreCAD...")
    proc = open_in_librecad(str(dxf_v1), wait_seconds=5)
    print("LibreCAD launched. Waiting 5 seconds for visual verification...")
    time.sleep(5)
    kill_librecad()

    # Step 4: Modify to 14x16 ft
    print("\n[Step 4] Modifying to 14x16 ft Bedroom...")
    dxf_v2 = OUTPUT_DIR / "bedroom_v2.dxf"
    v2_results = modify_dxf_rectangle(str(dxf_v1), 14, 16, "Bedroom", str(dxf_v2))
    print(f"Modified DXF saved to: {dxf_v2}")

    # Step 5: Open modified in LibreCAD
    print("\n[Step 5] Opening modified DXF in LibreCAD...")
    proc = open_in_librecad(str(dxf_v2), wait_seconds=5)
    print("LibreCAD launched. Waiting 5 seconds for visual verification...")
    time.sleep(5)
    kill_librecad()

    # Step 6: Independent verification
    print("\n[Step 6] Final independent verification...")
    final_results = verify_dxf(str(dxf_v2), 14, 16, "Bedroom")
    print(f"Final verification: {final_results}")

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Original: 12x14 ft Bedroom -> {dxf_v1}")
    print(f"Modified: 14x16 ft Bedroom -> {dxf_v2}")
    print(f"All verifications passed: {final_results['valid']}")
    print("\nCAPABILITIES DEMONSTRATED:")
    print("✓ Programmatic DXF creation with ezdxf")
    print("✓ Geometry verification by reopening DXF")
    print("✓ DXF modification (via recreation)")
    print("✓ Opening DXF files in LibreCAD GUI")
    print("\nLIMITATIONS:")
    print("✗ No native LibreCAD CLI automation API")
    print("✗ No LibreCAD scripting interface (Python/JS/Lua)")
    print("✗ No headless/batch mode for drawing operations")
    print("✗ Modification requires full DXF recreation (not in-place editing)")
    print("✗ LibreCAD only used as viewer, not as execution engine")
    print("✗ No real-time sync between Python and LibreCAD")
    print("=" * 60)


if __name__ == "__main__":
    main()