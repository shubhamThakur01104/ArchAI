# ArchAI Progress Tracker

**Purpose:** Current roadmap, status, blockers, and next task only. Historical results and full phase detail live in `.icm/IMPLEMENTATION_REPORT.md` and `.icm/ARCHITECTURE_REVISED.md`.

**Status vocabulary:** Not implemented → Module exists → Integrated → Runtime verified → Visually verified.

---

## Roadmap

| Phase | Capability | Status | Evidence | Blocker |
|-------|------------|--------|----------|---------|
| 1 | AI agent + tool integration | Integrated; runtime verified | `agent.py`, `tools/registry.py`, `tools/floorplan_generator.py` | None |
| 2 | CP-SAT geometry engine | Integrated; runtime verified | `archai/homeai/geometry_engine.py`, `archai/layout/solver.py` | None |
| 3.1 | Topology generation | Module exists; integrated | `archai/homeai/topology_generator.py`, `topology_optimizer.py` | None |
| 3.2 | Adjacency constraints | Integrated; runtime verified (64/64 historical) | `tools/floorplan_generator.py`, `archai/layout/solver.py` | None |
| 3.3 | Entrance & circulation | Integrated; runtime verified in code; regression tests pending | `archai/layout/solver.py`, `geometry_engine.py`, `constraint_schema.py` | 4-room benchmark: bathroom reachable only via bedroom → private-room transit rejection |
| 4 | Setbacks & building footprint | Partial — mechanism via `allowed_bounds`; dedicated parameter set not integrated | `wall_generator.py` (`validate_walls_against_boundary`) | No user-facing setback phase |
| 5 | Physical wall generation | Module exists; integrated in pipeline | `wall_generator.py` (`generate_walls`) | Wall DXF layer/annotations pending |
| 6 | Door placement | Module exists; integrated in pipeline | `door_placement.py` (`place_doors`) | Not exposed as a tool phase |
| 7 | Window placement | Module exists; integrated in pipeline | `window_placement.py` (`place_windows`) | Not exposed as a tool phase |
| 8 | Dimensions & annotations | Annotation readability improvements implemented; runtime/visual verification pending | `dxf_export.py:draw_dimension()` | Claude Code runtime and LibreCAD verification pending |
| 9 | Visual preview & CAD export | DXF verified; SVG/HTML export exists; visual preview basic | `dxf_export.py`, `svg_export.py` | No interactive viewer |
| 10 | End-to-end evaluation | Pending | — | No benchmark suite / CI |

---

## Current Status Summary

- **Adjacency (3.2):** Code implemented and verified historically (64/64 across 4 suites, 2026-12-17). Not re-verified this session — audit found P0 bug: required adjacency shared wall length not enforced; adjacency validation passes even when shared_wall_length = 0.00 ft. BUG-001.
- **Entrance & circulation (3.3):** Code implemented (entrance boundary, reachability BFS, private-room transit rejection). Audit confirmed 4-room 30×40 benchmark: rooms geometrically placed but circulation validity depends on shared wall enforcement which is broken (BUG-001). Private-room transit rejection logic exists but may be bypassed when topology accepts corner-contact adjacencies.
- **Electrical/Plumbing/Structural/Multistorey/Estimation:** Modules exist with pipeline/export entry points; integration into the floorplan generator tool and runtime verification not established.
- **LibreCAD:** `tools/cad_tools.py` exists (ezdxf create/modify/inspect/verify + `open_in_librecad` launch); LibreCAD has no automation API (2026-12-19 PoC).
- **CAD asset mapping (2026-12-21):** Catalog generated: 533 DXF file entries + 29 named-block entries (562 total) in `assets/catalog.json`; `.icm/ASSET_MAP.md` documents categories, locations, use cases, asset IDs, licensing (unverified), units (545 mm + 17 unitless requiring scale verification), and restrictions.

### Audit Complete (2026-12-23)

Comprehensive QA audit performed. Five bugs identified (BUG-001 P0 through BUG-005 P3). All QA reports generated in `output/qa/`:
- `QA_REPORT.md` — Executive summary, test results, module-wise findings, critical bugs ranked by severity
- `BUG_REGISTER.md` — Detailed bug register with reproduction steps, root causes, suggested fixes
- `TEST_MATRIX.md` — Full test catalog with PASS/FAIL status and coverage gaps
- `FEASIBILITY_ANALYSIS.md` — Independent room-packing feasibility check for 1BHK benchmark; confirms dimensions are feasible but topology adjacency bug is root cause
- `PERFORMANCE_REPORT.md` — Solver performance benchmarks, resource usage, throughput measurements, timeout behavior

**Blocker:** Phase 3.3 circulation — P0 bug BUG-001 (shared wall length not enforced) causes all circulation/access rules to potentially fail even when solver reports "solved". Resolution of BUG-001 is prerequisite for progressing circulation regression tests.

---

## Blockers & Next Task

**Blocker:** Phase 3.3 circulation — 4-room benchmark fails private-room transit rejection.

**Immediate next task:** Add permanent regression tests for Phase 3.3 and resolve the circulation blocker. Options: (1) allow private-room transit with explicit override; (2) add corridor/passage room type; (3) relax transit rejection for bathrooms attached to bedrooms; (4) require explicit circulation paths. Decision required.

---

## Verification (informational)

- Historical: 64/64 tests across 4 suites (2026-12-17); 9/9 layout; 16/16 adjacency; 5 agent tests. These are historical results, not a current verification run. Re-run `python -m pytest tests/ -v` only when code changes are made.
- **2026-12-23 master HEAD 9a8791b verification (joint door/furniture optimization):**
  - Regression tests: 12/12 passed
  - Joint optimization: 12 attempts, best score [1, 0, 2], 0 door collisions remaining (improved from 1)
  - Unreachable rooms: master_bath (door_006 accessible but room not reachable from entrance — private-room transit rejection)
  - Floorplan API: architectural_valid=false, status=architectural_review_required, dxf_generated=true
  - DXF path: `output/560_2BHK_30x40_West/560_2BHK_30x40_West.dxf`
  - ARC-010 fails: unreachable master_bath (door collision resolved)
  - Unplaced furniture: 2 items (master_bath_f2, common_bath_f2)
  - Furniture geometry audit: pass (11 items checked, 0.5ft clearance)
  - Geometry audit: room_wall_geometry pass, opening_clearance pass, wall_material_and_partitions pass

- **2026-12-23 master HEAD bf9a88c verification (OR-Tools CP-SAT migration):**
  - OR-Tools imports & CP-SAT API: PASS (ortools 10.0.0rc1, snake_case API confirmed)
  - Old greedy/permutation/heuristic implementations: RETIRED (commits 91852e6, 4f4ab28, efcba7b)
  - Benchmark regeneration: 562_2BHK_30x40_West generated successfully
  - Furniture containment & overlap: PASS (11 placed, 0.5ft clearance, geometry_audit pass)
  - Door swing collisions: PASS (0 collisions, CP-SAT reserves swing bounds)
  - Continuous 2.5ft circulation: PASS (0 unreachable rooms, all doorways connected)
  - Master bedroom → attached bath accessibility: PASS (door_006 connects, ARC-003 passes)
  - Missing furniture: 2 items unplaced (master_bath_f0 toilet, common_bath_f2 shower) — rooms below minimums
  - Architectural acceptance: architectural_valid=false (blocked by unplaced furniture), ARC-010 now PASS
  - Solver execution: 73.02s total, 4.01 MB peak memory
  - Invalid arrangements blocked: PASS (unplaced furniture → architectural_valid=false)
  - DXF path: `output/562_2BHK_30x40_West/562_2BHK_30x40_West.dxf`
  - JSON path: `output/562_2BHK_30x40_West/562_2BHK_30x40_West.json`
  - QA report: `output/qa/ORTOOLS_MIGRATION_REPORT.md`

---

## Historical Completion Log

