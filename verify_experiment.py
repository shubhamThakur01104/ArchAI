"""Verify the live experiment from the Phase 3.2 requirements."""
import json
from tools.floorplan_generator import generate_floorplan

print("=== Live Experiment ===")
print()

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

print("SUCCESS:", result["success"])
print("STATUS:", result["status"])
print()

# Check adjacency validation
adj = result.get("adjacency_validation", {})
print("ADJACENCY VALIDATION:")
print("  Passed:", adj.get("passed"))
print("  Errors:", adj.get("errors"))
print()

# Check JSON output includes adjacency data
if result["success"] and result["output_files"]["json_path"]:
    with open(result["output_files"]["json_path"]) as f:
        data = json.load(f)
    print("JSON adjacency_validation:", data.get("adjacency_validation"))
    print("JSON status:", data.get("status"))
print()

# Check room dimensions preserved
placed = {r["id"]: r for r in result["rooms"]}
print("DIMENSION CHECK:")
room_dims = {"bedroom": (12.0, 14.0), "living_room": (14.0, 16.0),
             "kitchen": (10.0, 10.0), "bathroom": (6.0, 8.0)}
for room_id in ["bedroom", "living_room", "kitchen", "bathroom"]:
    r = placed[room_id]
    w_ok = r["width"] == room_dims[room_id][0]
    l_ok = r["length"] == room_dims[room_id][1]
    print("  %s: %.2fx%.2f (w: %s, l: %s), pos: (%.2f, %.2f)" % (
        room_id, r["width"], r["length"], w_ok, l_ok, r["x"], r["z"]))
print()

# Bounds check
print("BOUNDS CHECK:")
for room in result["rooms"]:
    in_bounds = (room["x"] >= -0.01 and room["z"] >= -0.01 and
                 room["x"] + room["width"] <= 30.0 + 0.01 and
                 room["z"] + room["length"] <= 40.0 + 0.01)
    print("  %s: in_bounds=%s" % (room["id"], in_bounds))