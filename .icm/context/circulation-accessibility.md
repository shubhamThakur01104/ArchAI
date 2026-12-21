# Circulation & Accessibility

**Purpose:** Reachability/circulation analysis from the entrance, passage-area accounting, and accessibility-style checks for room connectivity.

## Implementation paths
- `archai/layout/drawing_intent.py` — `plan_drawing_inputs()` / `_build_door_connections()` select unique privacy-safe door network before physical placement.
- `archai/layout/rule_verification.py` — `verify_architectural_rules()` checks model-level opening graph and privacy rules.
- `archai/layout/circulation_analysis.py` — `analyze_circulation(report, *, passage_ft=2.5, grid_ft=0.25)`
- `archai/layout/solver.py` — `solve_with_adjacencies()` extended with `entrance_room_id`, `entrance_boundary`, `opening_width_ft`; `_validate_adjacencies()` with reachability BFS and private-room transit rejection
- `archai/layout/entrance_placement.py` — `place_entrance(rooms, walls_data, entrance_room, road_side, plot_width, plot_length, *, width_ft=3.5, end_clearance_ft=0.5, existing_openings=())`
- `archai/homeai/geometry_engine.py` — `DEFAULT_OPENING_WIDTH_FT = 3.0`, entrance boundary constraints in the CP-SAT model

## Entry points
- `circulation_analysis.py:analyze_circulation()` — computes circulation metrics from a drawing report
- `solver.py:solve_with_adjacencies()` — enforces entrance boundary, reachability, and transit rejection at solve time
- `entrance_placement.py:place_entrance()` — places the entrance opening on the specified plot boundary

## Dependencies
- `solver.py` ← `constraint_schema.py`; `entrance_placement.py` ← `wall_generator.py` + `opening_geometry.py`
- `circulation_analysis.py` ← `drawing_pipeline.py` reports

## Shared contracts
- Entrance boundary values: `"south"/"front"/"z=0"`, `"north"/"back"/"z={plot_length}"`, `"west"/"left"/"x=0"`, `"east"/"right"/"x={plot_width}"`
- Opening width default 3.0 ft; reachability treats shared walls ≥ opening width as passable; private rooms rejected as unintended transit
- Passage default 2.5 ft; analysis grid 0.25 ft

## Known limitations
- Previous integration run failed on mirrored door pairs. Commit f1f9d81 implements unique public-first tree and ensuite ownership checks; CASE A rerun and actual DXF door inspection pending.
- Do not equate solver adjacency or sampled circulation with actual door connectivity. Verify selected and physically cut openings separately.
- No code-level compliance verification for accessibility standards (e.g. ADA/EN), only geometric transit checks
## Shared residential access policy
`archai/homeai/planning_rules.py:zone`, `can_connect`, `can_transit`, `validate_access_graph` distinguish public hubs, bedrooms, sanitary rooms, kitchens and service rooms. `drawing_intent.py:_build_door_connections` uses these policies and validates the resulting graph. Existing solver calls drawing intent before accepting a candidate, so invalid access is rejected before export. Shared wall adjacency is not prohibited by door rules. No statutory accessibility certification or topology scoring changes; runtime verification pending.
