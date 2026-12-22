# Drawing Pipeline & Exports (DXF/SVG/HTML)

**Purpose:** Orchestrate the full architectural drawing pipeline (rooms → walls → openings → furniture → analysis) and export to DXF, SVG, and HTML; verify DXF geometry and assess drawing quality.

## Implementation paths
- `archai/layout/drawing_pipeline.py` — `build_drawing(plot_width, plot_length, rooms, output_dir, *, entrance_room, road_side, connections, window_requests, furniture_requests=(), private_rooms=(), ensuite_owners=None, allowed_bounds=None, max_attempts=12, passage_ft=2.5, grid_ft=0.25)`
- `archai/layout/dxf_export.py` — `export_layout_dxf()`, `verify_dxf_geometry()`, `draw_rectangle()`, `draw_wall_outlines()`, `draw_dimension()`, `draw_room()`, `configure_document()`
- `archai/layout/svg_export.py` — `render_svg()`, `export_layout_svg()`, `export_layout_html()`
- `archai/layout/drawing_quality.py` — `evaluate_drawing(report, plot_width, plot_length, *, window_required=())`
- `archai/layout/architectural_symbols.py` — `draw_door()`, `draw_window()`, `draw_furniture()`, `draw_electrical()`, `draw_plumbing()`, `draw_route()`, `draw_north_arrow()`, `Symbol`
- `tools/dxf_generator.py` — `create_room_dxf()`, `calculate_area()`, `TOOL_SPECS` (legacy single-room tool)
- `main.py` — single-room DXF generator with dimension styles

## Entry points
- `drawing_pipeline.py:build_drawing()` — end-to-end pipeline; writes DXF/SVG/HTML and a report
- `dxf_export.py:export_layout_dxf()` — DXF export with optional walls/bounds; `verify_dxf_geometry()` validates the produced file
- `svg_export.py:export_layout_svg()` / `export_layout_html()` — SVG and HTML export
- `dxf_generator.py:create_room_dxf()` — legacy single-room DXF tool path

## Dependencies
- `solver.py` (rooms) → `drawing_pipeline.py`; `drawing_pipeline.py` → `wall_generator.py`, `door_placement.py`, `window_placement.py`, `entrance_placement.py`, `furniture_*.py`, `dxf_export.py`, `svg_export.py`, `circulation_analysis.py`, `drawing_quality.py`
- `ezdxf` (DXF), `numpy` (geometry); `fonttools`/`matplotlib` (HTML/SVG assets per `requirements.txt`)

## Shared contracts
- Outputs in feet; `allowed_bounds` optional; `max_attempts` governs placement retries
- DXF verification re-reads the file and checks room geometry against expectations
- Drawing quality gate evaluates reports before finalizing; window requirements configurable
- Legacy `dxf_generator.py` is a separate single-room tool, not the multi-room pipeline

## Known limitations
- Visual preview is basic SVG/HTML export, not an interactive viewer
- DXF annotation refinements implemented; actual readability and units require LibreCAD verification
- `main.py` generates a single-room drawing only, not multi-room
## Unified project package
- tools/unified_project.py: generate_project_package(request, options=None) calls existing engines with one source folder and reports partial completion. Agent package approval generates base first; subsequent service tools require explicit inputs. Initial manifest is not automatically updated by standalone calls.

## Architectural rule verification
- `archai/layout/rule_verification.py:verify_architectural_rules()` adds scoped pass/fail/unverified diagnostics to drawing report; known violations require review and block unified downstream generation. Checks are model-level, not a DXF visual audit or local code certification.

Verification: standalone DXF export passed in reported pre-fix run; full generation pending after stabilization. Legacy main.py restored in 4ac275c.

- Elevation development (feature/elevation-design from dev): existing single-storey orthographic engine and saved-floorplan tool retained. `archai/layout/elevation_levels.py` (7d19522) builds explicit ground/plinth/clear-wall/slab/roof/parapet datum schedule for 1–10 storeys and resolves local opening heights to absolute elevations. No inferred dimensions, terrain, sloped roof or code approval; door sill at floor datum only. Next common-origin multistorey projection and DXF integration. No tests, DXF, dependencies or dev/master changes. Construction quantity/cost estimation on HOLD pending architect discussion.