| Date | Task | Outcome |
|------|------|---------|
| 2026-12-23 | Master HEAD verification (e22600e) | Regression tests: 12/12 passed. 559_2BHK regenerated. Door optimization: 10 attempts, 1 collision (main_entrance vs door_001). Furniture: 10 attempts, 2 unplaced. Unreachable: master_bath. DXF: output/559_2BHK_30x40_West/559_2BHK_30x40_West.dxf. ARC-010 fails. |
| 2026-12-23 | Joint optimization verification (9a8791b) | Regenerated 2BHK benchmark on master HEAD 9a8791b. Joint optimization: 12 attempts, initial score [1,1,3] → final [1,0,2]. Door collisions: 1→0 (improved). Unreachable: master_bath (persistent). Unplaced: 2 items. DXF: output/560_2BHK_30x40_West/560_2BHK_30x40_West.dxf. ARC-010 fails (unreachable master_bath only). |
| 2026-12-23 | Consultation and end-to-end testing | Completed all 7 consultation test cases (A-G) and generated 2BHK layout. Report: `output/qa/CONSULTATION_TEST_REPORT.md`. Regression suite: 177 passed, 5 failed (pre-existing BUG-001 through BUG-005). DXF generated: `output/559_2BHK_30x40_West/559_2BHK_30x40_West.dxf` (conceptual mode). Core solver bugs confirmed as blockers for reliable full 2BHK generation. |
| 2026-12-17 | ICM workspace setup | 8 ICM files, 38/38 tests pass |
| 2026-12-17 | Phase 3.2 Adjacency Constraints | 64/64 tests pass, features verified |
| 2026-12-17 | Phase 3.3 Entrance & Circulation (code) | Implementation complete, tests pending |
| 2026-12-19 | Documentation consolidation | README/SYSTEM_KNOWLEDGE/PROGRESS created/updated |
| 2026-12-19 | LibreCAD automation PoC | ezdxf DXF create/verify/modify works; LibreCAD has no automation API |
| 2026-12-20 | ICM modular context restructure | 11 context docs; ROOT_MAP sole mandatory doc; source unmodified |
| 2026-12-21 | CAD asset mapping milestone | Catalog generated: 533 DXF file entries + 29 named-block entries (562 total) in `assets/catalog.json`; `.icm/ASSET_MAP.md` written with category/location/use-case/license/unit/restriction data; `ROOT_MAP.md` routing entry and `CAPABILITY_REGISTRY.md` capability row added; runtime asset loader marked planned, not implemented |

## DXF annotation batch (2026-12-20)
- Branch: feature/dxf-annotations. Exporter only; solver, wall/opening geometry and drawing pipeline unchanged.
- Native dimensions retained; smaller dimension text/arrows, decimal-foot precision, quick-text disabled in header, separate room name/size/area layers, adaptive label and dimension sizing.
- Related permanent rule: ARC-011; LES-005 (docs/permanent-rulebook, not merged).
- Status: implemented, not runtime or visually verified. No tests or sample DXFs generated per user instruction. Claude Code will generate and verify drawings later; reconcile this progress entry with its active work before merging.

## Drawing refinement batch (2026-12-20)
- Branch feature/drawing-refinements builds on feature/dxf-annotations; neither merged.
- ARC-008 / LES-004: merge contiguous same-layer collinear DXF wall boundary segments after shared-edge cancellation; preserve gaps and layer transitions. Does not change physical wall cells or guarantee all junction defects resolved.
- ARC-007: window placement tries alternate exposed spans when full-thickness cut validation rejects the first candidate; no change to opening policy or requested widths.
- ARC-010: furniture reserves doorway approach and conservative actual swing bounds, includes far-edge off-grid candidates; existing optimizer and circulation checks retained. Not a continuous accessibility certification.
- Source inspection confirms existing drawing_pipeline calls door/window placement and cut_openings. No duplicate integration added; actual door connectivity remains Claude's work.
- Implementation only; no runtime tests or DXFs generated. Verify with Claude and reconcile progress before merge.

## Building services integration (2026-12-20)
- Branch feature/building-services based on feature/drawing-refinements; no merges.
- tools/building_services.py exposes generate_building_services for a saved solved floorplan, verifies base room geometry and reuses electrical/plumbing pipelines for separate editable overlays and a JSON report in a unique services subfolder.
- agent.py registers the tool and instructs the agent to request explicit designer inputs. No solver or drawing pipeline changes.
- Electrical and plumbing integrated as opt-in postprocessing; logical associations only, no engineered wiring or pipe routes. Independent overlays do not coordinate cross-service clashes. Source DXF and JSON are assumed to belong to the same generation; room geometry verification does not establish opening/furniture consistency after manual edits.
- Runtime and visual verification deferred; no tests or sample DXFs generated.

## Multistorey and staircase integration (2026-12-20)
- Branch feature/multistorey-stairs based on feature/building-services.
- Added tools/multistorey_planner.py and agent registration; reuse plan_building, plan_stair and export_floor_stairs for saved solved floors with explicit elevations, footprint bounds and aligned reservations.
- Verify saved room geometry, common plot dimensions and available obstacle bounds; export separate stair DXFs and building JSON report. No solver changes or automatic staircase reservation, slab cutting, headroom or egress verification. Coordinate alignment and footprint inputs require designer confirmation.
- Implementation only; runtime and visual checks deferred. No tests, dependencies or sample drawings added.

## Structural and estimation integration (2026-12-20)
- Branch feature/structure-estimation based on feature/multistorey-stairs.
- Added tools/construction_planner.py and agent registration: explicit structural grid/member dimensions, conflict reporting, separate conceptual structural DXF, quantity and optional rate-based cost report.
- Current drawing report lacks wall cells; reconstruct default wall geometry and compare saved opening bounds before takeoff. Not a measured DXF takeoff; no automatic concrete volume aggregation, member sizing, structural analysis or market rate lookup.
- Structural export blocked on reported geometry conflicts. No solver or drawing pipeline changes; runtime/visual verification deferred, no tests or sample drawings added.

## Exterior elevation integration (2026-12-20)
- Branch feature/front-elevation based on feature/structure-estimation.
- Added single-storey orthographic facade projection from reconstructed walls and visible side-tagged openings, explicit heights, parapet and decorative rectangular outlines; native dimensions, editable DXF and JSON report. Agent tool generate_elevation registered.
- No automatic facade styling, 3D geometry, multistorey elevations, curved details or engineering verification. Partially occluded openings omitted; reconstructed wall geometry may differ from manually edited DXF.
- No runtime tests or sample DXFs; preserve all prior branches and solver work.

## Intelligent requirements gathering (2026-12-20)
- feature/intelligent-requirements based on feature/front-elevation. Session-local interview, missing-field questions, bathroom ownership, setbacks, unresolved requirements and explicit approval code; agent rejects unapproved or changed floorplan arguments. No solver changes.
- Context preferences are recorded, not automatically enforced; LLM must identify unsupported constraints and ask user. Direct Python generator calls bypass interview. No persistence across restart. Runtime tests deferred.

## Feasibility and alternatives (2026-12-21)
- feature/feasibility-alternatives: necessary area/envelope/adjacency checks, bounded room-order search via existing generator, deduplication and transparent ranking. Cardinal setback keys corrected to match generator.
- Explicit approve alternatives CODE required. At most four attempts; solver may return identical layouts. Duplicate files retained. No solver changes, runtime tests or sample DXFs.

## Automatic design correction (2026-12-21)
- feature/automatic-correction based on feature/feasibility-alternatives. Added tools/design_correction.py and agent approval mode. Baseline plus at most two room-order retries; geometry/access/DXF gate, non-worsening defect metrics, explicit unresolved status and output paths. No solver changes or overwritten drawings.
- Regeneration only, not targeted geometry repair or existing DXF editing. No runtime tests or sample DXFs; visual verification deferred.

## Persistent project memory (2026-12-21)
- feature/project-memory: local append-only JSON events under gitignored output/.projects; explicit project commands, requirement snapshots and generation history. Fresh approval on reopen, conversation reset on switch. No solver changes.
- Single-user local storage; no encryption, concurrent-session coordination, artifact copying or automatic migration. Generated paths may become stale. Runtime verification deferred.

## Conversational design revisions (2026-12-21)
- feature/conversational-revisions based on feature/project-memory. Scoped room resize/add/remove, bathroom ownership and adjacency edits via tools/design_revision.py; agent proposes revised requirements, records snapshots and requires fresh approval through existing generation gate. Original DXFs preserved by existing generator.
- Removal rejects dependent entrance, ownership and adjacency references. Whole-layout regeneration, not direct CAD editing or position locking; downstream drawings need regeneration. Existing generic tools are not a security boundary. Runtime and visual verification deferred; no tests or samples added.

