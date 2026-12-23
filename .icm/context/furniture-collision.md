# Furniture & Collision Detection

**Purpose:** Place furniture inside rooms respecting openings/clearances, optimize placement for passage and collision avoidance, and detect collisions against openings and other furniture.

## Implementation paths
- `archai/layout/furniture_placement.py` — `place_furniture(rooms, requests, *, openings=(), clearance_ft=0.5, grid_ft=0.5)`
- `archai/layout/furniture_optimizer.py` — `optimize_furniture(rooms, walls_data, requests, *, max_attempts=12, passage_ft=2.5, grid_ft=0.25)`
- `archai/layout/door_collision.py` — `swing_bounds()`, `detect_collisions(walls_data, furniture=())`
- `archai/layout/architectural_symbols.py` — `draw_furniture(...)`
- `archai/layout/drawing_pipeline.py` — `build_drawing()` accepts `furniture_requests` and runs placement

## Entry points
- `furniture_placement.py:place_furniture()` — grid-based furniture placement with clearance
- `furniture_optimizer.py:optimize_furniture()` — retry-based optimization with passage constraints
- `door_collision.py:detect_collisions()` — collision detection between furniture and openings

## Dependencies
- `solver.py` room rectangles + `wall_generator.py` wall data → placement/optimizer
- `opening_geometry.py` (openings) and `door_collision.py` (swing bounds) for constraints
- `architectural_symbols.py` for rendering; `drawing_pipeline.py` orchestrates the full flow

## Shared contracts
- Clearance default 0.5 ft; grid 0.5 ft for placement, 0.25 ft for optimization
- Passage default 2.5 ft; max 12 optimization attempts
- Furniture must respect openings (no overlap) and avoid door swing bounds; collisions are explicit results, not silent failures

## Known limitations
- Furniture placement is a separate pipeline, not yet exposed as a first-class floorplan-generator phase (Phase 10-style evaluation)
- No ergonomics/use-case models beyond placement and collision checks

## CAD furniture rendering
`archai/layout/furniture_assets.py:render_furniture(doc, placed)` is called by `drawing_pipeline.build_drawing` after existing optimization. Select residential plan-view furniture by semantic aliases, known mm units, native dimensions within 90–100% of requested dimensions and actual rotated bounds inside reserved footprint. Otherwise retain procedural symbol. Report per-item reason, asset ID and license status in `furniture_rendering`. SVG/HTML remain schematic. Current catalog has no confirmed suitable plan-view assets in inspected residential standalone entries; actual imports and visual verification pending. Rejected imports can leave unused definitions; drawings containing imported definitions require license review even if no references remain.

## Current CP-SAT and Shapely integration (2026-12-23)
Production placement uses per-room CP-SAT, not greedy/permutation search. Door candidates prioritize affected rooms (ab5fccc); local circulation failures count in score (1dd2fe0, 8d3c88a). Shapely conservative 32-segment swept sectors replace rectangular swing collision checks in door_collision, furniture_placement, drawing_pipeline and furniture_geometry (b013b7d, 5df3db6, 8d3c88a, 9967a23). swing_bounds remains for annotation and compatibility. Toilet/basin front-use zones 2/1.5 ft are conceptual defaults, not regulatory minima (7246b30); no verified fixture path or shower access yet. Wall preference inspired by Infinigen home.py at 3a33ea7191a9cece395eb572ee6136643b3c2a80, BSD-3-Clause, Princeton University; no upstream code or Blender runtime imported. Runtime and visual verification pending.
