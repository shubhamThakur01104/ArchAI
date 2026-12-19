"""Run 4-room benchmark without entrance/circulation to see topology"""
import sys
sys.path.insert(0, r'G:\Architect\ArchAI')

from archai.layout.solver import LayoutSolver

# Simple 4-room benchmark - same as test_4room_benchmark.py but WITHOUT entrance
PLOT_W = 30.0
PLOT_L = 40.0

rooms = [
    {"id": "living", "type": "living_room", "width": 15.0, "length": 18.0},
    {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 12.0},
    {"id": "bedroom", "type": "master_bedroom", "width": 12.0, "length": 14.0},
    {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
]

# Required adjacencies
required_adjacencies = [
    {"source": "living", "target": "kitchen"},           # Living ↔ Kitchen
    {"source": "living", "target": "bedroom"},           # Living ↔ Bedroom
    {"source": "bedroom", "target": "bathroom"},         # Bedroom ↔ Bathroom (ensuite)
]

# Forbidden adjacencies
forbidden_adjacencies = [
    {"source": "kitchen", "target": "bedroom"},          # Kitchen-Bedroom forbidden
    {"source": "kitchen", "target": "bathroom"},         # Kitchen-Bathroom forbidden
]

print("=" * 70)
print("TESTING 4-ROOM BENCHMARK (NO ENTRANCE/CIRCULATION)")
print("=" * 70)
print(f"Plot: {PLOT_W}' x {PLOT_L}' = {PLOT_W * PLOT_L:.1f} sq ft")
print(f"Total room area: {sum(r['width'] * r['length'] for r in rooms):.1f} sq ft")
print()

solver = LayoutSolver(max_time_seconds=30.0)

result = solver.solve_with_adjacencies(
    plot_width=PLOT_W,
    plot_length=PLOT_L,
    rooms=rooms,
    required_adjacencies=required_adjacencies,
    forbidden_adjacencies=forbidden_adjacencies,
    # NO entrance_room_id, entrance_boundary
)

print(f"Status: {result['status']}")
print(f"Solve time: {result.get('solve_time', 'N/A'):.2f}s" if isinstance(result.get('solve_time'), (int, float)) else f"Solve time: {result.get('solve_time', 'N/A')}")
print(f"Geometry Validation passed: {result['validation']['passed']}")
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

print("\n" + "=" * 70)
print(f"Final Status: {result['status']}")
print(f"Adjacency validation passed: {result['adjacency_validation']['passed']}")
if not result['adjacency_validation']['passed']:
    print("Adjacency errors:")
    for err in result['adjacency_validation']['errors']:
        print(f"  - {err}")