## Unified project generation (2026-12-21)
- feature/unified-project based on feature/conversational-revisions. tools/unified_project.py coordinates one validated architectural source and optional electrical, plumbing, structural, elevation, quantity and cost stages; records per-stage failures and unique package manifest. Agent approve package CODE generates base and missing-input manifest, then existing tools handle explicit designer inputs on same folder. Direct Python package API accepts module options.
- Agent does not yet consolidate subsequent standalone stage outputs into the initial manifest. Single-storey conceptual only; no cross-discipline clash checking or engineering approval. No tests or sample DXFs generated.

## Architectural rule verification (2026-12-21)
- feature/architectural-verification based on feature/unified-project. Rule diagnostics ARC-001–012 use actual opening hosts, privacy-safe graph, cut wall cells and existing circulation diagnostics. Unsupported visual and ventilation checks explicitly unverified. Drawing report flags known violations; unified package blocks downstream generation on known violations or missing rule report. No solver changes. Rulebook remains on separate docs branch.
- No statutory compliance, visual certification or automatic repair implied. Runtime and LibreCAD checks deferred.

## Architectural knowledge engine (2026-12-21)
- feature/architectural-knowledge based on feature/architectural-verification. Natural-language Markdown and conversational proposals, exact source quotations, explicit confirmation, local compiled records, opposing adjacency conflict checks and agent request gate for required unconditional layout minima and adjacency. No solver edits.
- Unsupported required rules block agent generation; rule replacement/removal added on feature/knowledge-revisions. Preferences advisory, conditions and elevation geometry unsupported, direct Python/CAD APIs bypass gate. Runtime tests deferred.

## Knowledge revisions
- Append-only replacement and retirement events, explicit confirmation, stale proposal detection, active rules and history commands. Single-user storage; concurrent confirmation not atomic across processes. Runtime verification deferred.

## Current stabilization status (2026-12-21)
- Feature chain merged into master (f4ebd035). Historical branch notes above are retained as history, not current merge status. Architectural rules and lessons integrated in 5a9f6d5 and 1227448.
- Reported local baseline at 5f5319b: 124 passed, 36 failed, two test collection errors; agent import blocked by corrupted main.py; multi-room benchmark blocked by duplicate door pairs. Standalone DXF export and LLM connectivity reported working. Generated outputs cleared by local Claude Code.
- Master corrections: 4ac275c restores main.py and vertical dimension angle; f1f9d81 selects unique privacy-safe door tree; a7277db removes post-solver coordinate nudging; a98e344 fixes electrical test import. Source changes confirmed, runtime results not yet verified.
- Next: local Claude Code pulls master, runs full suite and generates CASE A editable DXF. User inspects in LibreCAD before further benchmarks. Advanced modules and knowledge engine remain unverified end-to-end.
- ICM synchronization is documentation-only; use ROOT_MAP.md and relevant context files. Preserve output/.projects and design_knowledge/.compiled during cleanup.

## Post-correction regression batch (2026-12-21)
- Local report at 0f037df: 155 passed, 15 failed, no collection errors. CASE A generated valid editable DXF with independent bathroom access; LibreCAD visual review pending.
- 817ed2d restores floorplan TOOL_SPEC and registration. Standalone entry selection in drawing_intent.py and ec1ee54/a7e3d16 permit standalone private room entrance without relaxing multi-room privacy. 27ba767 reserves conservative furniture clearance for bounds-only doors. 13c1bfd restores successful response elapsed time.
- Runtime testing deferred to Claude Code. Remaining blockers: solver exception versus structured failure contract; bedroom+kitchen-only request lacks safe public hub; common-bath test assumes adjacency means exclusive access; exterior wall assertions contradict exterior footprint; legacy zero-gap DXF fixture conflicts with physical partition spacing. Do not weaken tests or physical rules to force green results. Obtain explicit contract decisions before changing these behaviors.

## Annotation collision follow-up
User confirmed Draft Mode off restores readable text in benchmark 68. Remaining visual defects: labels overlap bed, dimensions cross openings, weak wall hierarchy. Master exporter contains bounded obstacle-aware annotation search and LWDISPLAY enabled; 6b141db wires furniture bounds and opening/swing bounds from drawing_pipeline.py. Dense-room fallback and omitted redundant dimensions require review; native dimensions retain decimal-foot style, viewer suffix rendering pending. Runtime and manual acceptance pending. User pulls code and opens LibreCAD; Claude only tests and generates files.


## CAD asset loader (2026-12-21)
- Branch feature/cad-asset-loader: implemented catalog lookup, native DXF block import, feet normalization, explicit unitless scaling, reusable definitions, insertion transforms and bounds. Source commit 26b7a719806550263eb419e42de855ccd3439875.
- No automatic furniture integration; verify asset orientation and licensing first. Runtime tests and LibreCAD acceptance deferred. Existing stabilization blockers remain unchanged.


## CAD furniture integration (2026-12-21)
- feature/cad-furniture-integration based on feature/cad-asset-loader. Renderer de82c3248e2abcd0a7a5fdd78373b3f3840fdb44; pipeline integration 5d0d12ae8d7a73110c7b26b86e170f74a4cdbeb6. Existing optimizer unchanged. Plan-view selection, native size/footprint checks, fallback and per-item diagnostics implemented.
- Actual CAD furniture availability blocked by unconfirmed plan-view orientation; no metadata guesses. License review required for imported definitions. No runtime tests or sample DXFs; SVG/HTML remain schematic.


## CAD service integration (2026-12-21)
- feature/cad-services-integration based on feature/cad-furniture-integration. Shared renderer 8dc1ee217eb1d7f84f371d581b63a08125a9b908; electrical exporter 1c7eacb686080c04f489726e3dad5d24db893e6c; plumbing exporter 0f2af15fdbc4b5b163e0b3caa94c6dfb8919c048. Existing planning/network contracts unchanged; asset diagnostics in export results.
- Actual imported architectural assets pending catalog orientation/classification verification; schematic entries intentionally excluded. Native plumbing size and electrical marker envelope checks; no engineered routing, new dependencies, tests or sample DXFs. License review and LibreCAD acceptance pending.


## Visual stabilization (2026-12-21)
- Dark electrical/plumbing layer palettes, shorter electrical labels, inward wall marker offset, room label fallback kept inside room, plumbing reuse of existing architectural fixtures and narrower door obstacles, board conflict diagnostics implemented on fix/visual-stabilization. White-background rule explicit.
- Runtime and LibreCAD retest pending. Layout compactness/setback policy, actual asset collection, imported block color normalization, annotation collision guarantees and engineered routing remain open. Reused fixture access and dimensions require review; kitchen counter sink position assumes procedural geometry.

## Universal plot geometry foundation
- Branch feature/universal-plot-geometry; source commit 90acf848c49ee31f854f4bc99e96d2f07d216b82. Simple concave/convex survey polygons, validation, area, road edge metadata, north bearings, implicit edge-specific setback and footprint checks. No dependencies added.
- Module exists; not integrated or runtime verified. Explicit buildable envelope/area, boundary-touch policy, solver and CAD integration remain next within Batch 1. No tests or sample drawings generated.

## Survey plot integration update
- feature/universal-plot-geometry: grid area lower bound and largest aligned envelope (5e1e06de); native survey DXF (00fe1ef9); physical wall check (3c5a278f); Python generator integration (56ebf26c). No new dependencies, tests or samples.
- Integrated source only, runtime unverified. Conservative single rectangular building envelope inside irregular plot, not full polygon-native room optimization. Road access requires manual verification; previews remain rectangular, survey DXF authoritative. Exact setback offset, zero-contact policy, agent schema and multiple envelope alternatives remain open.

## Client and ventilation foundation
- Same feature branch: client programme checks integrated into interview approval (6882b51, f97936d); ventilation screening module (a1d7e0b), blocked facade filtering and drawing report integration. Existing fixed windows are not assumed openable. No airflow/daylight certification, courtyard solver, multi-window placement or agent exposure schema yet. Budget is caller-supplied gross-area estimate, not BOQ. Runtime and LibreCAD verification deferred; no tests or sample outputs.

## Architectural planning intelligence foundation
- Shared residential access policy af93f215; drawing feasibility integration fda52373. Prevent kitchen/service/private transit, require hub access to bedrooms/common baths, preserve explicit ensuite ownership and validate graph reachability. Existing solver candidate acceptance already invokes drawing intent. No numerical CP-SAT changes, configurable overrides, accessibility dimensions or ventilation-aware topology yet. No tests or samples generated; runtime pending.

