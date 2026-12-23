# Layout Solver & Topology Generation

**Purpose:** CP-SAT room placement with exact dimensions, no overlaps, within plot bounds; topology candidate generation and optimization; adjacency constraint solving.

## Implementation paths
- `archai/layout/solver.py` — `LayoutSolver`, `solve_layout`, `solve_with_adjacencies()`, `_validate_adjacencies()` (reachability BFS, private-room transit rejection, entrance boundary validation)
- `archai/homeai/geometry_engine.py` — `LayoutGeometryEngine`, `CPSolver`, `DEFAULT_OPENING_WIDTH_FT`
- `archai/homeai/topology_generator.py` — `generate_topology_candidates`
- `archai/homeai/topology_optimizer.py` — `optimize_topologies`
- `archai/homeai/room_minimums.py` — `ROOM_MINIMUMS`
- `tools/floorplan_generator.py` — `generate_floorplan()` (tool entry), `MAX_ROOMS`/`MAX_PLOT_DIMENSION`, 30s solver timeout

## Entry points
- `solver.py:LayoutSolver.solve()` — solves a single layout
- `solver.py:solve_with_adjacencies()` — solves with adjacency, entrance, and circulation constraints
- `geometry_engine.py:CPSolver` — CP-SAT model building at quarter-foot precision (scale 4)
- `topology_generator.py:generate_topology_candidates()` — enumerates layout topologies

## Dependencies
- `ortools` (CP-SAT), `numpy`
- `constraint_schema.py` → `solver.py`; `solver.py` → `geometry_engine.py`, `validator.py`, `dxf_export.py`
- `tools/floorplan_generator.py` → `solver.py`, `validator.py`, `dxf_export.py`

## Shared contracts
- Coordinates in feet; all placement within plot bounds; rooms non-overlapping; dimensions exact (±0.01 ft)
- Required adjacency: shared wall ≥ 1.0 ft (corner contact does not qualify); forbidden adjacency: any shared wall violates (0.01 ft tolerance)
- Entrance opening width default 3.0 ft; reachability BFS uses it as minimum shared wall; private rooms rejected as unintended transit
- Validation is independent of the solver (`validator.py`) and re-verifies results

## Known limitations
- OR-Tools deprecation warnings (Add/AddBoolOr/NewBoolVar/Value) — planned follow-up
- Phase 3.3 circulation blocker: 4-room benchmark fails when bathroom is only reachable through bedroom
- No parking allocation; multi-story support deferred
## Opt-in planning solver bridge
`solve_program(rooms, requirements, plot_width=..., plot_length=..., allowed_bounds=..., entry_room_id=..., entrance_boundary=..., required_adjacencies=(), forbidden_adjacencies=(), max_time_seconds=10)` compiles normalized requirements, checks fixed dimensions on 8-unit grid, blocks unsupported mandatory metrics including direct access, and calls existing LayoutSolver once with one worker and auto_corridor=False. Explicit adjacency remains separate from access. Rechecks returned identity, dimensions and physical geometry. Successful result is pending opening validation, not accepted design. Soft optimization and canonical candidate validation integration pending; no production entrypoint changed.

`optimize_candidates(candidates, required_checks=..., weights=..., max_candidates=32)` reuses candidate_selection.rank_candidates; complete eligible normalized metrics only, Pareto dominance, weighted recommendation, objective tradeoffs, no automatic selection. `normalize_measurement` uses explicit shared anchors and direction. Ten advisory objective names supported; metric derivation/authentication and CP-SAT objective integration pending. Not exhaustive or engineering approval.

`generate_candidates(rooms, requirements, solver_options=..., max_attempts=4, max_candidates=4, total_seconds=30)` explores unique room-order permutations using solve_program, retains exact approved schedule, deduplicates exact labeled room geometry, stops on blocked program or attempt/candidate/time budget. Sequential single-worker calls; cooperative deadline, not hard process timeout. Proposals pending opening validation; no metrics, selection, CAD export or guaranteed diversity.

`plan_candidates` connects compilation, necessary feasibility, bounded generation, existing wall/door/entrance/window placement and cut validation, independent candidate audit and multiobjective comparison. Requires explicit budget/allowances and nonempty rules; fixed required checks, optional polygon containment. Derived metrics only compactness and requested window coverage (not airflow). No automatic selection, no CAD export, no full domain coordinator/agent integration. Runtime pending.

Agent opt-in commands `/planning prepare JSON`, `/planning run CODE`, `/planning select CANDIDATE_ID CODE`, `/planning clear` use session-local reviewed snapshots and one-use tokens outside LLM tool dispatch. Nonplanning messages invalidate session; knowledge revision checked. Explicit normalized inputs and rule snapshot required; no automatic natural-language translation, confirmed knowledge mapping, persistence, polygon input or CAD export. Existing agent flow unchanged outside session invalidation.

Selected candidate export uses session-local phase-specific one-use run/select/export codes. Revalidates approved room geometry and internal access/rules, cuts exact stored opening specs, uses existing DXF exporter and symbols, reads back geometry audit. New unique directory under output/approved_candidates with floorplan.dxf and report.json. No solver rerun, furniture/service generation, independent exterior approach recheck, visual verification or construction approval. Export failure cleans only newly allocated unpublished directory. Runtime pending.

Geometry review adapter compiles two required exact dimension constraints per scheduled room (width/length), preserving each alternative's dimensions and existing grid checks. Preflight returns blockers, compiled details and feasibility; geometry review exposes these and stop_reason. Empty requirements previously blocked the solver before any attempt. Retest existing benchmark before downstream acceptance.

Stabilization (dev): b0f6282 records RuntimeError topology attempts and labels corridor retry attempts; c43d0ee reports actual CP-SAT status on returned results and in final spatial failure messages; exception attempts remain UNKNOWN unless status is available in the error text. 1c4fed4 removes shadowed duplicate validator helpers and restores missing north/south shared-door checks using existing tolerances. No packing constraints or search budgets changed. Previous 170/170 applies to 7fa6486 only; new runtime verification pending. T2 and seven-room MCP packing root causes remain unresolved.

Stabilization: 166fdb4/c34cdd2 forward explicitly requested conceptual_design_mode through geometry review and production adapter (default false unchanged). b9e8394/4fb05ec recognize circulation as a topology hub and living alias; no room sizes changed. 94a53d1 preserves bounded solver diagnostics in candidate attempt reports. Runtime verification pending; no claim T2 or saved MCP schedule solved. Existing physical validation and explicit constraints retained.

- 2026-12-23: Production floorplan generator enables required window-host feasibility in bounded topology selection (366b493, 31e3474); existing physical window placement and blocked facades reused, including corridor retries. Direct solver callers retain opt-in default. Explicit setback envelope mismatch rejected and requested envelope recorded; historical caller input mismatch not traced. CP-SAT snake_case migration in furniture_placement, drawing_pipeline and geometry_engine (795cc6a, 47b4c71, 78a6f22); other modules not audited. No new dependency, simulation, tests or DXF. Window screening uses initial door positions and can reject candidates feasible after door relocation; airflow and daylight remain unverified. Honeybee/EnergyPlus deferred for detailed simulation.
