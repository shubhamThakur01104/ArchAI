#!/usr/bin/env python3
"""
Debug the ArchAI LayoutSolver step by step.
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

print("=" * 70)
print("STEP 1: Basic solve WITHOUT adjacency constraints")
print("=" * 70)

solver = LayoutSolver(max_time_seconds=30.0)

result = solver.solve(PLOT_W, PLOT_L, rooms)

print(f"Status: {result['status']}")
print(f"Solve time: {result['solve_time']:.2f}s")
print(f"Validation passed: {result['validation']['passed']}")
if not result['validation']['passed']:
    print("Validation errors:")
    for err in result['validation']['errors']:
        print(f"  - {err}")

if result['rooms']:
    print("\nPLACED ROOMS:")
    for room in result['rooms']:
        print(f"  {room['id']} ({room['type']}): x={room['x']:.2f}, z={room['z']:.2f}, w={room['width']:.2f}, l={room['length']:.2f}")

print("\n" + "=" * 70)
print("STEP 2: With ONLY required adjacencies (no forbidden)")
print("=" * 70)

required_adjacencies = [
    {"source": "living", "target": "kitchen"},           # Living ↔ Kitchen (open flow)
    {"source": "master", "target": "ensuite"},           # Master ↔ En suite (EXCLUSIVE access)
]

result2 = solver.solve_with_adjacencies(
    plot_width=PLOT_W,
    plot_length=PLOT_L,
    rooms=rooms,
    required_adjacencies=required_adjacencies,
    forbidden_adjacencies=[],
    entrance_room_id="living",
    entrance_boundary="south",
    opening_width_ft=3.5
)

print(f"Status: {result2['status']}")
print(f"Solve time: {result2['solve_time']:.2f}s")
print(f"Validation passed: {result2['validation']['passed']}")
if not result2['validation']['passed']:
    print("Validation errors:")
    for err in result2['validation']['errors']:
        print(f"  - {err}")

if result2['rooms']:
    print("\nPLACED ROOMS:")
    for room in result2['rooms']:
        print(f"  {room['id']} ({room['type']}): x={room['x']:.2f}, z={room['z']:.2f}, w={room['width']:.2f}, l={room['length']:.2f}")

print("\n" + "=" * 70)
print("STEP 3: Add forbidden adjacencies")
print("=" * 70)

forbidden_adjacencies = [
    {"source": "kitchen", "target": "shared_bath"},
    {"source": "kitchen", "target": "ensuite"},
    {"source": "kitchen", "target": "bed2"},
]

required_adjacencies = [
    {"source": "living", "target": "kitchen"},
    {"source": "master", "target": "ensuite"},
    {"source": "living", "target": "bed2"},
    {"source": "living", "target": "shared_bath"},
]

result3 = solver.solve_with_adjacencies(
    plot_width=PLOT_W,
    plot_length=PLOT_L,
    rooms=rooms,
    required_adjacencies=required_adjacencies,
    forbidden_adjacencies=forbidden_adjacencies,
    entrance_room_id="living",
    entrance_boundary="south",
    opening_width_ft=3.5
)

print(f"Status: {result3['status']}")
print(f"Solve time: {result3['solve_time']:.2f}s")
print(f"Validation passed: {result3['validation']['passed']}")
if not result3['validation']['passed']:
    print("Validation errors:")
    for err in result3['validation']['errors']:
        print(f"  - {err}")

if result3['rooms']:
    print("\nPLACED ROOMS:")
    for room in result3['rooms']:
        print(f"  {room['id']} ({room['type']}): x={room['x']:.2f}, z={room['z']:.2f}, w={room['width']:.2f}, l={room['length']:.2f}")

print("\n" + "=" * 70)
print("STEP 4: Check what ROOM_MINIMUMS says")
print("=" * 70)

from archai.homeai.room_minimums import ROOM_MINIMUMS, _DEFAULT_MIN
for r in rooms:
    rt = r['type']
    mins = ROOM_MINIMUMS.get(rt, _DEFAULT_MIN)
    print(f"  {rt}: min_dim={mins.get('min_dim')}, area={mins.get('area')}")
    print(f"    Our dims: {r['width']}x{r['length']}={r['width']*r['length']} sq ft")