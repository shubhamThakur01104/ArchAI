Implementation complete. All Phase 3.2 adjacency features delivered:

- tools/floorplan_generator.py: required_adjacencies/forbidden_adjacencies fields, validation, integration with solve_with_adjacencies(), adjacency_validation in results/JSON
- test_floorplan_tool.py: 8 new adjacency regression tests
- agent.py: updated system prompt for adjacency constraint handling

All 64 tests pass across test_adjacency.py (16), test_floorplan_tool.py (34), test_layout.py (9), test_agent.py (5).

Live flow verified: natural language → structured args → existing solver → validation → DXF/JSON export.