"""Run original four-room benchmark from ArchAI verification task."""
import sys
sys.path.insert(0, r'G:\Architect\ArchAI')
from tools.floorplan_generator import generate_floorplan

# Original four-room benchmark: living_room 14x16, bedroom 12x14, kitchen 10x10, common_bathroom 6x8
# Entrance: living_room serving as south-facing entrance room
# Common bathroom must be accessible without passing through bedroom

result = generate_floorplan(
    plot_width=30.0,
    plot_length=40.0,
    rooms=[
        {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
        {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
        {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
    ],
    entrance_room_id="living_room",
    entrance_boundary="south",
)

print("STATUS:", result["status"])
print("SUCCESS:", result["success"])
if result["success"]:
    print("Rooms:", len(result["rooms"]))
    for r in result["rooms"]:
        print(f"  {r['id']}: x={r['x']:.2f}, z={r['z']:.2f}, w={r['width']:.1f}, l={r['length']:.1f}")
    print("Adjacency validation passed:", result["adjacency_validation"]["passed"])
    print("Validation overall_valid:", result["validation"]["overall_valid"])
    print("Output JSON:", result["output_files"]["json_path"])
    print("Output DXF:", result["output_files"]["dxf_path"])
else:
    print("Error:", result.get("error"))
    print("Validation:", result.get("validation"))