- Multistorey elevation (c01578d): `archai/layout/elevation_multistorey.py:plan_multistorey_elevation/plan_all_elevations` reuse existing orthographic projection and vertical schedule, preserve common plan origin and floor offsets, qualify opening IDs, report omitted side openings, add projected slab/plinth/parapet bands. Caller must verify shared plan coordinates; bands are wall-span proxies, no full 3D occlusion or structural verification. Existing single-storey interface unchanged. Next roof geometry and multistorey DXF exporter. Source only, no tests/DXF/dependencies; dev/master unchanged.

- Roof geometry: `archai/layout/elevation_roof.py:build_roof/project_roof` (94a1ecc) flat/shed/gable/hip rectangular zero-thickness surfaces, explicit pitch/overhang/ridge axis, projected edges and silhouette. Optional roof_options integrated in multistorey elevation (caac9ab), common origin includes overhang and total height includes roof peak. Uses top-storey bounding rectangle (may bridge irregular footprint); hidden edges, actual roof thickness, framing, drainage, site/setback and climate verification pending. Pitched roof with parapet rejected. Next facade components and DXF export. Source only, no tests/DXF/dependencies or dev/master changes.

- Facade component library (b794332): `archai/layout/facade_components.py:build_component/place_component/project_component` provides 12 parametric rectangular-solid component types, explicit dimensions/member spacing, global x,height,z placement for four sides and own-side 2D projection. Balcony uses solid parapet-like sides; pergola is simplified parallel rectangular members. No automatic placement, attachment, opening/setback/clash or structural checks, no hidden-line removal. Next facade coordination and integration into multistorey models/export. Source only, no tests/DXF/dependencies or dev/master changes.

- Facade placement (daf50b1): `archai/layout/facade_placement.py:propose_facade_components` bounded greedy preferred/edge/center anchors on explicit signed facade spans, fixed bottom elevation, global solid overlap checks against supplied opening/structural keepouts and prior components, rectangular envelope and optional survey containment. Unresolved requests reported; balconies deliberately withheld pending access/support coordination. Caller must supply verified spans and keepouts; no exhaustive search, automatic extraction, attachment or safety approval. Next style proposals and multistorey integration. Source only, no tests/DXF/dependencies or dev/master changes.

- Style proposals (437f1e9): `archai/layout/facade_styles.py:propose_style_options` five illustrative recipes (modern/minimalist/traditional/luxury/economical), independent placement runs using explicit designer dimensions and span targets, missing inputs and unresolved components reported. Economical is a simple recipe only, not cost estimation. No automatic target extraction, aesthetic ranking, materials/rendering or safety approval. Next climate-aware advisory rules and multistorey integration. Source only, no tests/DXF/dependencies or dev/master changes.

- Location-aware elevation review (16475c2): `archai/layout/elevation_climate.py:review_elevation_climate` ten climate/hazard categories, explicit location and evidence status/source/ISO assessment date, unknown conditions reported, roof and component review actions. Advisory only; no live data, freshness verification, solar/thermal simulation, automatic design changes or engineering approval. Standalone; shared structural hazard and elevation workflow integration pending. Next multistorey DXF exporter. Source only, no tests/DXF/dependencies or dev/master changes.

- Multistorey DXF export (77e7db7): `archai/layout/elevation_export.py:export_multistorey_elevation/export_elevation_set` reuses feet/native dimensions, wall union outlines, separate dark/adaptive CAD layers, openings, slabs/plinth/parapet, roof projected edges, legacy and explicitly coordinated own-side facade components, datum labels and overall extents. Four separate cardinal DXFs, new paths only, in-memory audit gate. No hidden-line removal, cross-side component visibility, atomic package rollback or runtime verification. Next parametric 3D integration. Source only, no tests/DXF/dependencies or dev/master changes.

