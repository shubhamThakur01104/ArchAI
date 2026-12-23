# ArchAI ICM Root Map

**Purpose:** Single routing entry point for all natural-language requests. Canonical: `G:\Architect\ArchAI\.icm\ROOT_MAP.md`

---

## Mandatory Startup

Read **only this file** at session start. Load other ICM docs only when the request makes them relevant:

| Trigger | Load |
|---------|------|
| "Explain/Implement/Debug [feature]" | `.icm/context/<feature>.md` + source files it names |
| Roadmap, continuation, status/blockers | `.icm/PROGRESS.md` |
| Shared architecture, cross-feature contracts, decisions | `.icm/SYSTEM_KNOWLEDGE.md` |
| "Prepare requirements" / "Design the architecture" / new feature idea | `.icm/workflows/requirements_to_architecture/CONTRACT.md` |
| Comparative/technological research | `.icm/research/FLOORPLAN_RESEARCH_REPORT.md` |
| CAD asset catalog lookup | `.icm/ASSET_MAP.md` + `assets/catalog.json` |

Never load broad source trees (`archai/**/*.py`) for ordinary explanation — feature context documents name exact files.

---

For architectural knowledge consolidation, rule integration or planning quality audits, load `architectural_knowledge/KNOWLEDGE_MAP.md`, then relevant source references and `CODE_AUDIT.md`. These references are inactive and do not override approved rules.

## Mandatory Development Rules

@./.icm/DEVELOPMENT_RULES.md

For architectural generation and debugging, read `.icm/ARCHITECTURAL_RULES.md` and relevant entries in `.icm/LESSONS_LEARNED.md`.

## Routing Table

| User Request | Required Context | Optional | Output |
|--------------|------------------|----------|--------|
| "Explain the project" / "Overview" | `SYSTEM_KNOWLEDGE.md` | `PROGRESS.md` | Terminal response |
| "What should I work on next?" | `PROGRESS.md` | `SYSTEM_KNOWLEDGE.md` (unresolved) | Terminal response |
| "I have a new feature idea" | This map, `SYSTEM_KNOWLEDGE.md` | — | `requirements.md` (`draft`) |
| "Research a solution" | `SYSTEM_KNOWLEDGE.md`, relevant code | Research report | Research notes in chat |
| "Prepare requirements" | This map, `CONTRACT.md` (Input), `SYSTEM_KNOWLEDGE.md` | Existing requirements | `requirements.md` (`draft` → `awaiting_approval`) |
| "Design the architecture" | `requirements.md` (`approved`), `CONTRACT.md`, `SYSTEM_KNOWLEDGE.md` | Relevant code | `architecture.md` (`draft` → `awaiting_approval`) |
| "Implement an approved feature" | `architecture.md` (`approved`), `context/<feature>.md` | `requirements.md` | Code changes in `archai/`, `tools/`, `agent.py` |
| "Debug this problem" | `context/<feature>.md`, relevant code | `SYSTEM_KNOWLEDGE.md`, `PROGRESS.md` (blockers) | Fix in place; update `SYSTEM_KNOWLEDGE.md` if a new constraint is found |
| "Review the code" | Changed files (git diff) | `SYSTEM_KNOWLEDGE.md` | Terminal findings |
| "Run tests" | `tests/`, `requirements.txt` | — | Terminal output |
| "Continue previous work" | `PROGRESS.md` (last state) | `context/<feature>.md` | Resume from documented state |
| "Explain [feature]" | `context/<feature>.md` → exact source files | — | Terminal response with file paths |
| "Implement [feature]" | `context/<feature>.md` → source | `SYSTEM_KNOWLEDGE.md` if contract changes | Code changes in named files |
| "Debug [feature issue]" | `context/<feature>.md` → named code | `SYSTEM_KNOWLEDGE.md` | Fix in named source file |

---

## Feature Index

