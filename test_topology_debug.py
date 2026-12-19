#!/usr/bin/env python3
"""
Debug topology generation to see the edges created.
"""

import sys
sys.path.insert(0, 'G:\\Architect\\ArchAI')

from archai.homeai.topology_generator import generate_topology_candidates
from archai.homeai.constraint_schema import IntentContract, ConstraintKind, ConstraintStrength, ConstraintOrigin, ArchitecturalConstraint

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

# Build contract
constraints = []
for adj in required_adjacencies:
    constraints.append(ArchitecturalConstraint(
        kind=ConstraintKind.ADJACENT,
        source=adj['source'],
        target=adj['target'],
        strength=ConstraintStrength.HARD,
        origin=ConstraintOrigin.USER,
        weight=1.0,
        evidence=f"Required adjacency: {adj['source']} adjacent to {adj['target']}"
    ))

for adj in forbidden_adjacencies:
    constraints.append(ArchitecturalConstraint(
        kind=ConstraintKind.SEPARATION,
        source=adj['source'],
        target=adj['target'],
        strength=ConstraintStrength.HARD,
        origin=ConstraintOrigin.USER,
        weight=1.0,
        evidence=f"Forbidden adjacency: {adj['source']} separated from {adj['target']}"
    ))

contract = IntentContract(
    constraints=constraints,
    open_plan=False,
    topology_hint=None,
    entry_room_id="living",
    optimization_preferences=[],
    program_id='test_4room',
    group_constraints=[]
)

print("Generating topology candidates...")
candidates = generate_topology_candidates(rooms, contract, count=12)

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