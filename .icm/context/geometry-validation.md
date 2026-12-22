# Geometry Validation

**Purpose:** Independent verification of solved layouts (dimensions, bounds, overlaps) and of wall/boundary geometry, separate from the solver's own model.

## Implementation paths
- `archai/layout/rule_verification.py:verify_architectural_rules()` — model-level ARC-001–012 diagnostics, called by `drawing_pipeline.py:build_drawing()`; unified package gates known violations.
- `archai/layout/validator.py` — `validate_layout`, `validate_room_dimensions`, `validate_bounds`, `validate_no_overlaps`
- `archai/homeai/geometry_validator.py` — independent physical geometry validation module
- `archai/layout/drawing_quality.py` — `evaluate_drawing(report, plot_width, plot_length, *, window_required=())`
- `archai/layout/door_collision.py` — `swing_bounds()`, `detect_collisions(walls_data, furniture=())`

## Entry points
- `validator.py:validate_layout(...)` — top-level layout validation
- `validator.py:validate_room_dimensions` — 0.01 ft tolerance (quarter-foot precision)
- `validator.py:validate_bounds` — rooms within plot, 0.01 ft tolerance
- `validator.py:validate_no_overlaps` — epsilon 0.01 ft
- `geometry_validator.py` — physical geometry checks (independent of solver)
- `drawing_quality.py:evaluate_drawing()` — post-generation drawing quality gate

## Dependencies
- `validator.py` ← `solver.py` results; used by `tools/floorplan_generator.py` and `archai/layout/drawing_pipeline.py`
- `door_collision.py` ← `door_placement.py` / `furniture_placement.py` openings

## Shared contracts
- All dimensions in feet; tolerances 0.01 ft; exact-match within quarter-foot precision
- Validation is independent of the solver — solver constraints do not substitute for validation
- Collision checks use opening geometry (swing bounds, furniture footprints)

## Verification status
- Prior local report: standalone DXF checks passed; full generation blocked by mirrored door pairs. Post-fix regression and LibreCAD checks pending. Rule diagnostics distinguish known violations from unverified checks.

## Known limitations
- Conceptual design mode treats architectural defaults as recommendations only; not verified for building-code compliance
- Geometry validation does not replace building-code or zoning checks

Stabilization (dev): b0f6282 records RuntimeError topology attempts and labels corridor retry attempts; c43d0ee reports actual CP-SAT status on returned results and in final spatial failure messages; exception attempts remain UNKNOWN unless status is available in the error text. 1c4fed4 removes shadowed duplicate validator helpers and restores missing north/south shared-door checks using existing tolerances. No packing constraints or search budgets changed. Previous 170/170 applies to 7fa6486 only; new runtime verification pending. T2 and seven-room MCP packing root causes remain unresolved.
