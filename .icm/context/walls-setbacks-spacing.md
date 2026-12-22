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
- Setbacks/buildable envelope: `allowed_bounds` is the wall geometry mechanism; generator accepts setback inputs

## Known limitations
- `archai/homeai/geometry_engine.py:CPSolver.solve_phase_2_csp()` uses eighth-foot coordinates; `tools/floorplan_generator.py:generate_floorplan()` preserves solved geometry after a7277db removed nudging. Verify setbacks and 0.375 ft partition spacing in post-fix benchmark; runtime and visual verification pending.
## Survey polygon foundation
`archai/homeai/plot_geometry.py:PlotGeometry` accepts ordered simple polygon vertices in feet (x,z), zero-based road edge indices, north angle counterclockwise from +x, and per-edge setbacks. `rectangle`, `area_sqft`, `bounds`, `bearing_deg`, `contains_point`, `contains_footprint`, `contains_rectangle`, `describe` are available. Envelope is implicit finite-segment distance constraints; footprint contact is conservatively rejected even at zero setback. No explicit offset polygon, buildable area, solver integration or statutory validation yet. No new dependencies. Runtime verification deferred.

### Survey integration update
`PlotGeometry.buildable_grid(step_ft=0.5,max_cells=20000)` returns a conservative area lower bound and largest grid-aligned contained rectangle. `tools/floorplan_generator.py:generate_floorplan(..., site_polygon=PlotGeometry(...), site_grid_ft=0.5)` requires normalized origin, matching bounding dimensions, explicit cardinal entrance direction and no separate setbacks. Existing solver uses the contained rectangle via cardinal setbacks; drawing pipeline checks physical walls against actual polygon and DXF draws native closed survey polyline. SVG/HTML remain bounding-box previews. Road access, true polygon offset, nonrectangular building footprints, agent schema and runtime verification remain unsupported. Zero-setback contact is still conservatively excluded.


## Shapely integration — 2026-12-22
- Approved initial integration on dev: requirements commit 05729e6, plot geometry commit d80a236.
- `requirements.txt`: shapely>=2.1,<3; exact Windows/Python 3.15 and NumPy compatibility pending.
- `archai/homeai/plot_geometry.py`: GEOS distance, polygon validity, area and containment; retained per-edge finite-distance setbacks, strict footprint boundary contact rejection and grid budget. Full footprint covers predicate is stricter than previous vertex tolerance.
- No wall/opening/solver changes. Runtime, regression and LibreCAD verification pending; do not promote master. PlanScript direct replacement deferred (zero-gap adjacency and exact sizing concerns); FloorPlanner MIT code/CC0 furnishing licenses inspected. Floorplan license unverified.


## Shapely performance stabilization
- User-supplied local report for e927f7f: Python 3.15.3, Shapely 2.2.0, GEOS 3.14.1, pip check clean; 170 regression and 20 geometry checks passed, two DXFs structurally verified, user positive LibreCAD feedback. Grid timings old/new 601/2334 ms rectangle, 978/3701 ms L-shape.
- dbf3f8b caches prepared survey polygon, boundary and finite survey edges; uses one footprint boundary distance per survey edge; ordinary rectangles bypass redundant polygon validation, exceptional dimensions retain generic validation. Existing setback/contact tolerances and grid search retained. eb545c2 pins Shapely 2.2.0.
- New commits not runtime tested. Compare against e927f7f for geometry parity and timings before further integration. No solver, room layout, lobby, door rules or wall changes. Master untouched.

## Advisory realized geometry audit
`archai/layout/shapely_validation.py:audit_geometry(rooms, walls_data, *, allowed_bounds, plot_geometry=None, original_walls=None)` consumes actual generated cells, not regenerated walls. Returns status/checks/issues, advisory true, construction_approval false. Supply pre-cut wall payload for material conservation and surveyed PlotGeometry for setbacks. Does not verify opening target identity, swing, width rules or connectivity; existing validators remain authoritative. Standalone until runtime verification and production integration.

- Drawing pipeline now invokes audit_geometry on actual cut walls with original wall evidence and optional survey polygon. report.json includes geometry_audit; failures or execution errors request review without replacing existing hard gates. Missing optional survey evidence alone does not request review. No geometry or DXF rendering changes. Runtime verification pending; feature branch only.

- ad7e345 extends advisory audit with independent Shapely union/difference reconstruction of expected uncut square-corner wall material and shared partitions, checking missing/excess material, interior classification, partition bounds/ownership and thickness metadata. Defaults 0.75/0.375 ft; optional explicit thickness arguments for custom callers. Existing generator, room placement, cell IDs, DXF and hard gates unchanged. Requires original walls and realized opening payload; runtime parity and corner/T-junction benchmarks pending. This is a wall geometry verification improvement, not a replacement wall generator.

- acd8696 adds advisory opening_target_alignment: independent expected cut bounds from original target, width/offset/thickness, end material, symbol origin/rotation, compatible wall ownership/classification and optional survey setbacks. Separates conservation issue accounting from preceding wall/opening diagnostics. Existing opening placement, cut algorithm, door swing, connectivity and rendering unchanged. Does not inspect actual DXF symbol entities or certify swing clearance. Runtime verification pending; feature branch only.