Load only context documents relevant to the request. Context filenames below are relative to `.icm/context/`; source paths are repository-relative.

| Feature | Context doc | Core module |
|---------|-----------|-------------|
| `/architect` / `/developer` mode selection | `agent-ai-tools.md` | `.claude/skills/architect/SKILL.md`, `.claude/skills/developer/SKILL.md` |
| Claude Code architectural workflow / MCP | `agent-ai-tools.md` | `tools/mcp_server.py` |
| AI agent + tool integration | `agent-ai-tools.md` | `agent.py`, `tools/registry.py` |
| Architectural knowledge | `requirements-constraints.md` | `tools/design_knowledge.py`, `design_knowledge/README.md` |
| Client family and budget programme | `requirements-constraints.md` | `archai/homeai/client_planning.py` |
| Ventilation screening | `openings-entrances.md` | `archai/layout/ventilation_analysis.py` |
| Requirements interview and approval | `requirements-constraints.md` | `tools/requirements_interview.py`, `agent.py` |
| Feasibility and alternatives | `requirements-constraints.md` | `tools/layout_alternatives.py` |
| Automatic correction | `requirements-constraints.md` | `tools/design_correction.py` |
| Project memory and revisions | `requirements-constraints.md` | `tools/project_memory.py`, `tools/design_revision.py` |
| Unified project generation | `drawing-exports.md` | `tools/unified_project.py` |
| Residential access planning policy | `circulation-accessibility.md` | `archai/homeai/planning_rules.py` |
| Architectural rule verification | `geometry-validation.md` | `archai/layout/rule_verification.py` |
| Requirements & constraints | `requirements-constraints.md` | `archai/homeai/constraint_schema.py` |
| Layout solver & topology | `layout-solver-topology.md` | `archai/layout/solver.py`, `topology_generator.py` |
| Universal plot geometry | `walls-setbacks-spacing.md` | `archai/homeai/plot_geometry.py` |
| Walls, setbacks, room spacing | `walls-setbacks-spacing.md` | `archai/layout/wall_generator.py` |
| Geometry validation | `geometry-validation.md` | `archai/layout/validator.py` |
| Circulation & accessibility | `circulation-accessibility.md` | `archai/layout/drawing_intent.py`, `archai/layout/circulation_analysis.py` |
| Doors, windows, entrances | `openings-entrances.md` | `archai/layout/drawing_intent.py`, `archai/layout/door_placement.py`, `archai/layout/window_placement.py`, `archai/layout/entrance_placement.py` |
| Furniture & collision | `furniture-collision.md` | `archai/layout/furniture_placement.py`, `archai/layout/furniture_assets.py` |
| Drawing pipeline & exports | `drawing-exports.md` | `drawing_pipeline.py`, `svg_export.py`, `dxf_export.py` |
| CAD asset catalog and loader | `.icm/ASSET_MAP.md`, `assets/catalog.json` | `archai/layout/asset_loader.py` |
| Electrical systems | `electrical-systems.md` | `archai/layout/electrical_*.py`, `service_assets.py` |
| Plumbing systems | `plumbing-systems.md` | `archai/layout/plumbing_*.py`, `service_assets.py` |
| Structural systems | `structural-systems.md` | `structural_*.py`, `staircase*.py` |
| Multistorey layouts | `multistorey-staircase.md` | `archai/layout/multistorey.py` |
| Quantity & cost estimation | `estimation-quantity.md` | `quantity_estimation.py`, `estimation_pipeline.py`, `cost_estimation.py` |
| Exterior elevation | `drawing-exports.md` | `archai/layout/elevation.py`, `tools/elevation_generator.py` |
| LibreCAD integration | `librecad-integration.md` | `tools/cad_tools.py` |

---

## Record maintenance
After each completed change, update the relevant existing context with purpose, exact source paths, entry points, dependencies, contracts and verification status. Update PROGRESS.md with commit/evidence and remaining blockers; record recurring defects in LESSONS_LEARNED.md. Update this index when routing changes. Distinguish source inspection, runtime testing and LibreCAD visual acceptance. Never create duplicate maps or claim tests ran without evidence.