- Parametric 3D geometry (c120b5f): `archai/layout/building_3d.py:build_building_3d/export_building_3d` explicit uncut wall extrusion and volumetric opening subtraction, common vertical schedule, explicit rectangular slab/plinth footprints and slab holes, optional explicit roof footprint and facade solids. DXF 3DFACE export maps x,height,z to x,z,height, feet and separate layers, new path and audit gate. No native BIM solids, watertight mesh, parapets/stairs/foundations, facade clash verification or realistic rendering. Opening inputs must already be realized and verified; slab holes checked against current storey walls only. Next optional rendering adapter and final workflow integration. Source only, no tests/DXF/dependencies or dev/master changes.

- User scope decision: internal realistic rendering removed from elevation roadmap; generate editable 3D files for manual Blender import/rendering. No mandatory Blender dependency, camera/lighting/render engine implementation. Replace milestone 11 with Blender-compatible model export (format to be selected and verified), then final integration. Existing 3DFACE DXF retained; Blender import compatibility not verified. Cost estimation remains HOLD.

- Superseding scope: 3D generation, Blender export and rendering HOLD; preserve existing 3D source, no mandatory 3D workflow. Cost estimation HOLD. Active 2D integration (6996642): `tools/elevation_package.py:generate_elevation_package` loads 1–10 solved saved floorplans, checks room DXF parity and reconstructed opening bounds, explicit vertical dimensions, four cardinal elevations, optional roof and one selected facade style, climate advisory, separate DXFs and JSON report. No solver rerun. Caller supplies common registration and facade spans/keepouts; wall reconstruction is not measured DXF geometry. Agent registration, source review, package rollback and runtime/LibreCAD verification pending. Next review and stabilization, not new 3D features.

- Stabilization: corrected east/west horizontal viewer orientation consistently in elevation, multistorey, roof, facade component transforms and placement (e26032e through dd24494); positive plan z is north, reverse north/west. Package TOOL_SPEC and explicit multi-floor alignment confirmation (a9dbb6b), conversational agent registration and approval instructions (e3b2f81). Alignment is caller confirmation, not measured verification. Facade options remain Python-only until safe automatic extraction/schema; package rollback and runtime/LibreCAD verification pending. Source only; 3D/rendering/cost HOLD; no solver or dev/master changes.

- Stabilization batch 2: `archai/layout/facade_targets.py:derive_facade_inputs` (2a62abf) derives signed visible spans, global facade planes, conservative exterior opening keepouts and one preferred target per style component on selected side/storey. Explicit component sizes and access clearance required; longest fitting span heuristic, no exhaustive search or structural verification. Optional Python package `automatic_facade` integration (b69b8cb), explicit allowed bounds required. Agent schema, source compatibility review, wall/structural clash completeness and runtime verification pending. No tests, DXFs, dependencies, solver or dev/master changes; 3D/rendering/cost HOLD.

- Stabilization batch 3 (52e9f5b): automatic_facade tool schema exposes style/side/storey/component sizes/access clearance/allowed bounds; agent asks explicit inputs. Package uses TemporaryDirectory under output, exports all four DXFs and JSON before renaming staged directory to final unique path; normal exceptions clean staging, abrupt termination may leave staging. Standalone export_elevation_set unchanged. Final compatibility and clash review plus runtime/LibreCAD verification pending. No tests or sample outputs, no new dependencies, no solver/dev/master changes. 3D/rendering/cost HOLD.

- Final source review pass: package rejects positive-volume facade intersections with reconstructed walls across all storeys and reports missing style inputs/unresolved placement reasons (d546c0c). Conservative uncut wall check, contact allowed; slab/roof/structural attachment and survey completeness not certified. Reviewed elevation package, roof, climate and target contracts; runtime import/schema, source DXF parity, staging cleanup and visual verification remain required. Stop new feature work; hand off bounded local testing on this branch. 3D/rendering/cost HOLD; no tests, sample DXFs, dependencies or solver/dev/master changes.
