# Quantity & Cost Estimation

**Purpose:** Estimate construction quantities (brickwork, plaster, concrete, tiling) and convert quantities to cost using rates and contingency/currency settings.

## Implementation paths
- `archai/layout/quantity_estimation.py` — `estimate_quantities(rooms, walls_data, *, wall_height_ft, opening_heights, brick_module_ft=None, tile_size_ft=None, waste_fraction=0.05, concrete=())`
- `archai/layout/estimation_pipeline.py` — `build_estimate(rooms, walls_data, *, rates, wall_height_ft, opening_heights, contingency_fraction=0, currency="INR", **quantity_options)`
- `archai/layout/cost_estimation.py` — `estimate_cost(quantities, rates, *, contingency_fraction=0, currency="INR")`

## Entry points
- `quantity_estimation.py:estimate_quantities()` — computes material quantities
- `estimation_pipeline.py:build_estimate()` — orchestrates quantities → rates → cost
- `cost_estimation.py:estimate_cost()` — applies contingency/currency

## Dependencies
- `solver.py` rooms + `wall_generator.py` walls → estimation inputs
- `opening_geometry.py` opening heights/areas → quantity deductions
- Rates are supplied by the caller (no embedded price database)

## Shared contracts
- Waste fraction default 5%; contingency fraction default 0; currency default `"INR"`
- Wall height and opening heights are required parameters; brick/tile module sizes optional
- `build_estimate` accepts `**quantity_options` forwarded to `estimate_quantities`

## Known limitations
- Estimation is a standalone pipeline, not yet integrated as a first-class floorplan-generator phase (workflow Phase 10-style)
- Rates are external inputs; no built-in material/labor price database