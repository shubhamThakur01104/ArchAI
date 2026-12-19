#!/usr/bin/env python3
"""
Debug topology generation through the solver to see the edges created.
"""

import sys
sys.path.insert(0, 'G:\\Architect\\ArchAI')

from archai.layout.solver import LayoutSolver

# Simple 4-room benchmark
rooms = [
    {"id": "living", "type": "living_room", "width": 15.0, "length": 18.0},
    {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 12.0},
    {"id": "bedroom", "type": "master_bedroom", "width": 12.0, "length": 14.0},
    {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
]

# Required adjacencies
required_adjacencies = [
    {"source": "living", "target": "kitchen"},
    {"source": "living", "target": "bedroom"},
    {"source": "bedroom", "target": "bathroom"},  # Ensuite connection
]

# Forbidden adjacencies
forbidden_adjacencies = [
    {"source": "kitchen", "target": "bedroom"},
    {"source": "kitchen", "target": "bathroom"},
]

# Build contract through solver
solver = LayoutSolver(max_time_seconds=30.0)
contract = solver._build_intent_contract(rooms, required_adjacencies, forbidden_adjacencies, "living")

print("Contract constraints:")
for c in contract.constraints:
    print(f"  {c.kind.value}: {c.source} -> {c.target} (strength={c.strength.value}, origin={c.origin.value})")

# Generate topology candidates
from archai.homeai.topology_generator import generate_topology_candidates
room_specs = []
for room in rooms:
    w = room['width']
    l = room['length']
    spec = {
        'id': room['id'],
        'type': room['type'],
        'target_area': w * l,
        'target_min_dim': min(w, l),
        'exact_w_override': w,
        'exact_l_override': l,
        'connections': [],
        'conceptual_design_mode': False,
    }
    # Pass optional fields for ensuite detection
    for field in ['bathroom_role', 'assigned_to', 'attached_to_id']:
        if field in room and room[field]:
            spec[field] = room[field]
    room_specs.append(spec)

print("\nGenerating topology candidates...")
candidates = generate_topology_candidates(room_specs, contract, count=12)

print(f"\nGenerated {len(candidates)} candidates:")
for i, cand in enumerate(candidates):
    print(f"\nCandidate {i+1}: {cand.name} (family: {cand.topology_family})")
    print(f"  ID: {cand.candidate_id}")
    print("  Edges:")
    for edge in cand.edges:
        print(f"    {edge.source} --[{edge.intent}, {edge.strength}, {edge.origin}]--> {edge.target} ({edge.reason})")
    print(f"  Objectives: {cand.objectives}")
    if cand.hard_user_violations:
        print(f"  HARD USER VIOLATIONS: {cand.hard_user_violations}")
    if cand.hard_code_violations:
        print(f"  HARD CODE VIOLATIONS: {cand.hard_code_violations}")
    if cand.hard_topology_violations:
        print(f"  HARD TOPOLOGY VIOLATIONS: {cand.hard_topology_violations}")