## Output Convention & Placement

Generated DXF/SVG/JSON / reports → `output/<NN>_<type>_<plot>_<facing>/` (managed by `tools/floorplan_generator.py`). Standalone DXF / single-room test files → `output/` root or legacy `output/floorplans/`. Preserve `output/.projects/` during cleanup; confirmed design knowledge lives in `design_knowledge/.compiled/`. Keep the root free of temporary/diagnostic/duplicate files. Do not modify solver logic, architectural behavior, or unrelated functionality.

---

## Workflow Entry Points

| Workflow | Trigger | Entry File | Approval Required |
|----------|---------|------------|-------------------|
| Requirements → Architecture | "Prepare requirements" or "I have a new feature idea" | `.icm/workflows/requirements_to_architecture/CONTRACT.md` | Yes (2 checkpoints) |

**All other requests** route to interactive chat with selective context loading — no workflow overhead.

### Additional planning entry points
- Vastu and alternative scoring: `archai/homeai/vastu.py`, `archai/homeai/layout_scoring.py`, `tools/layout_alternatives.py`; context `requirements-constraints.md`.
- Outdoor and future reservations: `archai/homeai/site_program.py`; context `requirements-constraints.md`.

- Configurable rule evaluation: `archai/homeai/rule_engine.py`; persistence and retirement: `tools/design_knowledge.py`; context `requirements-constraints.md`.

- Daylight/solar screening: `archai/homeai/daylight_solar.py`; context `openings-entrances.md`.

- Climate-sensitive design and seasonal wind screening: `archai/homeai/climate_intelligence.py`; context `openings-entrances.md`.

- Accessibility and disaster resilience: `archai/homeai/accessibility.py`, `archai/homeai/hazard_resilience.py`; context `requirements-constraints.md`.

- Construction feasibility and evidence screening: `archai/homeai/construction_feasibility.py`; context `requirements-constraints.md`.

- Conceptual structural grid and opening coordination: `archai/homeai/structural_planning.py`; context `requirements-constraints.md`.

- Central planning orchestration and domain adapters: `archai/homeai/planning_coordinator.py`, `archai/homeai/planning_adapters.py`; context `requirements-constraints.md`.

- Shared project input normalization: `archai/homeai/project_model.py:prepare_project`; central entry `planning_adapters.evaluate_project`; context `requirements-constraints.md`.

- Location evidence and hazard inputs: `archai/homeai/location_intelligence.py:assess_location`; integration `planning_adapters.evaluate_project`; context `requirements-constraints.md`.

- Conflict review / priority: `archai/homeai/conflict_resolution.py:resolve_conflicts`; area/budget screening: `design_feasibility.py:assess_feasibility`; candidate program review: `planning_alternatives.py:review_alternatives`. Context: `.icm/context/requirements-constraints.md`.

- Automatic normalized constraint conflicts: `archai/homeai/conflict_detection.py:detect_conflicts`; bounded dimension proposals: `archai/homeai/alternative_generation.py:generate_alternatives`. See requirements-constraints context.

- Solver-neutral constraint compilation: `archai/homeai/solver_constraints.py:compile_constraints`; candidate ranking and selection: `archai/homeai/candidate_selection.py`. Context: requirements-constraints.

- Independent candidate geometry/access validation: `archai/homeai/trusted_candidate_validation.py:validate_candidate`; context requirements-constraints.

- Opt-in production solver bridge: `archai/homeai/production_solver_adapter.py:solve_program`; context `layout-solver-topology.md`.

- Multiobjective candidate comparison: `archai/homeai/multiobjective_optimization.py:optimize_candidates`; context `layout-solver-topology.md`.

- Bounded layout proposal generation: `archai/homeai/intelligent_candidate_generation.py:generate_candidates`; context `layout-solver-topology.md`.

