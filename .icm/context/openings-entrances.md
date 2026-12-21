# Doors, Windows & Entrances

**Purpose:** Place and validate door, window, and entrance openings on walls — including swing geometry, collision detection, clearance/separation rules, and ensuite/ownership handling.

## Implementation paths
- `archai/layout/drawing_intent.py` — `plan_drawing_inputs()` and `_build_door_connections()` select door-ready connections from partitions and explicit ownership.
- `archai/layout/door_placement.py` — `place_doors(walls_data, connections, *, entrance_room, room_ids, private_rooms=(), ensuite_owners=None, width_ft=3.0, end_clearance_ft=0.5)`
- `archai/layout/window_placement.py` — `place_windows(rooms, walls_data, requests, *, existing_openings=(), end_clearance_ft=0.5, separation_ft=0.5, exterior_clearance_ft=1.0)`
- `archai/layout/entrance_placement.py` — `place_entrance(rooms, walls_data, entrance_room, road_side, plot_width, plot_length, *, width_ft=3.5, end_clearance_ft=0.5, existing_openings=())`
- `archai/layout/opening_geometry.py` — `intersection()`, `area()`, `subtract()`, `cut_openings()`
- `archai/layout/door_collision.py` — `swing_bounds()`, `detect_collisions(walls_data, furniture=())`
- `archai/layout/architectural_symbols.py` — `draw_door()`, `draw_window()`, `draw_furniture()`, `draw_electrical()`, `draw_plumbing()`, `draw_route()`, `draw_north_arrow()`
- `archai/layout/wall_electrical.py` — `place_wall_electrical(...)`

## Entry points
- `door_placement.py:place_doors()` — door placement per wall connection
- `window_placement.py:place_windows()` — window placement on exterior walls
- `entrance_placement.py:place_entrance()` — entrance opening placement
- `opening_geometry.py:cut_openings()` — subtracts openings from walls

## Dependencies
- `wall_generator.py` wall data → all three placement functions
- `opening_geometry.py` shared by all placements and by `furniture_placement.py`
- `architectural_symbols.py` for drawing symbols; `dxf_export.py`/`svg_export.py` for output
- `door_collision.py` for collision checks; `drawing_quality.py` for post-drawing evaluation

## Shared contracts
- Openings carry width, wall reference, rotation, and kind; `cut_openings` mutates/subtracts wall polygons
- Door defaults: width 3.0 ft (open-flow minimum 4.0 ft per `geometry_engine.py`), end clearance 0.5 ft
- Window defaults: end clearance 0.5 ft, separation 0.5 ft, exterior clearance 1.0 ft
- Entrance default width 3.5 ft; accepted boundary values as documented in circulation doc
- Openings must not overlap; collisions are detected against furniture swings

## Known limitations
- `drawing_pipeline.py:build_drawing()` integrates placement and physical cuts. Source inspected; end-to-end runtime and LibreCAD verification pending after stabilization.
- Commit f1f9d81 replaces mirrored candidate pairs with unique selected connections, public-first reachability and ownership checks. Keep `place_doors` duplicate rejection; distinguish candidate adjacency from actual openings.
- No building-code verification for egress width, sill heights, or fire-rated openings
## Ventilation screening
`ventilation_analysis.py:assess_ventilation` reports available window sides, known openable area from explicit metadata, unknowns and exhaust review. `place_windows` accepts blocked_sides; `build_drawing` accepts blocked_window_sides and opening_details. Defaults do not establish site exposure. No airflow simulation, daylight calculation, code thresholds or cross-ventilation solver constraints.

## Daylight and solar screening
`archai/homeai/daylight_solar.py:solar_position(latitude_deg,day_of_year,solar_hour)` uses apparent solar time. `assess_daylight` takes rooms, window specs, latitude, north angle, sample days/hours, optional per-window angular obstruction sectors and glazing details. Unknown obstruction/glazing data remains unknown. Direct sun samples are not daylight adequacy or heat-load estimates. Independent module; integration deferred.

## Climate intelligence
`archai/homeai/climate_intelligence.py:assess_climate` accepts climate zone, optional seasonal wind-from compass bearings, humidity percent, rainfall mm, outdoor temperature Celsius, window IDs/room IDs/cardinal sides, north angle and blocked sides. Override `profiles` to add/remove advisory recommendations or zones. Returns seasonal geometric exposure and review flags; not thermal or airflow certification. Independent module, integration deferred.