## Directional and multi-criteria planning increment
- Vastu assessment 05e698a9, layout scoring 5271729c, alternatives a3d304fb, Python generator ea15061f, site reservation screening 7c6688ae and interview integration 34709624/1b9079b3. Optional traditional directional rules, strict post-solve rejection, weighted advisory metrics and outdoor/future area checks. No solver objective changes, no actual parking/courtyard placement, no regulatory engine or agent schema integration. No tests or drawings generated; runtime unverified.

## Independent configurable rule evaluator
- `archai/homeai/rule_engine.py` f97471d: declarative active snapshot validation and evaluation of dimension, area, access and openable area rules; required unknown evidence blocks acceptance. Existing DesignKnowledge owns persistent proposals and retirement; adapter pending. No runtime tests, solver integration or regulatory data. User requests independent modules before integration.

## Independent daylight and solar screening
- `archai/homeai/daylight_solar.py` 055ee8fd: approximate solar altitude/azimuth, facade exposure samples, supplied angular obstruction screening, glazing/floor ratio and missing evidence flags. No lux, heat-load simulation, legal thresholds or solver integration. No tests or DXFs generated.

## Independent climate intelligence
- `archai/homeai/climate_intelligence.py` 5c1534aa: editable climate advisory profiles, caller-supplied seasonal weather, orientation-aware wind alignment and missing-data flags. No weather lookup, airflow or thermal simulation, solver integration or tests.

## Independent accessibility and hazard resilience
- accessibility.py 32e6c356: configurable measured clearances and safety feature checks; missing evidence blocks acceptance. hazard_resilience.py 915210ce: seven baseline hazards, site evidence and engineering review tracking; no structural certification. Independent modules, integration and runtime verification pending. No tests or drawings generated.

## Independent construction feasibility
- construction_feasibility.py dcbd3fe: project-scoped evidence checklist, construction system and future floors, basement/neighbor review, optional preliminary cost screening. No engineering design or certification. Location-specific hazard data retrieval remains pending. No tests or DXFs.

## Independent structural planning
- `archai/homeai/structural_planning.py` 72c9df2: conceptual column/beam centerline screening, vertical alignment, duplicate/isolated connections, optional advisory span threshold, rectangular opening conflicts and future-floor review. No automatic grid generation, load path verification, sizing or structural approval. Independent foundations now cover the current roadmap; integration and runtime verification remain pending. No tests or DXFs.

## Central integration phase 1
- planning_coordinator.py 2a262366: explicit module registry, dependency ordering, common pass/fail/unknown contract, mandatory blockers and advisory results. planning_adapters.py 65f1a1a3: nine adapters for hazard, construction, structure, rules, accessibility, site programme, daylight, climate and Vastu. Structural review intentionally remains unresolved; no construction approval. Remaining modules, canonical project schema, evidence validation, solver and agent integration pending. No tests or DXFs.

## Central integration phase 2
- planning_adapters.py 47b3e6a: remaining six domain adapters registered (plot, client, budget, access graph, ventilation, score). project_model.py 5f52861: common room schedule/placed geometry, opening, access and location inputs with conflicting override rejection. All 15 adapter registrations present; no runtime verification. Location evidence retrieval, complete canonical validation, solver/agent integration and conflict resolution pending.

## Location intelligence
- location_intelligence.py 6c6ea03: location-bound evidence, explicit provider callbacks, dates/scope/conflict screening; planning_adapters.py 1b11ba4 connects hazard inputs and mandatory location review. No live providers, source authentication, tests or DXFs. Runtime and adapter contracts require targeted verification.

## Parallel development — feature/planning-conflict-resolution
- 380ad00 conflict/priority review; e4b0414 necessary area/budget screening; 7319a85 explicit candidate program review. Independent modules only; master unchanged while Claude tests. Runtime tests pending; no DXF generated. Next: validate contracts and connect to existing planning/solver after test report.

- 57beb0a automatic normalized constraint contradiction detection; 4ac0bbe bounded automatic dimension alternatives. Independent modules, no runtime verification or solver integration. Master unchanged.

- e7b0e6c solver-neutral constraint compilation; 20d0cbb hard-gated candidate ranking and explicit selection. Independent foundations only, no production solver changes, no tests or DXF; master unchanged. Next: trusted candidate validation and solver adapter after regression findings.

- f2a7774 independent candidate validation foundation; existing validators reused, internal access derived from partition openings. Entrance/window realization, canonical candidate adapter and ranking integration pending. No runtime tests or DXF; master unchanged.

- 7abadde opt-in production solver adapter, existing LayoutSolver reused with fixed approved schedules, unsupported hard constraints block, no automatic corridor additions. Successful solve pending opening validation. No runtime tests/DXF, master unchanged.

- 7614ede multiobjective post-solve comparison foundation: hard-gated ranking reuse, Pareto frontier, explicit normalization and tradeoffs. No actual metric extraction, CP-SAT objective change, tests or DXF; master unchanged. Next bounded candidate generation and validation integration.

- 0890b48 bounded candidate generation foundation using existing solver bridge; unique room orders and geometry deduplication, default four attempts/30s cooperative budget. No runtime tests/DXF, master unchanged. Next integrate opening validation, objective extraction and ranking into opt-in central pipeline.

- 9d57738 opt-in central conceptual pipeline connects generation, physical opening realization and ranking; only compactness/window coverage derived. Conflict alternatives, full domain coordinator, agent and CAD export remain separate. No runtime tests or DXF, master unchanged.

- 8c163e0 / 42ef1b6 opt-in agent planning session and direct commands with explicit review/run/select tokens. Natural-language translation, confirmed rule mapping and CAD export pending. No tests or DXF, master unchanged.

- d487453 / 02d104a selected conceptual CAD export and phase-bound approval codes. Exact stored rooms/openings, existing DXF primitives and readback audit, unique output directory. All 15 batch foundation milestones addressed; integration defects/runtime acceptance, natural-language input, full coordinator and downstream services remain pending. No tests or DXF generated; master unchanged.

- 98862d2 / ff872d0 stabilization: mandatory rule evidence required for conceptual eligibility; export reproduces deterministic opening policy for comparison only and rejects changed snapshots. No solver rerun, runtime tests or DXF. Full rule coverage and independent exterior audit still pending.

- Master stabilization after report at 87a36e5: 158/170 regression tests and 21/21 independent behavioral checks reported; approved export and benchmark DXF reported successful. Drawing boundary now validates privacy-safe graph. Corrected legacy regression expectations for structured failures, wall offset signs, positive-area intrusion, seam-free LINE outlines, physical partition spacing, inward electrical symbols, and ventilation review. Common bathroom test now checks actual access rather than adjacency; single-room fixture allows 9-inch walls; dimension fixture includes public hub. No runtime retest or visual acceptance performed in this batch. Recheck all 12 cases and original invalid fixtures; natural-language practical workflow and full service integration still pending.

- User reported 170/170 regression pass at 8e8e2ff. Practical 2BHK interview exposed untyped update_requirements schema, rejected mixed fields, incorrect vehicle extraction and API timeout. 5fa0307 / 9aefdb4 expose canonical field schema, preserve incremental nested context, improve validation errors and prompt, add /requirements inspection and bounded configurable 60s timeout without retry. Live model extraction and practical workflow remain unverified; restart agent and replay client interview. No runtime tests or CAD outputs in this fix.

- Practical interview saved requirements and survived timeout; subsequent provider 502 (timeout/model_not_found). Agent reliability changes 4580182/d4575f8: auto routing unchanged, conservative interview tool subset, approved generation tool selection, interview-only history compaction retaining user facts, automatic local project draft, /requirements project ID, /project list/open recovery, sanitized provider error and fresh approval after failure. /tools all bypass for advanced requests. No new dependencies or required environment changes. Runtime verification pending; provider outages remain external. Existing deterministic budget/feasibility checks reused, not expanded.

- Architecture pivot: Claude Code primary interface, legacy agent optional. MCP residential adapter added in tools/mcp_server.py (ad3ae0a): seven tools, persistent project IDs, existing feasibility/knowledge checks, separate interactive human approval bound to snapshot and knowledge revision, one-use generation. No custom LLM dependency for MCP. SDK installation, Claude tool discovery, runtime and manual DXF acceptance pending. Advanced services and candidate optimization not exposed yet.

