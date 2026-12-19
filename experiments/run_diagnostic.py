#!/usr/bin/env python3
"""Diagnostic Stage 3.3 - Entrance Correction Verification

Runs CASE A and CASE B benchmarks with full detailed output.
"""

import json
import sys
import os

# Add project root to path
sys.path.insert(0, r'G:\Architect\ArchAI')

from tools.floorplan_generator import generate_floorplan


def run_case(name, plot_width, plot_length, rooms, required_adjacencies, forbidden_adjacencies,
             entrance_room_id, entrance_boundary, opening_width_ft, conceptual_design_mode,
             front_setback=None, rear_setback=None, left_setback=None, right_setback=None):
    """Run a single test case and return detailed results."""

    print(f"\n{'='*80}")
    print(f"RUNNING {name}")
    print(f"{'='*80}")

    # Build input JSON
    input_data = {
        "plot_width": plot_width,
        "plot_length": plot_length,
        "rooms": rooms,
        "required_adjacencies": required_adjacencies,
        "forbidden_adjacencies": forbidden_adjacencies,
        "entrance_room_id": entrance_room_id,
        "entrance_boundary": entrance_boundary,
        "opening_width_ft": opening_width_ft,
        "conceptual_design_mode": conceptual_design_mode,
    }

    if front_setback is not None:
        input_data["front_setback"] = front_setback
        input_data["rear_setback"] = rear_setback
        input_data["left_setback"] = left_setback
        input_data["right_setback"] = right_setback

    print(f"\n1. EXACT INPUT JSON:")
    print(json.dumps(input_data, indent=2))

    # Run the generator
    result = generate_floorplan(**input_data)

    print(f"\n2. RAW OR-TOOLS CP-SAT STATUS:")
    # The solver status is embedded in the result
    if result.get("status") == "solved":
        print("FEASIBLE / OPTIMAL (solver found a solution)")
    elif result.get("status") == "infeasible":
        print("INFEASIBLE (solver proved no solution exists)")
    elif result.get("status") == "timeout":
        print("UNKNOWN / TIMEOUT (solver timed out)")
    elif result.get("status") == "validation_failed":
        print("MODEL_INVALID or VALIDATION_FAILED")
    else:
        print(f"ERROR: {result.get('error', 'Unknown')}")

    print(f"\n3. APPLICATION-LEVEL STATUS:")
    print(f"   Success: {result.get('success', False)}")
    print(f"   Status: {result.get('status', 'unknown')}")
    if result.get('error'):
        print(f"   Error: {result['error']}")
    print(f"   Solve Time: {result.get('solve_time_seconds', 0):.3f}s")

    print(f"\n4. ACTUAL SOLVER-GENERATED ROOM COORDINATES:")
    placed_rooms = result.get('rooms', [])
    if placed_rooms:
        for room in placed_rooms:
            # Handle both 'x'/'z' and 'width'/'length' keys
            x = room.get('x', room.get('x_ft', 0))
            z = room.get('z', room.get('z_ft', 0))
            w = room.get('width', room.get('w_ft', room.get('width_ft', 0)))
            l = room.get('length', room.get('l_ft', room.get('length_ft', 0)))
            print(f"   {room['id']} ({room['type']}): x={x:.2f}, z={z:.2f}, "
                  f"width={w:.2f}, length={l:.2f}")
    else:
        print("   NO ROOMS PLACED")

    print(f"\n5. PLOT AND BUILDABLE ENVELOPE COORDINATES:")
    plot = result.get('plot', {})
    print(f"   Plot: width={plot.get('width', 0):.2f}, length={plot.get('length', 0):.2f}")
    if front_setback is not None:
        env_x = left_setback
        env_z = front_setback
        env_w = plot_width - left_setback - right_setback
        env_l = plot_length - front_setback - rear_setback
        print(f"   Buildable Envelope: x={env_x:.2f}, z={env_z:.2f}, "
              f"width={env_w:.2f}, length={env_l:.2f}")
        print(f"   (Front setback: {front_setback}, Rear: {rear_setback}, "
              f"Left: {left_setback}, Right: {right_setback})")
    else:
        print(f"   Buildable Envelope: x=0.00, z=0.00, "
              f"width={plot_width:.2f}, length={plot_length:.2f}")
        print(f"   (No setbacks applied)")

    print(f"\n6. ENTRANCE BOUNDARY VALIDATION:")
    entrance_room_id = result.get('rooms', [{}])[0].get('id') if result.get('rooms') else entrance_room_id
    validation = result.get('validation', {})
    adj_validation = result.get('adjacency_validation', {})

    # Check entrance specifically
    if entrance_room_id and placed_rooms:
        entrance_room = next((r for r in placed_rooms if r['id'] == entrance_room_id), None)
        if entrance_room:
            boundary = entrance_boundary.lower()
            plot_w = plot_width
            plot_l = plot_length
            x, z = entrance_room['x'], entrance_room['z']
            w, l = entrance_room['width'], entrance_room['length']
            x2, z2 = x + w, z + l
            min_opening = opening_width_ft
            TOL = 0.05

            # Check boundary contact
            if boundary in ('south', 'front'):
                touches = abs(z) < TOL
                has_width = w >= min_opening
            elif boundary in ('north', 'back'):
                touches = abs(z2 - plot_l) < TOL
                has_width = w >= min_opening
            elif boundary in ('west', 'left'):
                touches = abs(x) < TOL
                has_width = l >= min_opening
            elif boundary in ('east', 'right'):
                touches = abs(x2 - plot_w) < TOL
                has_width = l >= min_opening
            else:
                touches = False
                has_width = False

            print(f"   Entrance Room: {entrance_room_id} ({entrance_room['type']})")
            print(f"   Specified Boundary: {entrance_boundary}")
            print(f"   Room touches boundary: {touches}")
            print(f"   Room has sufficient opening ({min_opening} ft): {has_width}")
            print(f"   Room bounds: x={x:.2f}, z={z:.2f}, x2={x2:.2f}, z2={z2:.2f}")
            print(f"   VALIDATION PASSED: {touches and has_width}")
        else:
            print(f"   Entrance room '{entrance_room_id}' NOT FOUND in placed rooms")
    else:
        print("   No entrance room specified or no rooms placed")

    # Also show adjacency validation entrance errors
    adj_errors = adj_validation.get('errors', [])
    entrance_errors = [e for e in adj_errors if 'entrance' in e.lower() or 'Entrance' in e]
    if entrance_errors:
        print("   ENTRANCE VALIDATION ERRORS:")
        for e in entrance_errors:
            print(f"     - {e}")

    print(f"\n7. ROOM CONNECTIVITY GRAPH:")
    if placed_rooms:
        # Build access graph (shared wall >= opening_width_ft)
        min_shared = opening_width_ft
        TOL = 0.05

        def shared_wall_length(a, b):
            ax1, az1 = a['x'], a['z']
            ax2, az2 = ax1 + a['width'], az1 + a['length']
            bx1, bz1 = b['x'], b['z']
            bx2, bz2 = bx1 + b['width'], bz1 + b['length']

            # Vertical wall (left/right touch)
            if abs(ax2 - bx1) < TOL or abs(bx2 - ax1) < TOL:
                s, e = max(az1, bz1), min(az2, bz2)
                return max(0.0, e - s)

            # Horizontal wall (top/bottom touch)
            if abs(az2 - bz1) < TOL or abs(bz2 - az1) < TOL:
                s, e = max(ax1, bx1), min(ax2, bx2)
                return max(0.0, e - s)
            return 0.0

        rooms_by_id = {r['id']: r for r in placed_rooms}
        graph = {r['id']: set() for r in placed_rooms}

        print("   Shared walls (>= {:.1f} ft for door access):".format(min_shared))
        for i, a in enumerate(placed_rooms):
            for b in placed_rooms[i + 1:]:
                sw = shared_wall_length(a, b)
                if sw > 0.01:
                    qualifies = sw >= min_shared
                    print(f"     {a['id']} <-> {b['id']}: {sw:.2f} ft {'OK' if qualifies else 'TOO NARROW'}")
                    if qualifies:
                        graph[a['id']].add(b['id'])
                        graph[b['id']].add(a['id'])

        print("   Access Graph (edges = shared wall >= opening width):")
        for room_id, neighbors in graph.items():
            if neighbors:
                print(f"     {room_id} -> {sorted(neighbors)}")
            else:
                print(f"     {room_id} -> (isolated)")

    print(f"\n8. PRIVATE ROOM TRANSIT VALIDATION:")
    if placed_rooms and entrance_room_id:
        # Check if any private room (bedroom/bath) is used as transit
        def is_private_room(room):
            rtype = room['type'].lower()
            return 'bedroom' in rtype or 'bath' in rtype or 'toilet' in rtype

        min_shared = opening_width_ft
        TOL = 0.05

        def shared_wall_length(a, b):
            ax1, az1 = a['x'], a['z']
            ax2, az2 = ax1 + a['width'], az1 + a['length']
            bx1, bz1 = b['x'], b['z']
            bx2, bz2 = bx1 + b['width'], bz1 + b['length']

            if abs(ax2 - bx1) < TOL or abs(bx2 - ax1) < TOL:
                s, e = max(az1, bz1), min(az2, bz2)
                return max(0.0, e - s)
            if abs(az2 - bz1) < TOL or abs(bz2 - az1) < TOL:
                s, e = max(ax1, bx1), min(ax2, bx2)
                return max(0.0, e - s)
            return 0.0

        def build_access_graph(rooms):
            graph = {r['id']: set() for r in rooms}
            for i, a in enumerate(rooms):
                for b in rooms[i + 1:]:
                    sw = shared_wall_length(a, b)
                    if sw >= min_shared:
                        graph[a['id']].add(b['id'])
                        graph[b['id']].add(a['id'])
            return graph

        def bfs_reachable(graph, start, blocked=None):
            if start not in graph or start == blocked:
                return set()
            visited = {start}
            queue = [start]
            while queue:
                node = queue.pop(0)
                for neighbor in graph.get(node, set()):
                    if neighbor != blocked and neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            return visited

        access_graph = build_access_graph(placed_rooms)
        all_reachable = bfs_reachable(access_graph, entrance_room_id)

        print(f"   Entrance: {entrance_room_id}")
        print(f"   All reachable from entrance: {sorted(all_reachable)}")

        for room in placed_rooms:
            if is_private_room(room):
                room_id = room['id']
                blocked_reachable = bfs_reachable(access_graph, entrance_room_id, blocked=room_id)
                stranded = all_reachable - {room_id} - blocked_reachable
                if stranded:
                    print(f"   WARNING: Private room {room_id} ({room['type']}) blocks access to: {sorted(stranded)}")
                else:
                    print(f"   OK: Private room {room_id} ({room['type']}) is NOT a transit route")
    else:
        print("   No entrance or no rooms placed")

    print(f"\n9. ALL REMAINING ERRORS AND WARNINGS:")
    validation = result.get('validation', {})
    adj_validation = result.get('adjacency_validation', {})
    conceptual_warnings = result.get('conceptual_warnings', [])

    all_errors = []
    all_errors.extend(validation.get('errors', []))
    all_errors.extend(adj_validation.get('errors', []))

    if all_errors:
        print("   ERRORS:")
        for e in all_errors:
            print(f"     - {e}")
    else:
        print("   ERRORS: None")

    if conceptual_warnings:
        print("   CONCEPTUAL WARNINGS:")
        for w in conceptual_warnings:
            print(f"     - {w}")
    else:
        print("   CONCEPTUAL WARNINGS: None")

    print(f"\n10. SVG VISUALIZATION:")
    # Generate SVG
    svg = generate_svg(placed_rooms, plot_width, plot_length, entrance_room_id,
                       entrance_boundary, opening_width_ft,
                       front_setback, rear_setback, left_setback, right_setback)

    # Save SVG
    svg_filename = f"diagnostic_{name.lower().replace(' ', '_')}.svg"
    with open(svg_filename, 'w') as f:
        f.write(svg)
    print(f"   Saved to: {svg_filename}")

    # Also save JSON result
    json_filename = f"diagnostic_{name.lower().replace(' ', '_')}.json"
    with open(json_filename, 'w') as f:
        json.dump(result, f, indent=2)
    print(f"   Full result JSON saved to: {json_filename}")

    return result


