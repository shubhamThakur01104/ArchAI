# ArchAI ICM System Knowledge

**Purpose:** Shared architectural contracts, active constraints, unresolved questions, code references. Append-only with timestamps.
**Splitting Rule:** Sections >~50 lines or distinct topics → `.icm/context/<topic>.md` (referenced here).

---

## 1. Decision Log

- **2026-12-17**: ICM uses `.icm/` only; floorplan pipeline stays application code (`archai/`, `tools/`) — NOT an ICM workflow
- **2026-12-17**: Room minimums authoritative in `archai/homeai/room_minimums.py`
- **2026-12-17**: Single formal workflow: Requirements → Architecture, two mandatory approval checkpoints
- **2026-12-17**: Routine work uses interactive chat with selective context loading
- **2026-12-20**: Modular context created under `.icm/context/`; `ROOT_MAP.md` is the sole mandatory ICM startup doc

---

## 2. Application Architecture

- **Pipeline:** `agent.py` (tool calling) → `tools/floorplan_generator.py` (validation) → `archai/layout/solver.py` (CP-SAT) → `archai/layout/validator.py` (independent validation) → `dxf_export.py` / `svg_export.py` (export)
- **Entry points:** `generate_floorplan()` tool; `ArchAI_Agent.run_tool_loop()`; `main.py` (single-room DXF)
- **Constraints schema:** `constraint_schema.py` — `ConstraintKind`, `ConstraintStrength`, `ConstraintOrigin`, `ArchitecturalConstraint`
- **Geometry engine:** `geometry_engine.py` — `LayoutGeometryEngine`, `CPSolver`
- **Topology:** `topology_generator.py` (`generate_topology_candidates`), `topology_optimizer.py` (`optimize_topologies`)
- **Drawing pipeline:** `drawing_pipeline.py` — `build_drawing(...)` orchestrates walls → openings → furniture → analysis → export
- **Cross-feature contract:** rooms (solved rectangles) → walls (`wall_generator.py`) → openings (door/window/entrance placement) → furniture (`furniture_placement.py`) → analysis (`circulation_analysis.py`, `drawing_quality.py`) → exports (`dxf_export.py`, `svg_export.py`)

---

## 3. Active Constraints (Authoritative Source — Do Not Duplicate Values)

| Constraint | Source |
|------------|--------|
| Room minimum areas/dimensions | `archai/homeai/room_minimums.py:ROOM_MINIMUMS` |
| Solver timeout / max rooms / max plot | `tools/floorplan_generator.py` (30s, 20 rooms, 5000 ft) |
| Dimension validation | `tools/validation.py:validate_dimension` |
| Bounds / overlap / exact-match validation | `archai/layout/validator.py` (0.01 ft tolerances) |
| Required adjacency min shared wall | `archai/layout/solver.py:399` (1.0 ft; corner contact excluded) |
| Forbidden adjacency tolerance | `archai/layout/solver.py:419` (0.01 ft) |
| Entrance opening width default | `tools/floorplan_generator.py:437` (3.0 ft) |
| Access graph min shared wall | `archai/layout/solver.py:381` |
| CP-SAT coordinate scale | `archai/homeai/geometry_engine.py:53` (4) |
| Min door wall (open flow / direct door) | `archai/homeai/geometry_engine.py:47-48` (4.0 / 3.0 ft) |

**Rule:** Read the source file for values; do not copy them here.

---

## 4. Unresolved Questions

- Parking allocation module — not in any candidate (per `FLOORPLAN_RESEARCH_REPORT.md`)
- Multi-story support — deferred per research report
- Natural language → constraint parser — not implemented (Architext does text→layout, not text→constraints)
- Phase 3.3 circulation blocker — bathroom reachable only through bedroom; design decision needed on corridor/passage handling

---

## 5. Workflow State Tracking

| Workflow | Requirements Doc | Architecture Doc |
|----------|------------------|------------------|
| Requirements → Architecture | `.icm/workflows/requirements_to_architecture/requirements.md` | `.icm/workflows/requirements_to_architecture/architecture.md` |

**States:** `draft` → `awaiting_approval` → `approved` → `superseded` (two mandatory human approval checkpoints)

---

## 6. Research Notes & Cross-Feature References

- Research notes: `.icm/research/<topic>.md` (states: `active` → `archived`)
- Detailed per-feature contracts: `.icm/context/<feature>.md` (index in `ROOT_MAP.md`)
- Electrical/Plumbing/Structural/Multistorey/Estimation modules have pipeline/export entry points but are not yet integrated first-class phases of the floorplan generator tool

---

## 7. Known Limitations

- OR-Tools deprecation warnings remain (Add/AddBoolOr/NewBoolVar/Value) — planned follow-up
- No Vastu/directional constraint implementation (per project restrictions)
- No natural-language → constraint parser
- Multi-story support deferred
- Conceptual design mode treats architectural defaults as recommendations only; not verified for building-code compliance
- Phase 3.3 circulation blocker unresolved (current status in `PROGRESS.md`)