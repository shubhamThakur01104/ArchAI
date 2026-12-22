# Plumbing Systems

**Purpose:** Build plumbing networks (tanks, drains, supply/return routes), place fixtures respecting openings/furniture/approach clearances, and export plumbing overlays to DXF.

## Implementation paths
- `archai/layout/plumbing_network.py` — `build_plumbing_network(placed, plot_width, plot_length, *, tank_location, drain_location, tank_level='unspecified')`
- `archai/layout/plumbing_placement.py` — `place_plumbing(rooms, requests, *, openings=(), furniture=(), grid_ft=0.25, clearance_ft=0.5, approach_ft=2)`
- `archai/layout/plumbing_export.py` — `export_plumbing_dxf(base_path, output_path, placed, network, *, show_associations=False)`
- `archai/layout/plumbing_pipeline.py` — `build_plumbing_plan(report, plot_width, plot_length, requests, *, tank_location, drain_location, tank_level='unspecified', placement_options=None, base_path=None, output_path=None, show_associations=False)`
- `archai/layout/architectural_symbols.py` — `draw_plumbing()`

## Entry points
- `plumbing_network.py:build_plumbing_network()` — builds supply/drain network between tank and drain
- `plumbing_placement.py:place_plumbing()` — places plumbing fixtures with approach clearances
- `plumbing_export.py:export_plumbing_dxf()` — writes plumbing overlay DXF
- `plumbing_pipeline.py:build_plumbing_plan()` — orchestrates placement → network → export

## Dependencies
- `drawing_pipeline.py` report / rooms + wall data → placement; `opening_geometry.py` openings → placement
- `architectural_symbols.py` for symbol drawing; `dxf_export.py` base geometry for overlay export

## Shared contracts
- Approach clearance default 2 ft; fixture clearance 0.5 ft; grid 0.25 ft
- Tank/drain locations are explicit parameters; tank level defaults to `'unspecified'`
- Export supports showing associations between fixtures and network elements

## Known limitations
- Plumbing plan is not yet integrated as a first-class floorplan-generator phase (workflow Phase 10-style)
- No code-level compliance verification for plumbing codes (pipe sizing, slope, venting)

## CAD asset rendering
`archai/layout/service_assets.py:ServiceAssetRenderer.plumbing` called by plumbing exporter. Plan-view architectural fixtures only, native dimensions within 90–100% of reserved footprint and actual bounds validated. Schematic valves/gauges excluded. Existing procedural fallback, export.asset_rendering diagnostics. Tank, drain and logical associations unchanged. Runtime and visual checks pending.

- Shared service routing foundation: `archai/layout/service_routing.py:route_service` (6330a61). Existing Shapely + heapq Dijkstra on bounded orthogonal visibility grid, explicit rectangular designer corridors/obstacles, clearance, 10,000 node cap, unresolved results and final line containment. Single plane only; obstacle boundary contact allowed at specified clearance; no automatic penetrations, elevations, hydraulic or electrical design. Standalone implementation; production integration and runtime verification pending. No new dependencies. External engineering library evaluation remains pending.

- Cold supply routing (494ebbd): `plumbing_network.py:plan_supply_routes(network, *, corridors, obstacles=(), clearance_ft=0, max_nodes=10000)` reuses route_service for up to 40 fixture associations, validates association completeness, reports partial/unresolved paths and summed versus unique projected centerline length. Standalone opt-in network function; existing pipeline/export unchanged. No verified shared trunks, hydraulic sizing, ports or vertical connections. Runtime pending. Next drainage routing and then pipeline/export integration.

- Drainage routing (dca8483): `plumbing_network.py:plan_drainage_routes` reuses shared route_service, validates all soil/waste associations (max 40), reports unresolved fixtures and unique projected length separately by kind. Optional designer invert elevations on common datum and positive minimum slope ratios screen endpoint fall; missing inputs/zero-length paths remain unknown. No continuous invert profile, pipe sizing, verified junctions or engineering approval. Standalone network function; pipeline/export integration and runtime testing pending. Next tank/fixture connectivity and endpoint validation.

- Plumbing endpoint refinement (5098a5f): build_plumbing_network accepts optional PlotGeometry and fixture_ports keyed by placed fixture ID with supply/drain coordinates; validates full fixture footprint, tank/drain points, ports and routing corridor rectangles against survey (no service setback inference). Legacy center proxies retained and labeled; supply/drain routing uses distinct ports. Tank support/capacity, actual manufacturer ports, risers and engineering compliance unverified. Standalone network API; production option forwarding/export pending. Next electrical routing and circuit grouping. No runtime tests or new dependencies.