- Architect/developer mode skills added (8301f78, 6f764be): explicit user invocation, MCP-only client workflow, no source edits or approval bypass, controlled developer workflow. ICM mapped. No settings/hooks overwritten. Behavioral isolation implemented; hard permission isolation and local skill/MCP discovery pending. No runtime tests or DXF generation.

- Architect-facing pivot: 4359bb0 typed MCP room/request/budget input and read-only fixed/flexible/automatic dimension comparisons using existing necessary feasibility and budget checks. No hardcoded room sizes or solver changes. Legacy null optional cleanup on update. Existing project retained. Runtime verification, furniture suitability, actual parking/stair geometry, measured budget and full candidate integration pending. No tests or DXF generated.

- User reported eight MCP tools available and dimension review executed; spacious blocked, saved schedule total discrepancy in Claude report (963 vs 983), no raw response inspected. 52963dc / 3943915 add optional functional screening, candidate-specific cost scenarios and confirmed knowledge checks. No hardcoded room sizes, no new dependencies, no tests or DXF. Metadata migration recovery, actual outdoor placement, ventilation, full candidate solver integration and runtime verification pending.

- Phase 2 source integration: d353418, 2c68fb1, d7f6616, 2ee797f expose opt-in bounded solver diagnostics via existing dimension review. Geometry-only mode retains unknown configured rules and never marks proposals ready. No tests or DXF; runtime verification pending. Actual parking/stair placement, full functional validation against placed geometry, measured cost, metadata recovery and approved candidate export integration remain pending.

- Phase 3 partial source integration: 12b0268 / 644ab27 add placed furniture/opening screening, ventilation diagnostics, wall footprint cost proxy and space metrics. Static parking/stair checks retained; actual driveway, turning, stair access and headroom remain pending. No tests or DXF; runtime pending.

- Phase 3 access extension: ac4e390 / 7161537 / 2dcbe61 add hypothetical road-facing vehicle gate and straight approach, conservative stair landing reservation and door contact, realized opening bounds for furniture. Turning swept paths, upper-floor geometry/headroom and actual gate realization remain unknown. No runtime tests or DXF.

- Phase 4 source integration: 5811272 / d0f112a add explicit weighted comparison across realized dimension proposals, geometry and confirmed knowledge gates, flexible bounds gate, missing metric exclusion, Pareto tradeoffs. Advisory only; configured statutory rules remain unknown, no automatic selection or solver objective integration. No tests/DXF; runtime pending. Next selected candidate persistence and export approval integration.

- Phase 5 source integration: fc3557c / 31e78e0 / 0db293f add opt-in proposal snapshots, base requirements/knowledge digest binding, separate interactive conceptual approval and one-use exact DXF export without solver rerun. Conceptual export may retain unresolved requirements and unknown statutory rules; no construction approval. Existing strict exporter default retained. No tests or DXF; runtime and visual acceptance pending.

- Phase 1–5 runtime report: 170 existing regression tests reportedly passed, but benchmark geometry returned zero attempts/candidates. Root cause confirmed by source inspection: geometry_review supplied empty requirements while compiler requires a nonempty list. e2689bc / 0cea5aba compile exact reviewed dimensions and expose preflight/feasibility/compiler diagnostics. Safety gates unchanged. Retest existing benchmark only; placed review, ranking, snapshots, export and LibreCAD acceptance remain unverified. No local runtime tests or DXF in this fix batch.

## Development branch policy (2026-12-22)
- Permanent `dev` branch created from current master; all subsequent development goes to dev. Manual regression and user LibreCAD acceptance gates precede explicitly approved master promotion and stable tags. CI deferred. Existing master baseline remains unverified; no runtime checks or DXF performed for this documentation change. Continue saved-schedule end-to-end benchmark and resolve reported solver diagnostic inconsistencies; compact schedule remains unresolved.

- Stabilization only: f6db0d2 / 5b3e8fb add missing typing imports Any/Dict and Set, respectively, on dev. No solver behavior or tests changed. External tester reported 170/170 only after equivalent temporary fixes; dev runtime retest pending. Source inspection confirms duplicate helper definitions and stray undefined-name block in geometry_validator.py; reachability and safe cleanup pending. Setback packing failures remain unresolved; no proven utilization threshold. Four supplied DXFs independently read with ezdxf, zero audit errors/fixes, feet units; manual LibreCAD acceptance pending. No new features until explicit user authorization.

Stabilization (dev): b0f6282 records RuntimeError topology attempts and labels corridor retry attempts; c43d0ee reports actual CP-SAT status on returned results and in final spatial failure messages; exception attempts remain UNKNOWN unless status is available in the error text. 1c4fed4 removes shadowed duplicate validator helpers and restores missing north/south shared-door checks using existing tolerances. No packing constraints or search budgets changed. Previous 170/170 applies to 7fa6486 only; new runtime verification pending. T2 and seven-room MCP packing root causes remain unresolved.

Stabilization: 166fdb4/c34cdd2 forward explicitly requested conceptual_design_mode through geometry review and production adapter (default false unchanged). b9e8394/4fb05ec recognize circulation as a topology hub and living alias; no room sizes changed. 94a53d1 preserves bounded solver diagnostics in candidate attempt reports. Runtime verification pending; no claim T2 or saved MCP schedule solved. Existing physical validation and explicit constraints retained.


## Shapely integration — 2026-12-22
- Approved initial integration on dev: requirements commit 05729e6, plot geometry commit d80a236.
- `requirements.txt`: shapely>=2.1,<3; exact Windows/Python 3.15 and NumPy compatibility pending.
- `archai/homeai/plot_geometry.py`: GEOS distance, polygon validity, area and containment; retained per-edge finite-distance setbacks, strict footprint boundary contact rejection and grid budget. Full footprint covers predicate is stricter than previous vertex tolerance.
- No wall/opening/solver changes. Runtime, regression and LibreCAD verification pending; do not promote master. PlanScript direct replacement deferred (zero-gap adjacency and exact sizing concerns); FloorPlanner MIT code/CC0 furnishing licenses inspected. Floorplan license unverified.


## Shapely performance stabilization
- User-supplied local report for e927f7f: Python 3.15.3, Shapely 2.2.0, GEOS 3.14.1, pip check clean; 170 regression and 20 geometry checks passed, two DXFs structurally verified, user positive LibreCAD feedback. Grid timings old/new 601/2334 ms rectangle, 978/3701 ms L-shape.
- dbf3f8b caches prepared survey polygon, boundary and finite survey edges; uses one footprint boundary distance per survey edge; ordinary rectangles bypass redundant polygon validation, exceptional dimensions retain generic validation. Existing setback/contact tolerances and grid search retained. eb545c2 pins Shapely 2.2.0.
- New commits not runtime tested. Compare against e927f7f for geometry parity and timings before further integration. No solver, room layout, lobby, door rules or wall changes. Master untouched.

## Parallel validation feature
- Feature branch feature/shapely-validation from dev 9a3fe79; b83b666 adds standalone advisory audit for room/wall polygons, duplicate geometry, overlaps, envelope/setbacks, opening clearance and optional original wall material conservation. No production call sites changed. Runtime tests and integration pending; dev and master untouched. Area tolerance 1e-7 sq ft, envelope tolerance 1e-7 ft. Survey and original wall evidence optional; missing evidence remains unknown. Not construction approval.

- Drawing pipeline now invokes audit_geometry on actual cut walls with original wall evidence and optional survey polygon. report.json includes geometry_audit; failures or execution errors request review without replacing existing hard gates. Missing optional survey evidence alone does not request review. No geometry or DXF rendering changes. Runtime verification pending; feature branch only.

- ad7e345 extends advisory audit with independent Shapely union/difference reconstruction of expected uncut square-corner wall material and shared partitions, checking missing/excess material, interior classification, partition bounds/ownership and thickness metadata. Defaults 0.75/0.375 ft; optional explicit thickness arguments for custom callers. Existing generator, room placement, cell IDs, DXF and hard gates unchanged. Requires original walls and realized opening payload; runtime parity and corner/T-junction benchmarks pending. This is a wall geometry verification improvement, not a replacement wall generator.

- acd8696 adds advisory opening_target_alignment: independent expected cut bounds from original target, width/offset/thickness, end material, symbol origin/rotation, compatible wall ownership/classification and optional survey setbacks. Separates conservation issue accounting from preceding wall/opening diagnostics. Existing opening placement, cut algorithm, door swing, connectivity and rendering unchanged. Does not inspect actual DXF symbol entities or certify swing clearance. Runtime verification pending; feature branch only.

