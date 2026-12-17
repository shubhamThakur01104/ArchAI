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

---

## 2. Active Constraints (Referenced from Code — Do Not Duplicate Values)

| Constraint | Authoritative Source | Notes |
|------------|---------------------|-------|
| Room minimum areas & dimensions | `archai/homeai/room_minimums.py:ROOM_MINIMUMS` | Bedroom: 70 sq ft / 7 ft min; Bathroom: 35 sq ft / 5 ft min; etc. |
| Solver timeout | `tools/floorplan_generator.py:32` | 30 seconds |
| Max rooms per floorplan | `tools/floorplan_generator.py:31` | 20 rooms |
| Max plot dimension | `tools/floorplan_generator.py:32` | 5000 feet |
| Dimension validation rules | `tools/validation.py:validate_dimension` | Positive, finite, <= MAX_DIMENSION |
| Plot boundary validation | `archai/layout/validator.py:validate_bounds` | Rooms must be within plot with 0.01 ft tolerance |
| Overlap validation | `archai/layout/validator.py:validate_no_overlaps` | Epsilon 0.01 ft |
| Dimension exact-match validation | `archai/layout/validator.py:validate_room_dimensions` | 0.01 ft tolerance (quarter-foot precision) |

**Rule:** When you need a constraint value, read the source file. Do not copy values into this document.

---

## 3. Unresolved Questions

- **[2026-12-17]** Parking allocation module — not in any candidate (per `FLOORPLAN_RESEARCH_REPORT.md`)
- **[2026-12-17]** Multi-story support — deferred per research report
- **[2026-12-17]** Natural language → constraint parser — not implemented; Architext does text→layout but not text→constraints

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
- `test_floorplan_tool.py` — floorplan generator tool tests
- `test_layout.py` — layout solver/validator tests  
- `test_agent.py` — agent conversation tests
- `main.py` — single-room DXF generation

**Existing runtime behavior unchanged:**
- `agent.py` conversational agent with FreeLLMAPI
- `tools/floorplan_generator.py` generate_floorplan tool
- `tools/dxf_generator.py` calculate_area, create_room_dxf tools
- `archai/layout/solver.py` LayoutSolver
- `archai/layout/validator.py` independent validation
- `archai/layout/dxf_export.py` DXF export