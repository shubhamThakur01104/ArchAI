PHASE 3.2: COMPLETE

All requirements implemented and verified:

1. tools/floorplan_generator.py:
   - required_adjacencies/forbidden_adjacencies fields on generate_floorplan
   - Validation of adjacency lists (source/target room IDs must be strings referencing existing rooms)
   - Integration with existing solve_with_adjacencies() CP-SAT solver (NO new solver created)
   - adjacency_validation in runtime results AND JSON export

2. test_floorplan_tool.py:
   - 8 new regression tests covering: valid required/forbidden adjacency, backward compat, unknown room IDs, contradictions, self-referential rejection, impossible constraints, JSON adjacency results, existing tools functional

3. agent.py:
   - Updated system prompt with room adjacency constraint handling guidance

Test Results - All Passing:
- test_adjacency.py: 16/16 (Phase 3.1 regression)
- test_floorplan_tool.py: 34/34 (incl. 8 new adjacency tests)
- test_layout.py: 9/9
- test_agent.py: 5/5

Key Features:
- required_adjacencies: mandatory shared wall >= 1ft; corner contact explicitly rejected
- forbidden_adjacencies: no shared wall allowed
- Contradiction detection: same pair required AND forbidden → rejected
- Unknown room ID validation: rejected at tool level before solver
- Self-referential rejection: room cannot be adjacent to itself
- Backward compatibility: omitting adjacency fields preserves original behavior
- JSON export: adjacency_validation in both runtime and JSON file
- All existing guarantees preserved (dimensions, bounds, no-overlaps)

Live flow: natural language → structured args → existing solver → validation → DXF/JSON export