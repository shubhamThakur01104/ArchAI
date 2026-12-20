# Circulation & Accessibility

**Purpose:** Reachability/circulation analysis from the entrance, passage-area accounting, and accessibility-style checks for room connectivity.

## Implementation paths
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
- Functional blocker: original 4-room 30×40 benchmark fails because bathroom is only reachable through bedroom → private-room transit rejection
- Regression tests for Phase 3.3 features (valid/invalid entrance, reachable/unreachable graphs, passage accounting) are not yet permanent
- No code-level compliance verification for accessibility standards (e.g. ADA/EN), only geometric transit checks