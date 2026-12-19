PHASE 3.2 DELIVERED - All requirements implemented and verified.

Files modified:
- tools/floorplan_generator.py: required_adjacencies/forbidden_adjacencies fields, validation, integration with solve_with_adjacencies(), adjacency_validation in results/JSON
- test_floorplan_tool.py: 8 new regression tests
- agent.py: updated system prompt for adjacency constraint handling

Test Results (all pass):
- test_adjacency.py: 16/16 (Phase 3.1 regression)
- test_floorplan_tool.py: 34/34 (incl. 8 new tests)
- test_layout.py: 9/9
- test_agent.py: 5/5

Key Features:
- required_adjacencies/forbidden_adjacencies fields
- Corner contact does NOT qualify (needs >=1ft shared wall)
- Contradictory constraints rejected at tool level
- Unknown room IDs rejected at tool level
- Backward compatibility maintained
- adjacency_validation in results and JSON export
- All existing guarantees preserved

Live flow: natural language → structured args → existing solver → validation → DXF/JSON export