- Opt-in intelligent planning pipeline: `archai/homeai/intelligent_planning_pipeline.py:plan_candidates`; context `layout-solver-topology.md`.

- Opt-in agent planning commands: `agent.py:ArchAIAgent.chat`, `tools/intelligent_planning_session.py:IntelligentPlanningSession.command`; context `layout-solver-topology.md`.

- Selected conceptual CAD export: `tools/approved_candidate_export.py:export_selected_candidate`; `/planning export CODE` via planning session; context `layout-solver-topology.md`.

- Architect-controlled room dimensions and MCP input validation: `tools/mcp_server.py:review_room_dimensions`, `RequestInput`, `RoomInput`; context `agent-ai-tools.md`.

- Functional pre-layout screening: `archai/homeai/functional_review.py:assess_functions`, `candidate_cost`; exposed by `tools/mcp_server.py:review_room_dimensions`; context `agent-ai-tools.md`.

- Read-only solver diagnostics for dimension alternatives: `tools/geometry_review.py:review_geometry`, MCP `review_room_dimensions` optional geometry_labels; context `agent-ai-tools.md`.

- Placed functional diagnostics: `archai/homeai/placed_functional_review.py:assess_placed` via MCP geometry review; context `agent-ai-tools.md`.

- Conceptual vehicle straight approach and stair lower landing access: `archai/layout/access_geometry.py`, called by placed functional review.

- Cross-schedule advisory ranking: `archai/homeai/architect_ranking.py:compare_proposals`, MCP `review_room_dimensions` optional ranking_weights; context `agent-ai-tools.md`.

- Exact conceptual candidate persistence and approval: `tools/candidate_snapshot.py`, `tools/mcp_server.py:approve_candidate_locally`, `generate_approved_floorplan(snapshot_id=...)`; exporter `tools/approved_candidate_export.py`. Context agent-ai-tools.md.

- Advisory independent realized geometry audit: `archai/layout/shapely_validation.py:audit_geometry`; context `walls-setbacks-spacing.md`.

- FloorPlanner CC0 reuse: `assets/floorplanner/furnishings.json` contains 11 upstream SVGs with blob provenance; `archai/layout/floorplanner_assets.py:render_native_symbol` converts restricted rect/line/circle/ellipse outlines (curves approximated as polylines), inches to feet, 0/90 rotation, native footprint matching and bounds checks. `furniture_assets.py` uses this after existing CAD candidates and before procedural fallback. No GUI dependency, optimizer changes or full library import. Runtime and LibreCAD verification pending; feature branch only.

- Furniture geometry diagnostics: `archai/layout/furniture_geometry.py:audit_furniture` (7b39543), integrated in drawing_pipeline (523c973) as furniture_geometry_audit. Checks room containment, symbol footprint alignment, wall and furniture overlaps, existing 0.5 ft packing clearance, doorway approach and conservative swing envelopes. No optimizer or placement changes; not actual imported outline or continuous circulation verification. Runtime pending; feature branch only.

- Shared service routing foundation: `archai/layout/service_routing.py:route_service` (6330a61). Existing Shapely + heapq Dijkstra on bounded orthogonal visibility grid, explicit rectangular designer corridors/obstacles, clearance, 10,000 node cap, unresolved results and final line containment. Single plane only; obstacle boundary contact allowed at specified clearance; no automatic penetrations, elevations, hydraulic or electrical design. Standalone implementation; production integration and runtime verification pending. No new dependencies. External engineering library evaluation remains pending.

- Cross-service audit: `archai/layout/service_clashes.py:audit_service_clashes` (84e36e4) compares supply/drainage/electrical route pairs for projected overlap/contact and optional designer centerline separation. Reports nearest points, incomplete routes and potential conflicts; no physical/elevation certification or rerouting. Also corrected drainage routing to use explicit drain_origin (7d11b7e), missed in prior endpoint change. Standalone API; runtime and joint pipeline/DXF integration pending. Next integrate opt-in route reports and exports. No new dependencies.

