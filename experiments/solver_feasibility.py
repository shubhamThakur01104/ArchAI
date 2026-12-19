#!/usr/bin/env python3
"""
Test the ArchAI LayoutSolver with the exact constraints from the requirements.
"""

from archai.layout.solver import LayoutSolver

# Building envelope (interior clear space)
PLOT_W = 22.5  # 24 - 2*0.75
PLOT_L = 28.5  # 30 - 2*0.75

# Room definitions with EXACT dimensions
rooms = [
    {"id": "living", "type": "living_room", "width": 11.0, "length": 12.0},
    {"id": "kitchen", "type": "kitchen", "width": 8.0, "length": 9.0},
    {"id": "master", "type": "master_bedroom", "width": 11.0, "length": 12.0},
    {"id": "bed2", "type": "bedroom", "width": 10.0, "length": 11.0},
    {"id": "ensuite", "type": "bathroom", "width": 5.0, "length": 7.0},
    {"id": "shared_bath", "type": "bathroom", "width": 5.0, "length": 7.0},
]

# Required adjacencies (hard constraints - must share wall >= 3ft for door access)
required_adjacencies = [
    {"source": "living", "target": "kitchen"},           # Living ↔ Kitchen (open flow)
    {"source": "master", "target": "ensuite"},           # Master ↔ En suite (EXCLUSIVE access)
    {"source": "living", "target": "bed2"},              # Living ↔ Bed2 (via circulation)
    {"source": "living", "target": "shared_bath"},       # Living ↔ Shared bath (via circulation)
]

# Forbidden adjacencies (hard constraints - must NOT share wall)
forbidden_adjacencies = [
    {"source": "kitchen", "target": "shared_bath"},      # Kitchen must not touch bathroom
    {"source": "kitchen", "target": "ensuite"},          # Kitchen must not touch bathroom
    {"source": "kitchen", "target": "bed2"},             # Kitchen-Bed2 direct door forbidden
]

# Entrance
entrance_room_id = "living"
entrance_boundary = "south"  # Front boundary (z=0)

print("=" * 70)
print("TESTING ARCHAI LAYOUT SOLVER")
print("=" * 70)
print(f"Building envelope (clear): {PLOT_W}' x {PLOT_L}' = {PLOT_W * PLOT_L:.1f} sq ft")
print(f"Total room area: {sum(r['width'] * r['length'] for r in rooms):.1f} sq ft")
print()

solver = LayoutSolver(max_time_seconds=30.0)

result = solver.solve_with_adjacencies(
    plot_width=PLOT_W,
    plot_length=PLOT_L,
    rooms=rooms,
    required_adjacencies=required_adjacencies,
    forbidden_adjacencies=forbidden_adjacencies,
    entrance_room_id=entrance_room_id,
    entrance_boundary=entrance_boundary,
    opening_width_ft=3.5
)

print(f"Status: {result['status']}")
print(f"Solve time: {result['solve_time']:.2f}s")
print(f"Validation passed: {result['validation']['passed']}")
if not result['validation']['passed']:
    print("Validation errors:")
    for err in result['validation']['errors']:
        print(f"  - {err}")
print()