def generate_svg(rooms, plot_width, plot_length, entrance_room_id, entrance_boundary,
                 opening_width_ft, front_setback=None, rear_setback=None,
                 left_setback=None, right_setback=None):
    """Generate SVG visualization of the floorplan."""

    # SVG dimensions
    scale = 10  # pixels per foot
    margin = 50
    width = int(plot_width * scale) + 2 * margin
    height = int(plot_length * scale) + 2 * margin

    # Colors for room types
    room_colors = {
        'living_room': '#FFD700',  # Gold
        'bedroom': '#87CEEB',       # Sky Blue
        'master_bedroom': '#4682B4', # Steel Blue
        'kitchen': '#FF8C00',       # Dark Orange
        'bathroom': '#98FB98',      # Pale Green
        'toilet': '#90EE90',        # Light Green
        'dining_room': '#FFA07A',   # Light Salmon
        'foyer': '#DDA0DD',         # Plum
        'corridor': '#D3D3D3',      # Light Gray
        'hallway': '#D3D3D3',
    }

    default_color = '#E0E0E0'

    svg_parts = []
    svg_parts.append(f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">')

    # Background
    svg_parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="#FAFAFA"/>')

    # Plot boundary
    svg_parts.append(f'<rect x="{margin}" y="{margin}" width="{plot_width * scale}" '
                     f'height="{plot_length * scale}" fill="none" stroke="#333" stroke-width="3"/>')

    # Setbacks (buildable envelope)
    if front_setback is not None:
        env_x = margin + left_setback * scale
        env_y = margin + front_setback * scale
        env_w = (plot_width - left_setback - right_setback) * scale
        env_h = (plot_length - front_setback - rear_setback) * scale
        svg_parts.append(f'<rect x="{env_x}" y="{env_y}" width="{env_w}" height="{env_h}" '
                         f'fill="none" stroke="#888" stroke-width="1" stroke-dasharray="5,5"/>')
        # Setback labels
        svg_parts.append(f'<text x="{margin + plot_width * scale / 2}" y="{margin + front_setback * scale - 5}" '
                         f'text-anchor="middle" font-size="10" fill="#888">Front Setback: {front_setback} ft</text>')

    # Entrance boundary indicator
    if entrance_boundary:
        boundary = entrance_boundary.lower()
        if boundary in ('south', 'front'):
            y = margin
            svg_parts.append(f'<line x1="{margin}" y1="{y}" x2="{margin + plot_width * scale}" y2="{y}" '
                             f'stroke="#E74C3C" stroke-width="4" stroke-linecap="round"/>')
            # Opening width indicator
            if entrance_room_id and rooms:
                er = next((r for r in rooms if r['id'] == entrance_room_id), None)
                if er:
                    ex = margin + er['x'] * scale
                    ew = er['width'] * scale
                    svg_parts.append(f'<line x1="{ex}" y1="{y-10}" x2="{ex+ew}" y2="{y-10}" '
                                     f'stroke="#E74C3C" stroke-width="2"/>')
                    svg_parts.append(f'<text x="{ex + ew/2}" y="{y-15}" text-anchor="middle" font-size="9" fill="#E74C3C">'
                                     f'Entrance Opening: {er["width"]:.1f} ft</text>')
        elif boundary in ('north', 'back'):
            y = margin + plot_length * scale
            svg_parts.append(f'<line x1="{margin}" y1="{y}" x2="{margin + plot_width * scale}" y2="{y}" '
                             f'stroke="#E74C3C" stroke-width="4" stroke-linecap="round"/>')
        elif boundary in ('west', 'left'):
            x = margin
            svg_parts.append(f'<line x1="{x}" y1="{margin}" x2="{x}" y2="{margin + plot_length * scale}" '
                             f'stroke="#E74C3C" stroke-width="4" stroke-linecap="round"/>')
        elif boundary in ('east', 'right'):
            x = margin + plot_width * scale
            svg_parts.append(f'<line x1="{x}" y1="{margin}" x2="{x}" y2="{margin + plot_length * scale}" '
                             f'stroke="#E74C3C" stroke-width="4" stroke-linecap="round"/>')

    # Rooms
    for room in rooms:
        x = margin + room['x'] * scale
        y = margin + room['z'] * scale
        w = room['width'] * scale
        h = room['length'] * scale

        color = room_colors.get(room['type'].lower(), default_color)
        is_entrance = room['id'] == entrance_room_id

        stroke = "#E74C3C" if is_entrance else "#555"
        stroke_width = 3 if is_entrance else 1.5

        svg_parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                         f'fill="{color}" stroke="{stroke}" stroke-width="{stroke_width}" '
                         f'rx="2" ry="2"/>')

        # Room label
        label_x = x + w / 2
        label_y = y + h / 2
        svg_parts.append(f'<text x="{label_x}" y="{label_y - 8}" text-anchor="middle" '
                         f'font-size="11" font-weight="bold" fill="#333">{room["id"]}</text>')
        svg_parts.append(f'<text x="{label_x}" y="{label_y + 8}" text-anchor="middle" '
                         f'font-size="9" fill="#555">{room["type"]} ({room["width"]:.1f}x{room["length"]:.1f})</text>')

        # Coordinates
        svg_parts.append(f'<text x="{label_x}" y="{label_y + 20}" text-anchor="middle" '
                         f'font-size="8" fill="#777">x={room["x"]:.1f}, z={room["z"]:.1f}</text>')

    # Shared walls (access edges) - draw lines between adjacent rooms
    if rooms:
        TOL = 0.05
        min_shared = opening_width_ft

        def shared_wall(a, b):
            ax1, az1 = a['x'], a['z']
            ax2, az2 = ax1 + a['width'], az1 + a['length']
            bx1, bz1 = b['x'], b['z']
            bx2, bz2 = bx1 + b['width'], bz1 + b['length']

            if abs(ax2 - bx1) < TOL or abs(bx2 - ax1) < TOL:
                s, e = max(az1, bz1), min(az2, bz2)
                return max(0.0, e - s), 'vertical'
            if abs(az2 - bz1) < TOL or abs(bz2 - az1) < TOL:
                s, e = max(ax1, bx1), min(ax2, bx2)
                return max(0.0, e - s), 'horizontal'
            return 0.0, None

        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                sw, orientation = shared_wall(a, b)
                if sw >= min_shared - 0.01:
                    # Draw connection line at midpoint of shared wall
                    ax1, az1 = a['x'], a['z']
                    ax2, az2 = ax1 + a['width'], az1 + a['length']
                    bx1, bz1 = b['x'], b['z']
                    bx2, bz2 = bx1 + b['width'], bz1 + b['length']

                    if orientation == 'vertical':
                        # Wall at x = ax2 (or bx1)
                        wall_x = max(ax1, bx1) * scale + margin
                        shared_start = max(az1, bz1)
                        shared_end = min(az2, bz2)
                        mid_y = margin + (shared_start + shared_end) / 2 * scale
                        # Line between room centers
                        cx1 = margin + (ax1 + a['width']/2) * scale
                        cy1 = margin + (az1 + a['length']/2) * scale
                        cx2 = margin + (bx1 + b['width']/2) * scale
                        cy2 = margin + (bz1 + b['length']/2) * scale
                        svg_parts.append(f'<line x1="{cx1}" y1="{cy1}" x2="{cx2}" y2="{cy2}" '
                                         f'stroke="#27AE60" stroke-width="2" stroke-dasharray="5,5" opacity="0.7"/>')
                        # Midpoint marker
                        svg_parts.append(f'<circle cx="{wall_x}" cy="{mid_y}" r="4" fill="#27AE60" opacity="0.7"/>')
                    elif orientation == 'horizontal':
                        wall_y = max(az1, bz1) * scale + margin
                        shared_start = max(ax1, bx1)
                        shared_end = min(ax2, bx2)
                        mid_x = margin + (shared_start + shared_end) / 2 * scale
                        cx1 = margin + (ax1 + a['width']/2) * scale
                        cy1 = margin + (az1 + a['length']/2) * scale
                        cx2 = margin + (bx1 + b['width']/2) * scale
                        cy2 = margin + (bz1 + b['length']/2) * scale
                        svg_parts.append(f'<line x1="{cx1}" y1="{cy1}" x2="{cx2}" y2="{cy2}" '
                                         f'stroke="#27AE60" stroke-width="2" stroke-dasharray="5,5" opacity="0.7"/>')
                        svg_parts.append(f'<circle cx="{mid_x}" cy="{wall_y}" r="4" fill="#27AE60" opacity="0.7"/>')

    # Legend
    legend_y = height - 120
    legend_items = [
        ("Living Room", "#FFD700"),
        ("Bedroom", "#87CEEB"),
        ("Kitchen", "#FF8C00"),
        ("Bathroom", "#98FB98"),
        ("Entrance Room", "#E74C3C (red border)"),
        ("Access Door", "#27AE60 (green dashed line + circle)"),
        ("Plot Boundary", "#333 (solid)"),
        ("Buildable Envelope", "#888 (dashed)"),
    ]

    for i, (label, color) in enumerate(legend_items):
        y = legend_y + i * 15
        if color.startswith('#'):
            svg_parts.append(f'<rect x="{margin}" y="{y}" width="12" height="12" fill="{color}" stroke="#555"/>')
        else:
            svg_parts.append(f'<rect x="{margin}" y="{y}" width="12" height="12" fill="none" stroke="#E74C3C" stroke-width="3"/>')
        svg_parts.append(f'<text x="{margin + 18}" y="{y + 10}" font-size="11" fill="#333">{label}</text>')

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)