- Plumbing/electrical integrated into dev via PR #8 (79b4a36); runtime and LibreCAD verification pending.

## Elevation branch integration (historical implementation notes)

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

Merge reconciliation: implementation retained; runtime and visual verification pending. 3D and rendering remain on hold.

## Structural branch integration (historical implementation notes)

- Structural site hazard intake `structural_site_review.review_site_hazards` (377fdec): mandatory roadmap requirement for location-specific earthquake, landslide, flood, cyclone, snow and subsidence evidence; unknown remains unknown, no automatic safety or sizing, geotechnical/site suitability review required. Live authoritative data and pipeline integration pending. `structural_coordination.audit_structural_coordination` (779cc9e) adds standalone Shapely column/opening overlap and optional survey containment screening; no beam elevation verification. Local candidate optimization and integration pending. No tests or DXF generation; dev/master unchanged.

- Foundation screening (7a641ef): `archai/layout/structural_foundation.py:screen_foundations` maps explicit base support reactions to isolated footing footprints, service combinations and additional downward loads; gross average pressure comparison only with sourced allowable gross pressure. Flags overlap, missing footings, eccentric geometry, survey/envelope conflicts and uplift review. Mandatory site hazard intake; no automatic sizing, settlement, slope stability, eccentric bearing or engineering approval. Runtime pending; next structural DXF integration and equilibrium review. Dev/master unchanged.

- Structural drawing package (1b37ef7): structural_package.export_structural_package coordinates explicit floor geometry and realized openings, optional survey, mandatory site hazard evidence, then exports separate editable floor DXFs via existing structural_export (3b078bf dark layer colors and bounded review notes). Fresh output folder, geometry conflict gate, no source overwrite. No analytical diagrams, independent base correspondence or atomic rollback; runtime and LibreCAD pending. Next source integration review and equilibrium screening. Dev/master unchanged.

- Structural workflow (e74c557), equilibrium (34340d8/faef4f1): structural_workflow.review_structural_project connects explicit floor geometry coordination, multistorey frame, gravity ledger, PyNite and optional DXF package. Global force/moment balance per combination includes nodal forces/couples, exact integrated full-length linear distributed loads and reactions; failed equilibrium flags analysis and blocks workflow drawing export. Foundation screening remains separate; no automatic sizing, lateral hazard analysis, production tool integration or numerical benchmark. Source only; runtime pending. Dev/master unchanged. Next bounded source corrections and runtime acceptance handoff.

Merge reconciliation: runtime and engineering verification pending.

Read **this file** at session start. Load other ICM docs selectively. For development, implementation, debugging or review, also read DEVELOPMENT_RULES.md, ARCHITECTURAL_RULES.md and relevant LESSONS_LEARNED.md entries before changing code; read PROGRESS.md for current state. After each completed development task, update applicable permanent knowledge and progress per DEVELOPMENT_RULES.md.
## Permanent Knowledge Routing
| Knowledge | Canonical file |
|---|---|
| Residential design requirements and acceptance criteria | `.icm/ARCHITECTURAL_RULES.md` |
| Engineering and development rules | `.icm/DEVELOPMENT_RULES.md` |
| Defects, root causes, rejected approaches and verification evidence | `.icm/LESSONS_LEARNED.md` |
Use rule IDs in feature context and reports; do not duplicate rule text. New constraints discovered during debugging belong in the applicable rulebook; shared architecture contracts remain in SYSTEM_KNOWLEDGE.md.
| "Debug this problem" | `context/<feature>.md`, relevant code | `SYSTEM_KNOWLEDGE.md`, `PROGRESS.md` (blockers) | Fix in place; update applicable rulebook, lessons and progress; update `SYSTEM_KNOWLEDGE.md` for shared contracts |