- FloorPlanner CC0 reuse: `assets/floorplanner/furnishings.json` contains 11 upstream SVGs with blob provenance; `archai/layout/floorplanner_assets.py:render_native_symbol` converts restricted rect/line/circle/ellipse outlines (curves approximated as polylines), inches to feet, 0/90 rotation, native footprint matching and bounds checks. `furniture_assets.py` uses this after existing CAD candidates and before procedural fallback. No GUI dependency, optimizer changes or full library import. Runtime and LibreCAD verification pending; feature branch only.

- Furniture geometry diagnostics: `archai/layout/furniture_geometry.py:audit_furniture` (7b39543), integrated in drawing_pipeline (523c973) as furniture_geometry_audit. Checks room containment, symbol footprint alignment, wall and furniture overlaps, existing 0.5 ft packing clearance, doorway approach and conservative swing envelopes. No optimizer or placement changes; not actual imported outline or continuous circulation verification. Runtime pending; feature branch only.

## Batch source review complete (runtime pending)
Reviewed actual wall, opening, furniture placement, asset renderer and drawing pipeline contracts. Corrections: 633959c source-wall errors included in wall check and survey opening failures propagated; e970ab8 swing clearance matches packing buffer; da0f312 closest native asset selection and DXF exception fallback. No solver or placement changes. Before integration, finish current dev verification and obtain merge approval. On integrated exact commit run full regression once, targeted malformed/valid geometry and asset fallback checks, generate rectangle and irregular DXFs for manual LibreCAD review. Check audit false positives, asset selection counts, rotation, rollback, white-background visibility and unchanged room geometry. No runtime execution or visual verification performed in source review. Do not promote to master until evidence and explicit approval.

## Plumbing/electrical batch — source audit
Feature branch from dev; independent of shapely-validation. Inspected plumbing/electrical context, networks, pipelines, exporters, plumbing placement, building_services and unified_project. Existing fixture packing, reuse, logical associations, separate DXF overlays and package orchestration should be retained. No physical pipe/cable routing, hydraulic sizing, drainage elevations, circuit sizing or cross-discipline clearance. Reused plumbing fixtures bypass requested size/approach checks and their approach is not reserved for subsequent fixtures; kitchen counter sink reuse assumes procedural geometry. Electrical network permits reserved board ID as fixture ID until export; board envelope checks exist but no working clearance or wet-zone validation. Unified package calls services separately, so no joint coordination. Plumbing endpoint validation uses rectangular plot bounds, not actual survey. Next evaluate reusable routing and engineering libraries, then implement bounded conceptual routes with explicit designer-approved corridors/levels and unresolved paths, independent verification and opt-in export. No new dependencies without approval. No runtime tests or production changes in audit. Preserve architectural geometry and engineering-review flags.

- Shared service routing foundation: `archai/layout/service_routing.py:route_service` (6330a61). Existing Shapely + heapq Dijkstra on bounded orthogonal visibility grid, explicit rectangular designer corridors/obstacles, clearance, 10,000 node cap, unresolved results and final line containment. Single plane only; obstacle boundary contact allowed at specified clearance; no automatic penetrations, elevations, hydraulic or electrical design. Standalone implementation; production integration and runtime verification pending. No new dependencies. External engineering library evaluation remains pending.

- Cold supply routing (494ebbd): `plumbing_network.py:plan_supply_routes(network, *, corridors, obstacles=(), clearance_ft=0, max_nodes=10000)` reuses route_service for up to 40 fixture associations, validates association completeness, reports partial/unresolved paths and summed versus unique projected centerline length. Standalone opt-in network function; existing pipeline/export unchanged. No verified shared trunks, hydraulic sizing, ports or vertical connections. Runtime pending. Next drainage routing and then pipeline/export integration.

- Drainage routing (dca8483): `plumbing_network.py:plan_drainage_routes` reuses shared route_service, validates all soil/waste associations (max 40), reports unresolved fixtures and unique projected length separately by kind. Optional designer invert elevations on common datum and positive minimum slope ratios screen endpoint fall; missing inputs/zero-length paths remain unknown. No continuous invert profile, pipe sizing, verified junctions or engineering approval. Standalone network function; pipeline/export integration and runtime testing pending. Next tank/fixture connectivity and endpoint validation.

- Plumbing endpoint refinement (5098a5f): build_plumbing_network accepts optional PlotGeometry and fixture_ports keyed by placed fixture ID with supply/drain coordinates; validates full fixture footprint, tank/drain points, ports and routing corridor rectangles against survey (no service setback inference). Legacy center proxies retained and labeled; supply/drain routing uses distinct ports. Tank support/capacity, actual manufacturer ports, risers and engineering compliance unverified. Standalone network API; production option forwarding/export pending. Next electrical routing and circuit grouping. No runtime tests or new dependencies.

- Electrical routing (660a57f): `electrical_network.py:plan_electrical_routes` uses shared route_service for up to 80 supply/control associations, validates IDs, supply completeness and same-room switch control. Explicit designer circuit_assignments and load_watts produce connected-load summaries with missing values retained as unknown; no automatic circuit sizing. Reports unresolved routes, controls and circuits, summed and unique projected lengths. Reserved board ID rejected in legacy plan_network. Standalone API, no production forwarding/export yet. No conductor topology, elevations, protection, voltage drop or wet-zone approval. No runtime tests/new dependencies. Next cross-system projected clash audit.

- Cross-service audit: `archai/layout/service_clashes.py:audit_service_clashes` (84e36e4) compares supply/drainage/electrical route pairs for projected overlap/contact and optional designer centerline separation. Reports nearest points, incomplete routes and potential conflicts; no physical/elevation certification or rerouting. Also corrected drainage routing to use explicit drain_origin (7d11b7e), missed in prior endpoint change. Standalone API; runtime and joint pipeline/DXF integration pending. Next integrate opt-in route reports and exports. No new dependencies.

- Opt-in production routing integration: service_route_export.py (b948a0c), plumbing pipeline (ea7129c), electrical pipeline (f9b0cad), tools/building_services.py (ecede62). Python caller can pass supply_routing/drainage_routing/fixture_ports and electrical routing, optional minimum_separation_ft; reports and combined service_routes.dxf overlay original architecture with dedicated route layers and clash markers. Separate existing fixture DXFs retained. Combined overlay does not include new service fixture symbols. Agent TOOL_SPEC, saved survey forwarding, unified package coordination and final source/runtime review pending. No new dependencies or sample DXFs/tests. Next final integration review and fix gaps.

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

- Structural grid proposals (f19c67f), feature/structural-planning: `archai/layout/structural_grid.py:propose_structural_grids` reuses build_structure for bounded dense/sparse full-axis grids, envelope-inset columns and conservative clear-room projection gaps. Explicit member dimensions and advisory span threshold; rank by drafting conflicts/span flags. No room relocation, engineering sizing, new dependencies or runtime checks. Full-axis strategy may miss feasible staggered grids; door/window and survey coordination pending. Next improve local column candidates and beam/opening coordination. External structural library evaluation pending; dev/master unchanged.

- Optional PyNite adapter (4087725), requirements-structural.txt (0280da4): upstream JWock82/Pynite main pyproject and MIT LICENSE inspected, version 3.3.0, Python >=3.11, classifiers through 3.13, numpy>=2.4, scipy, matplotlib, prettytable. Base numpy 2.5.5 satisfies declared minimum; Windows Python 3.15 wheel/runtime compatibility unverified. No visualization extras. `archai/layout/structural_analysis.py:analyze_frame` explicit SI nodes, members, materials, sections, supports, nodal loads and combinations; sparse linear analysis with stability check, finite nodal displacement/reaction results. No inferred gravity, member forces extraction, capacity, slab/seismic analysis or independent equilibrium verification. Standalone adapter; geometry-to-frame bridge and runtime checks pending. Base requirements/dev/master unchanged.

- Geometry-to-frame bridge (37b1f27): `archai/layout/structural_frame.py:build_frame`, `analyze_structure_frame` convert issue-free single-storey structural reports from CAD feet to SI X/Y(vertical)/Z nodes, column/beam centerlines, stable source IDs. Explicit per-member material/section/rotation and per-column base restraints required; loads and combinations passed to existing PyNite adapter. No automatic stiffness, gravity, slab or footing model, multistorey conversion, independent geometry verification or engineering approval. Source only; no tests, samples or new dependencies. Next verify upstream API and extract member forces. Dev unchanged during Claude testing.

