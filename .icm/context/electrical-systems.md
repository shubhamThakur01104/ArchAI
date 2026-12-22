# Electrical Systems

**Purpose:** Plan electrical networks (fixtures, board/circuit layout), place fixtures and wall-mounted electrical (switches/sockets), and export electrical overlays to DXF.

## Implementation paths
- `archai/layout/electrical_network.py` — `plan_network(rooms, fixtures, board_room, board_origin)`
- `archai/layout/electrical_placement.py` — `place_electrical(rooms, *, light_area_ft2=100, fan_rooms=())`
- `archai/layout/electrical_export.py` — `export_electrical_dxf(base_path, output_path, fixtures, network, *, show_associations=False)`
- `archai/layout/electrical_pipeline.py` — `build_electrical_plan(drawing_report, *, board_room, board_origin, ...)`
- `archai/layout/wall_electrical.py` — `place_wall_electrical(rooms, openings, furniture=(), *, socket_requests=None, switch_rooms=(), clearance_ft=0.5, grid_ft=0.25)`
- `archai/layout/architectural_symbols.py` — `draw_electrical()`, `draw_route()`

## Entry points
- `electrical_network.py:plan_network()` — builds circuit/network model
- `electrical_placement.py:place_electrical()` — places fixtures by lighting area and fan rooms
- `wall_electrical.py:place_wall_electrical()` — wall-mounted sockets/switches with clearances
- `electrical_export.py:export_electrical_dxf()` — writes electrical overlay DXF

## Dependencies
- `drawing_pipeline.py` report / rooms + wall data → placement and network planning
- `opening_geometry.py` openings → wall electrical placement
- `architectural_symbols.py` for symbol drawing; `dxf_export.py` base geometry for overlay export

## Shared contracts
- Light area default 100 sq ft; fixture placement respects openings and clearances (0.5 ft default; grid 0.25 ft)
- Wall electrical respects openings and furniture; optional socket/switch requests
- Export supports showing associations between fixtures and circuits

## Known limitations
- Electrical plan is not yet integrated as a first-class floorplan-generator phase (workflow Phase 10-style)
- No code-level compliance verification for electrical codes (load calculations, breaker sizing beyond network model)

## CAD asset rendering
`archai/layout/service_assets.py:ServiceAssetRenderer.electrical` called by electrical exporter. Explicit architectural fixture classification and plan-view orientation required; schematic relays/breakers excluded. Uniformly fit existing marker envelope, fallback to procedural symbols, export.asset_rendering diagnostics. Board and associations unchanged. Imported nested entities may retain source layers. Runtime and visual checks pending.

- Shared service routing foundation: `archai/layout/service_routing.py:route_service` (6330a61). Existing Shapely + heapq Dijkstra on bounded orthogonal visibility grid, explicit rectangular designer corridors/obstacles, clearance, 10,000 node cap, unresolved results and final line containment. Single plane only; obstacle boundary contact allowed at specified clearance; no automatic penetrations, elevations, hydraulic or electrical design. Standalone implementation; production integration and runtime verification pending. No new dependencies. External engineering library evaluation remains pending.

- Electrical routing (660a57f): `electrical_network.py:plan_electrical_routes` uses shared route_service for up to 80 supply/control associations, validates IDs, supply completeness and same-room switch control. Explicit designer circuit_assignments and load_watts produce connected-load summaries with missing values retained as unknown; no automatic circuit sizing. Reports unresolved routes, controls and circuits, summed and unique projected lengths. Reserved board ID rejected in legacy plan_network. Standalone API, no production forwarding/export yet. No conductor topology, elevations, protection, voltage drop or wet-zone approval. No runtime tests/new dependencies. Next cross-system projected clash audit.
