# Multistorey Layouts & Staircases

**Purpose:** Coordinate multiple floors with inter-floor connections, and plan/export stairs per floor (straight or other kinds) with riser/tread/landing geometry.

## Implementation paths
- `archai/layout/multistorey.py` — `plan_building(floors, connections)`
- `archai/layout/staircase.py` — `plan_stair(height_ft, *, kind='straight', width_ft=3.5, max_riser_ft=7/12, tread_ft=10/12, landing_ft=None, origin=(0,0))`
- `archai/layout/staircase_export.py` — `draw_stair(msp, stair, *, layer='STAIRS')`, `export_floor_stairs(base_path, output_path, building, floor_id)`
- `archai/layout/structural_geometry.py` — `build_structure(...)` per floor
- `archai/layout/structural_pipeline.py` — `plan_structure(...)`
- `archai/layout/structural_export.py` — `export_structural_dxf(...)`

## Entry points
- `multistorey.py:plan_building()` — coordinates floors and connections into a building model
- `staircase.py:plan_stair()` — computes stair geometry per floor
- `staircase_export.py:export_floor_stairs()` — exports stairs per floor to DXF

## Dependencies
- `staircase.py` → `staircase_export.py` (drawing)
- `structural_geometry.py`/`structural_pipeline.py`/`structural_export.py` for per-floor structure
- `multistorey.py` coordinates floors; stair export consumes a building + floor id

## Shared contracts
- Stair defaults: width 3.5 ft, max riser 7/12 ft, tread 10/12 ft, kind `'straight'`, optional landing
- Building model: `floors` + `connections` describe inter-floor relationships
- Stair export layer `STAIRS`; per-floor export keyed by floor id

## Known limitations
- Multistorey support is deferred per the research report (`FLOORPLAN_RESEARCH_REPORT.md`); support here is module-level, not integrated into the floorplan generator
- No code-level fire/life-safety or egress verification across floors