- Member response extraction (a21694a): inspected upstream Pynite/PhysMember.py main scalar response signatures; structural_analysis.analyze_frame now returns member_results keyed by combination and analytical member ID, 11 equally spaced local stations per member, axial/shear/moment/torsion/displacements in SI, signed sampled minima/maxima and station locations. Existing frame source_map links CAD IDs. Not exact continuous extrema, relative span deflection, capacity or design verification. Upstream release/API runtime compatibility and numerical benchmark pending; no tests or DXF generated, dev/master untouched. Next explicit load generation and equilibrium screening.

- Gravity load generation (852cca8), distributed adapter (fcea7fa): structural_loads.generate_gravity_loads uses explicit gravity, mass density, section area, beam tributary widths, slab/finish and live pressures, wall line loads; produces full-length global FY loads and source ledger/case totals. structural_analysis and structural_frame accept distributed_loads, reuse upstream add_member_dist_load. No automatic tributary coverage, slab opening deductions, code factors, joint volume corrections or equilibrium verification. Source only; runtime pending. Next column placement and equilibrium screening. Dev/master unchanged.

- Structural site hazard intake `structural_site_review.review_site_hazards` (377fdec): mandatory roadmap requirement for location-specific earthquake, landslide, flood, cyclone, snow and subsidence evidence; unknown remains unknown, no automatic safety or sizing, geotechnical/site suitability review required. Live authoritative data and pipeline integration pending. `structural_coordination.audit_structural_coordination` (779cc9e) adds standalone Shapely column/opening overlap and optional survey containment screening; no beam elevation verification. Local candidate optimization and integration pending. No tests or DXF generation; dev/master unchanged.

- Local column candidates (7cb7034): structural_candidates.propose_local_grids generates bounded dense/sparse axes from room edge gaps, filters individual intersections against clear rooms, realized openings, slab holes and optional survey, reuses build_structure and coordination audit, ranks geometric conflicts, connectivity, isolated columns and span flags. Includes mandatory location hazard intake; no automatic hazard sizing, beam bridging, slab coverage, door swing/elevation or engineering verification. No solver changes, new dependencies, tests or DXF. Next multistorey alignment and load equilibrium. Dev/master unchanged.

- Multistorey frame (2479d0b): structural_multistorey.build_multistorey_frame reuses single-storey bridge, stacks explicit heights with shared joints at exact matching plan centers, rejects unsupported upper columns, retains base-only restraints and storey-qualified source IDs. Bounded 10 storeys/400 nodes/1000 members; location hazard intake mandatory, future unmodeled floors explicitly excluded. analyze_multistorey_frame forwards explicit nodal/distributed loads. No transfer system, diaphragm, foundation stiffness, capacity or seismic verification. Source only; runtime pending. Next foundation/geotechnical coordination and equilibrium screening. Dev/master unchanged.

- Foundation screening (7a641ef): `archai/layout/structural_foundation.py:screen_foundations` maps explicit base support reactions to isolated footing footprints, service combinations and additional downward loads; gross average pressure comparison only with sourced allowable gross pressure. Flags overlap, missing footings, eccentric geometry, survey/envelope conflicts and uplift review. Mandatory site hazard intake; no automatic sizing, settlement, slope stability, eccentric bearing or engineering approval. Runtime pending; next structural DXF integration and equilibrium review. Dev/master unchanged.

- Structural drawing package (1b37ef7): structural_package.export_structural_package coordinates explicit floor geometry and realized openings, optional survey, mandatory site hazard evidence, then exports separate editable floor DXFs via existing structural_export (3b078bf dark layer colors and bounded review notes). Fresh output folder, geometry conflict gate, no source overwrite. No analytical diagrams, independent base correspondence or atomic rollback; runtime and LibreCAD pending. Next source integration review and equilibrium screening. Dev/master unchanged.

- Structural workflow (e74c557), equilibrium (34340d8/faef4f1): structural_workflow.review_structural_project connects explicit floor geometry coordination, multistorey frame, gravity ledger, PyNite and optional DXF package. Global force/moment balance per combination includes nodal forces/couples, exact integrated full-length linear distributed loads and reactions; failed equilibrium flags analysis and blocks workflow drawing export. Foundation screening remains separate; no automatic sizing, lateral hazard analysis, production tool integration or numerical benchmark. Source only; runtime pending. Dev/master unchanged. Next bounded source corrections and runtime acceptance handoff.

Merge reconciliation: runtime and engineering verification pending.

## Historical rulebook branch reconciliation

## Permanent knowledge management (2026-12-20)
Documentation rulebooks established: ARCHITECTURAL_RULES.md (ARC-001–012), DEVELOPMENT_RULES.md (ENG-001–010), LESSONS_LEARNED.md (LES-001–006). ROOT_MAP.md routes development to these files. No runtime code changed or tests executed in this documentation task.
Latest user-reported CASE A execution succeeded and generated DXF, but appropriate bedroom/shared-bathroom circulation and visual acceptance remain unverified. Follow ARC-001–005; do not relax private transit to pass benchmarks. Current implementation work may be ahead of this branch; reconcile progress with the active development branch before merging, preserving newer evidence. Next acceptance: inspect actual door pairs and editable DXF in LibreCAD.


- 2026-12-23: User deferred budget/cost estimation. Active interview, client-program checks, consultation and MCP candidate review no longer request or evaluate budget; legacy metadata and standalone cost source retained. Runtime regression verification pending.


- 2026-12-23 stabilization: corrected exact shared-wall acceptance fixture (9597333); expanded interior door offset search (4bc84ed); opposite-wall furniture preferences and bounded eight spatial variants (2b95afc, 069e878). Reported master bedroom disconnected circulation and entrance collision remain pending runtime verification; no collision exemption or reduced passage width. Budget workflow verification reported passed.


- 2026-12-23: Joint door/furniture optimization integrated in drawing_pipeline.py (4179880). Single bounded candidate budget, fixed room rectangles and entrance, prioritize unreachable rooms then collisions then unplaced items; report candidate door specs and scores. No solver replanning, exact swept-sector detection or runtime verification yet. Existing diagnostic DXF export retained.

- 2026-12-23: User approved replacing custom greedy furniture optimization with OR-Tools. CP-SAT discrete per-room candidate selection with optional intervals/NoOverlap2D, completeness objective and bounded circulation rejection (91852e6, d7d802c); permutation optimizer replaced by compatibility wrapper (4f4ab28); production removes bias retries (2acc9d3). Five-second per-room per-call solver budget, not global runtime bound. Diagnostic fallback can retain disconnected candidate; final validation remains required. Door offset heuristic remains; external architectural rule reuse and AI correction not integrated. Runtime, regression and LibreCAD verification pending; no claim of benchmark success.

- 2026-12-23: Door offset/swing candidate selection migrated to CP-SAT (efcba7b), fixed entrance/hosts/widths, conservative collision exclusions, bounded sequential furniture validation; not a single simultaneous global model. Architectural success gate includes missing furniture and unresolved local circulation (c3606bc). Thirty-second door search deadline excludes initial evaluation/model construction and may overrun during furniture evaluation. External architectural rules and AI fallback remain pending. Runtime and LibreCAD acceptance not performed.

- 2026-12-23: master source updates ab5fccc, 1dd2fe0, 7085014, b013b7d, 5df3db6, 8d3c88a, 9967a23, 7246b30 implement affected-door search, local circulation scoring, Infinigen-inspired wall preference, Shapely swept sectors and conceptual toilet/basin front-use zones. User-reported benchmark 562: 11/13 fixtures, zero collisions/unreachable, 73.02 s; new changes untested. Retain compatibility APIs and annotation envelopes; no full Infinigen import. Shower access, fixture path validation, performance and LibreCAD acceptance pending. Next bounded local benchmark and targeted regression checks.

- 2026-12-23: shower use zone (817bf4d), sampled swept-square path to sanitary fixture front positions (43b151d), candidate rejection (2c614e1), duplicate rectangular swing implementation removed and polygon pair collision corrected (36747ae). Retain annotation bounds API derived from polygons and unused placement_bias keyword for compatibility until caller audit is conclusive. Fixture front orientation assumed; grid path conservative, not accessibility certification. Runtime and LibreCAD pending.

