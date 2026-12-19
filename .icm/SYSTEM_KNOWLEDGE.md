# ArchAI ICM System Knowledge

**Purpose:** Single source of truth for approved decisions, active constraints, unresolved questions, and code references. Append-only with timestamps.

**Splitting Rule:** When any section exceeds ~50 lines or becomes a distinct topic, create `.icm/context/<topic>.md` and reference it here.

---

## 1. Decision Log

- **2026-12-17**: ICM workspace uses `.icm/` only; no existing files moved or restructured
- **2026-12-17**: Floorplan pipeline (topology, geometry, validation, DXF) stays as application code in `archai/` and `tools/` — NOT an ICM workflow
- **2026-12-17**: Room minimums defined in `archai/homeai/room_minimums.py` (authoritative source)
- **2026-12-17**: Single formal workflow: Requirements → Architecture with two mandatory human approval checkpoints
- **2026-12-17**: Routine work (debugging, research, testing, minor fixes) uses interactive chat with selective context loading
- **2026-12-17**: Phase 3.2 (Adjacency Constraints) — Implemented and verified. All 64 tests pass.
- **2026-12-17**: Phase 3.3 (Entrance & Circulation) — Implementation complete in code; tests not yet added. Functional blocker: bathroom accessible only through bedroom fails private-room transit validation.

---

## 2. Active Constraints (Referenced from Code — Do Not Duplicate Values)

| Constraint | Authoritative Source | Notes |
|------------|---------------------|-------|
| Room minimum areas & dimensions | `archai/homeai/room_minimums.py:ROOM_MINIMUMS` | Bedroom: 70 sq ft / 7 ft min; Bathroom: 35 sq ft / 5 ft min; etc. |
| Solver timeout | `tools/floorplan_generator.py:184` | 30 seconds |
| Max rooms per floorplan | `tools/floorplan_generator.py:31` | 20 rooms |
| Max plot dimension | `tools/floorplan_generator.py:32` | 5000 feet |
| Dimension validation rules | `tools/validation.py:validate_dimension` | Positive, finite, <= MAX_DIMENSION |
| Plot boundary validation | `archai/layout/validator.py:validate_bounds` | Rooms within plot with 0.01 ft tolerance |
| Overlap validation | `archai/layout/validator.py:validate_no_overlaps` | Epsilon 0.01 ft |
| Dimension exact-match validation | `archai/layout/validator.py:validate_room_dimensions` | 0.01 ft tolerance (quarter-foot precision) |
| Required adjacency minimum shared wall | `archai/layout/solver.py:399` | 1.0 ft (corner contact does NOT qualify) |
| Forbidden adjacency tolerance | `archai/layout/solver.py:419` | 0.01 ft (any shared wall violates) |
| Entrance opening width default | `tools/floorplan_generator.py:437` | 3.0 ft (configurable) |
| Access graph minimum shared wall | `archai/layout/solver.py:381` | Uses `opening_width_ft` parameter (default 3.0 ft) |
| CP-SAT coordinate scale | `archai/homeai/geometry_engine.py:53` | 4 (quarter-foot precision) |
| Minimum door wall (open flow) | `archai/homeai/geometry_engine.py:47` | 4.0 ft |
| Minimum door wall (direct door) | `archai/homeai/geometry_engine.py:48` | 3.0 ft |

**Rule:** When you need a constraint value, read the source file. Do not copy values into this document.

---

## 3. Unresolved Questions

- **[2026-12-17]** Parking allocation module — not in any candidate (per `FLOORPLAN_RESEARCH_REPORT.md`)
- **[2026-12-17]** Multi-story support — deferred per research report
- **[2026-12-17]** Natural language → constraint parser — not implemented; Architext does text→layout but not text→constraints
- **[2026-12-19]** Phase 3.3 circulation blocker — bathroom accessible only through bedroom; need design decision on corridor/passage handling

---

## 4. Authoritative Code References

| Domain | File | Key Exports |
|--------|------|-------------|
| Room minimums | `archai/homeai/room_minimums.py` | `ROOM_MINIMUMS`, `_DEFAULT_MIN` |
| Solver configuration | `tools/floorplan_generator.py` | `LayoutSolver.__init__`, `MAX_ROOMS`, `MAX_PLOT_DIMENSION` |
| Validation rules | `tools/validation.py` | `validate_dimension`, `validate_room_name`, `sanitize_filename`, `validate_output_path`, `MAX_DIMENSION` |
| Tool specification | `tools/floorplan_generator.py` | `TOOL_SPEC` (generate_floorplan) |
| Geometry engine | `archai/homeai/geometry_engine.py` | `LayoutGeometryEngine`, `CPSolver` |
| Topology generation | `archai/homeai/topology_generator.py` | `generate_topology_candidates` |
| Topology optimization | `archai/homeai/topology_optimizer.py` | `optimize_topologies` |
| Layout validation | `archai/layout/validator.py` | `validate_layout`, `validate_room_dimensions`, `validate_bounds`, `validate_no_overlaps` |
| DXF export | `archai/layout/dxf_export.py` | `export_layout_dxf`, `verify_dxf_geometry` |
| Agent system prompt | `agent.py` | `SYSTEM_PROMPT` (lines 63-90) |
| Tool registry | `tools/registry.py` | `registry` (singleton) |
| Constraint schema | `archai/homeai/constraint_schema.py` | `ConstraintKind`, `ConstraintStrength`, `ConstraintOrigin`, `ArchitecturalConstraint` |