if result['rooms']:
    print("PLACED ROOMS:")
    for room in result['rooms']:
        print(f"  {room['id']} ({room['type']}): x={room['x']:.2f}, z={room['z']:.2f}, w={room['width']:.2f}, l={room['length']:.2f}")

    # Verify within envelope
    print("\nENVELOPE CHECK:")
    for room in result['rooms']:
        x_ok = 0 <= room['x'] <= PLOT_W - room['width'] + 0.01
        z_ok = 0 <= room['z'] <= PLOT_L - room['length'] + 0.01
        print(f"  {room['id']}: X in bounds={x_ok}, Z in bounds={z_ok}")

    # Verify no overlaps
    print("\nOVERLAP CHECK:")
    overlaps = []
    for i, a in enumerate(result['rooms']):
        for b in result['rooms'][i+1:]:
            ax1, az1 = a['x'], a['z']
            ax2, az2 = ax1 + a['width'], az1 + a['length']
            bx1, bz1 = b['x'], b['z']
            bx2, bz2 = bx1 + b['width'], bz1 + b['length']
            overlap = not (ax2 <= bx1 or bx2 <= ax1 or az2 <= bz1 or bz2 <= az1)
            if overlap:
                overlaps.append((a['id'], b['id']))
    if overlaps:
        print(f"  OVERLAPS FOUND: {overlaps}")
    else:
        print("  No overlaps ✓")

    # Verify adjacencies
    print("\nADJACENCY CHECK:")
    def shared_wall(a, b):
        TOL = 0.05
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

    for adj in required_adjacencies:
        src = next(r for r in result['rooms'] if r['id'] == adj['source'])
        tgt = next(r for r in result['rooms'] if r['id'] == adj['target'])
        sw = shared_wall(src, tgt)
        status = "✓" if sw >= 1.0 else "✗"
        print(f"  {status} {adj['source']} ↔ {adj['target']}: {sw:.2f} ft shared wall")

    for adj in forbidden_adjacencies:
        src = next(r for r in result['rooms'] if r['id'] == adj['source'])
        tgt = next(r for r in result['rooms'] if r['id'] == adj['target'])
        sw = shared_wall(src, tgt)
        status = "✓" if sw <= 0.01 else "✗"
        print(f"  {status} {adj['source']} ✗ {adj['target']}: {sw:.2f} ft shared wall (must be 0)")

    # Access check
    print("\nACCESS CHECK (from entrance):")
    def build_access_graph(rooms, min_shared=3.5):
        graph = {r['id']: set() for r in rooms}
        for i, a in enumerate(rooms):
            for b in rooms[i+1:]:
                sw = shared_wall(a, b)
                if sw >= min_shared:
                    graph[a['id']].add(b['id'])
                    graph[b['id']].add(a['id'])
        return graph

    graph = build_access_graph(result['rooms'], min_shared=3.5)
    print(f"  Access graph: {dict((k, list(v)) for k, v in graph.items())}")

    def bfs(graph, start, blocked=None):
        if start not in graph or start == blocked:
            return set()
        visited = {start}
        queue = [start]
        while queue:
            node = queue.pop(0)
            for nb in graph.get(node, set()):
                if nb != blocked and nb not in visited:
                    visited.add(nb)
                    queue.append(nb)
        return visited

    reachable = bfs(graph, entrance_room_id)
    all_ids = {r['id'] for r in result['rooms']}
    unreachable = all_ids - reachable
    if unreachable:
        print(f"  UNREACHABLE: {unreachable}")
    else:
        print("  All rooms reachable ✓")

    # Private room transit check
    print("\nPRIVATE ROOM TRANSIT CHECK:")
    private_rooms = [r for r in result['rooms'] if 'bedroom' in r['type'] or 'bath' in r['type']]
    for room in private_rooms:
        blocked_reachable = bfs(graph, entrance_room_id, blocked=room['id'])
        all_reachable = bfs(graph, entrance_room_id)
        stranded = all_reachable - {room['id']} - blocked_reachable
        if stranded:
            print(f"  ✗ {room['id']} ({room['type']}) is transit for: {stranded}")
        else:
            print(f"  ✓ {room['id']} ({room['type']}) not used as transit")

# ASCII representation
print("\n" + "=" * 70)
print("ASCII FLOOR PLAN (approximate, 0.5' per char)")
print("=" * 70)
if result['rooms']:
    grid_w = int(PLOT_W * 2) + 2
    grid_l = int(PLOT_L * 2) + 2
    grid = [[' ' for _ in range(grid_w)] for _ in range(grid_l)]

    for room in result['rooms']:
        x1 = int(room['x'] * 2)
        z1 = int(room['z'] * 2)
        x2 = int((room['x'] + room['width']) * 2)
        z2 = int((room['z'] + room['length']) * 2)
        label = room['id'][:3].upper()
        for zi in range(z1, min(z2, grid_l)):
            for xi in range(x1, min(x2, grid_w)):
                grid[zi][xi] = label[0] if zi == z1 and xi == x1 else '.'

    for row in reversed(grid):
        print(''.join(row))

print("\n" + "=" * 70)