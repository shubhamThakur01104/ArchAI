#!/usr/bin/env python
"""Proof of Concept: Multi-room layout generation using HomeAi geometry solver.

Experiment:
- Plot: 30 x 40 feet
- Rooms: Bedroom 12x14, Living Room 14x16, Kitchen 10x10, Bathroom 6x8
- Hard constraints: exact dimensions, no overlap, all inside plot

Outputs:
- output/layout_result.json
- output/validation_result.json
- output/layout.dxf
"""

import json
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from archai.layout.solver import solve_layout
from archai.layout.validator import (
    validate_layout,
    validate_room_dimensions,
    validate_bounds,
    validate_no_overlaps
)
from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry


def run_poc():
    """Run the POC layout experiment."""

    # Experiment specification
    plot_width = 30.0
    plot_length = 40.0

    rooms = [
        {'id': 'bedroom', 'type': 'bedroom', 'width': 12.0, 'length': 14.0},
        {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 16.0},
        {'id': 'kitchen', 'type': 'kitchen', 'width': 10.0, 'length': 10.0},
        {'id': 'bathroom', 'type': 'bathroom', 'width': 6.0, 'length': 8.0},
    ]

    print("=" * 60)
    print("ArchAI POC Layout Experiment")
    print("=" * 60)
    print(f"Plot: {plot_width} x {plot_length} ft")
    print(f"Rooms: {len(rooms)}")
    for r in rooms:
        print(f"  - {r['id']}: {r['width']}x{r['length']} ft ({r['type']})")
    print()

    # Solve
    print("Running CP-SAT solver...")
    result = solve_layout(
        plot_width=plot_width,
        plot_length=plot_length,
        rooms=rooms,
        max_workers=1,
        max_time_seconds=10.0
    )

    print(f"Status: {result['status']}")
    print(f"Solve time: {result['solve_time']:.2f}s")
    print()

    if result['status'] != 'solved':
        print("ERROR: Solver failed to place rooms")
        print(f"Validation: {result.get('validation', {})}")
        return False

    # Display placed rooms
    print("Placed rooms:")
    for room in result['rooms']:
        print(f"  {room['id']}: ({room['x']:.2f}, {room['z']:.2f}) {room['width']:.2f}x{room['length']:.2f}")
    print()

    # Independent validation
    print("Running independent validation...")

    val_result = validate_layout(plot_width, plot_length, result['rooms'])
    dim_result = validate_room_dimensions(result['rooms'], rooms)
    bounds_result = validate_bounds(plot_width, plot_length, result['rooms'])
    overlap_result = validate_no_overlaps(result['rooms'])

    all_valid = all(r['valid'] for r in [val_result, dim_result, bounds_result, overlap_result])

    print(f"  Geometry validation: {'PASS' if val_result['valid'] else 'FAIL'}")
    if not val_result['valid']:
        for e in val_result['errors']:
            print(f"    - {e}")

    print(f"  Dimension check: {'PASS' if dim_result['valid'] else 'FAIL'}")
    if not dim_result['valid']:
        for e in dim_result['errors']:
            print(f"    - {e}")

    print(f"  Bounds check: {'PASS' if bounds_result['valid'] else 'FAIL'}")
    if not bounds_result['valid']:
        for e in bounds_result['errors']:
            print(f"    - {e}")

    print(f"  Overlap check: {'PASS' if overlap_result['valid'] else 'FAIL'}")
    if not overlap_result['valid']:
        for e in overlap_result['errors']:
            print(f"    - {e}")

    print()

    if not all_valid:
        print("VALIDATION FAILED")
        return False

    print("ALL VALIDATIONS PASSED")
    print()

    # Export DXF
    print("Exporting DXF...")
    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output')
    dxf_path = os.path.join(output_dir, 'layout.dxf')

    success = export_layout_dxf(plot_width, plot_length, result['rooms'], dxf_path)
    if success:
        print(f"DXF saved to: {dxf_path}")

        # Verify DXF
        dxf_val = verify_dxf_geometry(dxf_path, result['rooms'])
        print(f"DXF verification: {'PASS' if dxf_val['valid'] else 'FAIL'}")
    else:
        print("DXF export failed")
        return False

    # Save results
    layout_result = {
        'plot': {'width': plot_width, 'length': plot_length},
        'rooms': result['rooms'],
        'status': result['status'],
        'solve_time': result['solve_time'],
        'homeai_validation': result.get('validation', {})
    }

    layout_path = os.path.join(output_dir, 'layout_result.json')
    with open(layout_path, 'w') as f:
        json.dump(layout_result, f, indent=2)
    print(f"Layout result saved to: {layout_path}")

    validation_result = {
        'geometry': val_result,
        'dimensions': dim_result,
        'bounds': bounds_result,
        'overlaps': overlap_result,
        'dxf': dxf_val if 'dxf_val' in locals() else {'valid': False, 'errors': ['DXF not generated']},
        'overall_valid': all_valid
    }

    val_path = os.path.join(output_dir, 'validation_result.json')
    with open(val_path, 'w') as f:
        json.dump(validation_result, f, indent=2)
    print(f"Validation result saved to: {val_path}")

    return True


if __name__ == '__main__':
    success = run_poc()
    sys.exit(0 if success else 1)