def main():
    # Define rooms for both cases
    rooms = [
        {"id": "living", "type": "living_room", "width": 14, "length": 16},
        {"id": "bedroom", "type": "bedroom", "width": 12, "length": 14},
        {"id": "kitchen", "type": "kitchen", "width": 10, "length": 10},
        {"id": "bathroom", "type": "bathroom", "width": 6, "length": 8},
    ]

    required_adjacencies = [
        {"source": "kitchen", "target": "living"}
    ]

    forbidden_adjacencies = [
        {"source": "kitchen", "target": "bathroom"}
    ]

    entrance_room_id = "living"
    entrance_boundary = "South"
    opening_width_ft = 3.0
    conceptual_design_mode = False

    # CASE A - Original failing benchmark
    result_a = run_case(
        "CASE A - Original Benchmark",
        plot_width=30,
        plot_length=40,
        rooms=rooms,
        required_adjacencies=required_adjacencies,
        forbidden_adjacencies=forbidden_adjacencies,
        entrance_room_id=entrance_room_id,
        entrance_boundary=entrance_boundary,
        opening_width_ft=opening_width_ft,
        conceptual_design_mode=conceptual_design_mode,
    )

    # CASE B - With setbacks
    result_b = run_case(
        "CASE B - With Setbacks",
        plot_width=30,
        plot_length=40,
        rooms=rooms,
        required_adjacencies=required_adjacencies,
        forbidden_adjacencies=forbidden_adjacencies,
        entrance_room_id=entrance_room_id,
        entrance_boundary=entrance_boundary,
        opening_width_ft=opening_width_ft,
        conceptual_design_mode=conceptual_design_mode,
        front_setback=5,
        rear_setback=5,
        left_setback=3,
        right_setback=3,
    )

    print(f"\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}")
    print(f"CASE A: {'PASSED' if result_a.get('success') else 'FAILED'} - {result_a.get('status')}")
    print(f"CASE B: {'PASSED' if result_b.get('success') else 'FAILED'} - {result_b.get('status')}")

    # Check for entrance tests in test files
    print(f"\n{'='*80}")
    print("REGRESSION TEST CHECK")
    print(f"{'='*80}")
    check_regression_tests()


def check_regression_tests():
    """Check if entrance tests were added as permanent regression tests."""
    test_files = [
        r'G:\Architect\ArchAI\test_floorplan_tool.py',
        r'G:\Architect\ArchAI\test_adjacency.py',
        r'G:\Architect\ArchAI\test_solver_feasibility.py',
        r'G:\Architect\ArchAI\test_layout.py',
    ]

    entrance_tests_found = False

    for test_file in test_files:
        if os.path.exists(test_file):
            with open(test_file, 'r') as f:
                content = f.read()
                if 'entrance' in content.lower() and ('test_' in content or 'def test' in content):
                    entrance_tests_found = True
                    print(f"Found entrance-related tests in: {test_file}")
                    # Show relevant test functions
                    import re
                    test_funcs = re.findall(r'def (test_\w+)', content)
                    for func in test_funcs:
                        if 'entrance' in func.lower() or 'adjacen' in func.lower():
                            print(f"  - {func}")

    if not entrance_tests_found:
        print("No permanent entrance regression tests found in test files.")
        print("The entrance validation appears to be tested only through the validation logic,")
        print("not as dedicated test cases in the test suite.")


if __name__ == "__main__":
    main()