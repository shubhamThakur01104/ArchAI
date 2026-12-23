"""Independent CP-SAT room-packing feasibility check for the exact saved 1BHK benchmark.

This test uses the LayoutSolver directly with incremental constraint stages to identify
exactly which constraints make the 1BHK benchmark infeasible.
"""

import sys
import os

# Ensure we can import from the project root
sys.path.insert(0, r'G:\Architect\ArchAI')

from archai.layout.solver import LayoutSolver


def run_stage(name, solver, rooms, required_adjacencies, forbidden_adjacencies,
              entrance_room_id=None, entrance_boundary=None, opening_width_ft=3.0):
    """Run a single constraint stage and report results."""
    print(f"\n{'='*60}")
    print(f"STAGE: {name}")
    print(f"{'='*60}")
    print(f"Rooms: {len(rooms)}")
    print(f"Required adjacencies: {len(required_adjacencies)}")
    print(f"Forbidden adjacencies: {len(forbidden_adjacencies)}")
    if entrance_room_id:
        print(f"Entrance: {entrance_room_id} @ {entrance_boundary}")

    result = solver.solve_with_adjacencies(
        30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
        entrance_room_id=entrance_room_id, entrance_boundary=entrance_boundary,
        opening_width_ft=opening_width_ft, auto_corridor=False
    )

    print(f"Status: {result['status']}")
    print(f"Solve time: {result.get('solve_time', 'N/A'):.2f}s")

    if result['rooms']:
        print(f"Placed rooms: {len(result['rooms'])}")
        for r in result['rooms']:
            print(f"  {r['id']}: x={r['x']:.2f}, z={r['z']:.2f}, w={r['width']:.1f}, l={r['length']:.1f}")
        print(f"Adjacency validation: {result.get('adjacency_validation', {}).get('passed', 'N/A')}")
        if not result.get('adjacency_validation', {}).get('passed', True):
            print(f"  Errors: {result['adjacency_validation'].get('errors', [])}")
    else:
        print("No rooms placed")
        if result.get('validation', {}).get('errors'):
            print(f"  Validation errors: {result['validation']['errors'][:3]}")
        if result.get('candidate_results'):
            for cr in result.get('candidate_results', [])[:5]:
                print(f"  Candidate {cr.get('candidate_name', 'unknown')}: cp_sat={cr.get('cp_sat_status')}, passed={cr.get('overall_passed')}")
                if cr.get('adjacency_errors'):
                    print(f"    Adjacency errors: {cr['adjacency_errors'][:2]}")

    return result


def main():
    solver = LayoutSolver(max_time_seconds=30.0)

    # Exact 1BHK benchmark rooms from PROGRESS.md
    rooms = [
        {"id": "living", "type": "living_room", "width": 15.0, "length": 16.0},
        {"id": "bedroom", "type": "bedroom", "width": 9.0, "length": 11.5},
        {"id": "kitchen", "type": "kitchen", "width": 9.0, "length": 9.0},
        {"id": "dining", "type": "dining_room", "width": 8.0, "length": 9.0},
        {"id": "veranda", "type": "veranda", "width": 15.0, "length": 5.0},
        {"id": "pooja", "type": "pooja", "width": 6.0, "length": 6.0},
        {"id": "store", "type": "store", "width": 6.0, "length": 5.0},
        {"id": "bathroom", "type": "bathroom", "width": 7.0, "length": 5.0,
         "bathroom_role": "attached", "assigned_to": "bedroom"},
    ]

    # Setbacks: North: 3, South: 3, East: 6, West: 0
    # Entrance: veranda (west-facing, so entrance_boundary='west')

    # STAGE 1: Basic packing (no adjacencies, no entrance)
    print("=" * 60)
    print("1BHK PACKING FEASIBILITY CHECK")
    print("Plot: 30x40 ft, West-facing, Setbacks N:3 S:3 E:6 W:0")
    print("Entrance: veranda @ west")
    print("=" * 60)

    run_stage("Basic packing (no constraints)", solver, rooms, [], [])

    # STAGE 2: Add required adjacencies (architectural defaults)
    required_adjacencies = [
        {"source": "living", "target": "kitchen"},      # Living-kitchen connection
        {"source": "living", "target": "bedroom"},      # Living-bedroom connection
        {"source": "bedroom", "target": "bathroom"},    # Ensuite connection
        {"source": "living", "target": "dining"},       # Living-dining connection
        {"source": "veranda", "target": "living"},      # Veranda-living (entrance)
    ]

    # Kitchen separation from bathroom/toilet (ARC-013)
    forbidden_adjacencies = [
        {"source": "kitchen", "target": "bathroom"},
        {"source": "kitchen", "target": "pooja"},       # Pooja/temple separation
    ]

    run_stage("Required + forbidden adjacencies", solver, rooms, required_adjacencies, forbidden_adjacencies)

    # STAGE 3: Add entrance constraint
    run_stage("With entrance (veranda @ west)", solver, rooms, required_adjacencies, forbidden_adjacencies,
              entrance_room_id="veranda", entrance_boundary="west")

    # STAGE 4: Add setbacks (allowed_bounds)
    # Test with setbacks
    setbacks = {'north': 3, 'south': 3, 'east': 6, 'west': 0}
    # We can't easily test setbacks via solve_with_adjacencies without modifying it,
    # but we can check the buildable area
    allowed_bounds = (0, 3, 30-6, 40-3)  # (west, south, width-east, length-north) = (0, 3, 24, 37)
    print(f"\n{'='*60}")
    print(f"Buildable envelope with setbacks: x=[0,24], z=[3,37] = 24x34 = 816 sq ft")
    print(f"Total room area: {sum(r['width']*r['length'] for r in rooms):.1f} sq ft")
    print(f"{'='*60}")

    # Test with allowed_bounds by creating a custom solve
    # This requires calling the internal method with allowed_bounds
    # For now just report the math

    print("\nSUMMARY:")
    print("-" * 60)
    print("If STAGE 1 fails: Basic packing impossible (INFEASIBLE)")
    print("If STAGE 2 fails: Required/forbidden adjacencies conflict")
    print("If STAGE 3 fails: Entrance constraint breaks layout")
    print("If all pass: Layout is feasible with all constraints")
    print("If any stage shows INFEASIBLE vs UNKNOWN/timeout, report that distinction")


if __name__ == "__main__":
    main()