---

## 5. Workflow State Tracking

| Workflow | Requirements Doc | Architecture Doc |
|----------|------------------|------------------|
| Requirements → Architecture | `.icm/workflows/requirements_to_architecture/requirements.md` | `.icm/workflows/requirements_to_architecture/architecture.md` |

**State values:** `draft` → `awaiting_approval` → `approved` → `superseded`

**Front-matter required on each workflow doc:**
```yaml
---
state: approved
approved_by: user
approved_at: 2026-12-17
supersedes: (previous doc path if any)
---
```

---

## 6. Research Notes Storage

Created on demand: `.icm/research/<topic>.md`

States: `active` → `archived`

---

## 7. Application Behavior Preservation

**Existing tests must pass after any ICM changes:**
- `test_floorplan_tool.py` — floorplan generator tool tests (34 tests)
- `test_layout.py` — layout solver/validator tests (9 tests)  
- `test_agent.py` — agent conversation tests (5 tests)
- `test_adjacency.py` — adjacency regression tests (16 tests)
- `test_envelope_generation.py` — envelope tests
- `test_solver_debug.py` — solver debug tests
- `test_solver_feasibility.py` — solver feasibility tests
- `main.py` — single-room DXF generation

**Existing runtime behavior unchanged:**
- `agent.py` conversational agent with FreeLLMAPI
- `tools/floorplan_generator.py` generate_floorplan tool
- `tools/dxf_generator.py` calculate_area, create_room_dxf tools
- `archai/layout/solver.py` LayoutSolver
- `archai/layout/validator.py` independent validation
- `archai/layout/dxf_export.py` DXF export

---

## 8. Phase Implementation Status

### Phase 3.2: Room Relationships (Adjacency) — ✅ Implemented & Verified

**Files modified:**
- `tools/floorplan_generator.py`: `required_adjacencies`/`forbidden_adjacencies` fields, validation, integration with `solve_with_adjacencies()`, `adjacency_validation` in results/JSON
- `test_floorplan_tool.py`: 8 new regression tests
- `agent.py`: updated system prompt for adjacency constraint handling

**Features verified:**
- Required adjacency: mandatory shared wall ≥ 1 ft; corner contact explicitly rejected
- Forbidden adjacency: no shared wall allowed
- Contradiction detection: same pair required AND forbidden → rejected
- Unknown room ID validation: rejected at tool level before solver
- Self-referential rejection: room cannot be adjacent to itself
- Backward compatibility: omitting adjacency fields preserves original behavior
- JSON export: `adjacency_validation` in both runtime and JSON file
- All existing guarantees preserved (dimensions, bounds, no-overlaps)

**Test results:** 64/64 pass across 4 test suites

---

### Phase 3.3: Entrance and Circulation — 🟡 Implemented in Code, Tests Pending

**Files modified:**
- `archai/homeai/constraint_schema.py`: Added `ConstraintKind.ENTRANCE_BOUNDARY`
- `archai/homeai/geometry_engine.py`: Added `DEFAULT_OPENING_WIDTH_FT = 3.0`, entrance boundary constraints in CP-SAT model
- `archai/layout/solver.py`: Extended `solve_with_adjacencies()` with `entrance_room_id`, `entrance_boundary`, `opening_width_ft`; added `_validate_adjacencies()` with entrance boundary validation, reachability BFS, private-room transit rejection
- `tools/floorplan_generator.py`: Extended `generate_floorplan()` with same parameters; updated `TOOL_SPEC`

**Features implemented:**
- Entrance boundary validation: entrance room must touch specified plot boundary with sufficient opening width
- Reachability from entrance: BFS traversal using configured opening width as minimum shared wall
- Private room transit rejection: detects when private bedrooms/bathrooms are used as unintended transit routes

**Entrance boundary values accepted:**
- Directional: `"south"` / `"front"` / `"z=0"` (bottom edge)
- Directional: `"north"` / `"back"` / `"z={plot_length}"` (top edge)
- Directional: `"west"` / `"left"` / `"x=0"` (left edge)
- Directional: `"east"` / `"right"` / `"x={plot_width}"` (right edge)

**Known functional blocker:** Original 4-room 30×40 benchmark (living, kitchen, bedroom, bathroom with entrance=living@south) fails because bathroom is only reachable through bedroom → private-room transit rejection triggers.

**Test additions needed (require user approval):**
- Valid entrance placement
- Invalid entrance boundary
- Reachable room graph
- Unreachable room detection
- Insufficient shared boundary for planned opening
- Private-room transit rejection
- Passage area accounting
- Impossible circulation constraints
- Preservation of existing adjacency and geometric guarantees

---

## 9. Known Limitations

- 2495+ OR-Tools deprecation warnings remain (Add, AddBoolOr, NewBoolVar, Value calls) — planned for follow-up
- No Vastu/directional constraint implementation (per project restrictions)
- Multi-story support deferred (per research report)
- Phase 3.3 entrance/circulation validation lacks permanent regression tests
- Conceptual design mode treats architectural defaults as recommendations only; not verified for building-code compliance