- 2026-12-23: master commits 8eb1342 through a9eed75 add single-door hinge alternatives, matching swept polygons and DXF/SVG rendering, four sanitary orientations, corrected procedural toilet use-side convention and inward bathroom swing search cost. Uniform wall/pair clearance, rectangular doorway reservation, sampled 2.5 ft fixture access and sequential optimization remain unchanged pending verified installation profiles and bounded runtime checks. No claim of 13/13 placement. Runtime and LibreCAD pending.

- 2026-12-23 stabilization: QA 594 reports 10/13 furniture, missing master bath window, isolated two-item test failure, and 12 unchanged scores. Actual allowed bounds [3,3,27,37] differ from earlier west/east setbacks; input provenance unresolved. Source changes db7e8e3 compact per-item optional packing intervals; 59c80e2 prioritizes affected door offsets (requires a moved affected door when available; may exclude hinge-only solutions); fb8ccb0 preserves full-thickness exterior face strips before generic wall merging. Reconstructed wall segmentation from reported coordinates supports missing host diagnosis, not yet Python runtime verified. No dimensions, clearances, dependencies or tests changed. Verify isolated test, exact original setbacks, window hosts, benchmark and LibreCAD before acceptance. Runtime pending.

- 2026-12-23: Production floorplan generator enables required window-host feasibility in bounded topology selection (366b493, 31e3474); existing physical window placement and blocked facades reused, including corridor retries. Direct solver callers retain opt-in default. Explicit setback envelope mismatch rejected and requested envelope recorded; historical caller input mismatch not traced. CP-SAT snake_case migration in furniture_placement, drawing_pipeline and geometry_engine (795cc6a, 47b4c71, 78a6f22); other modules not audited. No new dependency, simulation, tests or DXF. Window screening uses initial door positions and can reject candidates feasible after door relocation; airflow and daylight remain unverified. Honeybee/EnergyPlus deferred for detailed simulation.

- 2026-12-23 stabilization only: 673 QA reports 103 targeted passes, 8 additional integration failures, 10/13 furniture and 6/6 windows. Source confirms explicit allowed_bounds is gross envelope; restore 0.75 ft shell per side in area preflight (0b154c0). Preserve no-solution CP-SAT status rather than labeling it circulation failure (0f04e89). Restrict mandatory door offset movement to first assumption-based search, then permit hinge/swing alternatives (a9d4319). Include inaccessible fixtures and disconnected local doorways in optimizer score and architectural acceptance (9e51b86, 21f90a5). No new dependencies, dimensions, clearance changes or tests. Eight integration failures lack exact tracebacks; root causes and 13/13 furniture remain unresolved. Runtime and LibreCAD pending. Master updates follow user's direct-master workflow; documented dev policy not changed.

- 2026-12-23 stabilization: FAILED_TESTS report at 92d775d identifies six four-room acceptance failures and obsolete retry-mock optimizer expectation; ensuite 10/10 reported passing. 80ee691 exposes architectural rejection reasons. Local single test at 80ee691 reports bathroom_f1 (basin) unplaced in 6x8 bath, 45.17s; actual door coordinates and solver status unavailable. 94b759c aligns candidate standing footprint with existing circulation checks; 02d707e diversifies affected door configurations and includes local access failures in targeting. No clearance or dimensions reduced. These are source-level search corrections, not proof of feasibility or resolution; runtime pending. Optimizer test contract remains pending. No new features or tests run.

- 2026-12-23: User reports four-room test PASS at be57b67 (39.61s), output 713_1BHK_30x40_South; 8/8 furniture, 4/4 windows, manual screenshots show dimension readability and footprint concerns. Source refinements on master: 5e2758e moves dimension suffix to native text override (LibreCAD rendering unverified); a73aaac extends inward swing preference to kitchen/bedrooms in existing repair search only, not already-valid initial configurations; 27f14fe adds soft bounding rectangle area objective, not actual perimeter or guaranteed gap elimination. No hard constraints changed, no new dependencies or tests run. Runtime and visual verification pending; optimizer regression contract remains pending. Direct master follows user workflow rather than documented dev policy.

- 2026-12-23: User visual review of 713 after e4942ba shows unchanged coordinates and swings; reported test PASS 46.87s, 8/8 furniture, 4/4 windows. Zoomed LibreCAD screenshot confirms bedroom dimensions and area text render; missing SHX diagnosis not supported. No further font change. 93f201f ranks up to two valid production topologies by bounding unused area and span, retaining valid incumbent within existing geometry deadline; no guarantee of actual footprint/perimeter or downstream furniture improvement. 6d60690 adds bounded same-position inward swing trials after zero-score repair, retaining only zero-score alternatives, and aligns final circulation score with local access checks. Preference trials use remaining attempt count and a 10s soft deadline checked between solves; individual solves may overrun. Window realization and full runtime/visual verification pending. No new dependencies or tests run. Master per user instruction, documented dev policy unchanged.

- 2026-12-23: 716 benchmark at 9280a28 PASS 49.66s, 8/8 furniture, 4/4 windows, zero reported collisions/access failures; user screenshot confirms inward kitchen/bedroom/bath swings. Coordinates unchanged, clear-room bounding area 770.0625 ft2. a64c14a adds compact-refinement primary bounding area objective with direction-miss penalties and span tie-break; 2b2f7ff schedules same validated topology for compact re-solve within existing deadline, full permitted envelope when no explicit setbacks, compares validated bounding unused area; 255e545 exposes topology attempts in successful validation. Default soft zoning may differ during refinement; no hard rules or drawing modules changed. Geometry/opening validation does not guarantee downstream furniture feasibility; actual compactness improvement and full runtime/visual acceptance pending. No tests run. Direct master per user workflow.

## Architectural knowledge integration — static audit
Current 33-rule reference catalog consolidated, inactive. See architectural_knowledge/CONSOLIDATION.md and CODE_AUDIT.md for production/opt-in trace, incompatible rule contracts, compactness ranking and implementation gates. Phase 3 scoped static audit closed; baseline runtime and LibreCAD verification pending. No Python changes. Next: bounded Phase 4 integration design and fixed 30x40 benchmark; other domains frozen.

## Phase 4.1 — implementation started
Added archai/homeai/reference_rule_adapter.py and wired optional reference_selections into tools/intelligent_planning_session.py prepare. Six explicit NBC-002/003 area cases only; jurisdiction and applicability confirmation required, one use case per matching room type, SI-to-ft² conversion, existing approval snapshot preserved. No automatic activation, no claim of full clause compliance. Mixed same-type use cases, width, ventilation, other reference rules, production integration and runtime tests remain pending. Next: focused adapter/session verification, baseline DXF and bounded topology diversity. No service-domain changes.

## Phase 4.4 — ranking integration
Conceptual pipeline now requires realized privacy, furniture fit and usable circulation checks; unknown or failed checks exclude candidates. Existing multiobjective optimizer reused, optional privacy/furniture weights supported, default compactness/window coverage weights unchanged. Up to three eligible scored candidates shortlisted. Empty furniture schedule has no fit score, but no furniture obligation. No new refinement search, production export integration or runtime verification in this batch. Portfolio wiring and Phase 4.5 pending.

## Phase 4.5 — approved DXF integration
Updated tools/approved_candidate_export.py to accept revalidated preapproval refined internal doors while preserving door hosts, widths, entrance and deterministic window policy. Reuses existing DXF exporter and furniture renderer; audits approved furniture and circulation before export; preserves hinge. Legacy geometry-only export retained. Runtime tests and visual verification not performed. Phase 4 remains open: reference coverage, portfolio wiring, integration regression and benchmark acceptance pending.

## Phase 4 stabilization
Connected solver portfolio through production_solver_adapter and intelligent_candidate_generation; cap each solver portfolio request at four. Added orientation-independent min_clear_width rule kind and paired conditional NBC-002/003 area and width references for six explicit use cases. No automatic legal applicability, no changes to approved dimensions. Static source inspection only; runtime regression, remaining reference coverage and benchmark DXF acceptance pending.

- Footprint Phase A: three metric tests and four initial generations passed; four exact input fixtures and repeat-run benchmark runner committed; single/default-worker repeatability tables pending local execution, no solver objective changes or Phase B work.
