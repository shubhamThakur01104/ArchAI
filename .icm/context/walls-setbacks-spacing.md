# Walls, Setbacks & Room Spacing

**Purpose:** Build physical walls from room edges, partition wall segments at openings, enforce exterior wall clearance and plot-boundary errors, and support exterior wall exposure/setback-style clearance checks.

## Implementation paths
- `archai/layout/wall_generator.py` — `generate_walls()`, `validate_walls_against_boundary()`, `walls_to_json_payload()`, `partition_opening_bounds()`, `_boundary_errors()`, `_rect`/`_polygon`/`_overlap` helpers
- `archai/layout/opening_geometry.py` — `intersection()`, `area()`, `subtract()`, `cut_openings()`
- `archai/layout/drawing_pipeline.py` — `build_drawing()` orchestrates walls → openings → furniture → export

## Entry points
- `wall_generator.py:generate_walls(rooms, plot_width, plot_length, *, exterior_thickness, interior_thickness, allowed_bounds)` — builds wall data with exterior/interior thicknesses
- `wall_generator.py:validate_walls_against_boundary(walls_data, plot_width, plot_length)` — boundary clearance validation
- `opening_geometry.py:cut_openings(walls_data, openings)` — subtracts openings from wall polygons

## Dependencies
- `archai/layout/solver.py` (solved room rectangles) → `wall_generator.py`
- `opening_geometry.py` consumed by `window_placement.py`, `door_placement.py`, `entrance_placement.py`, `furniture_placement.py`

## Shared contracts
- Wall thickness parameters: exterior vs. interior (defaults defined in `wall_generator.py`)
- Walls expressed as polygons/bounds keyed by `_id(kind, owners, bounds)`; `allowed_bounds` restricts placement
- Openings cut from walls; opening bounds partition at each cut
- Setbacks/buildable envelope: **`allowed_bounds` is the mechanism**; a dedicated Phase-4 setback parameter set is not yet integrated

## Known limitations
- Dedicated setback parameters in the floorplan generator are not integrated (Phase 4 pending)
- Exterior wall clearance validation exists via `allowed_bounds`/`validate_walls_against_boundary` but is not exposed as a user-facing phase