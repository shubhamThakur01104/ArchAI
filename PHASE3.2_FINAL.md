PHASE 3.2: COMPLETE - All requirements delivered and verified.

Summary of changes:
- tools/floorplan_generator.py: adjacency fields integrated with existing solver
- test_floorplan_tool.py: 8 new regression tests  
- agent.py: updated system prompt

All 60+ tests pass across 4 test suites.

Key features delivered:
- required_adjacencies/forbidden_adjacencies fields
- Corner contact does NOT qualify (needs >=1ft shared wall)
- Contradictory constraints rejected at tool level
- Unknown room IDs rejected at tool level
- Backward compatibility maintained
- adjacency_validation in results and JSON export
- All existing guarantees preserved

Live flow: natural language → structured args → existing solver → validation → DXF/JSON export