# ArchAI Progress Tracker

**Purpose:** Single roadmap and development status. Updated after every completed task. Authoritative for roadmap and development status.

**Rule:** Do not duplicate progress information across documents. PROGRESS.md is the single source of truth for development status.

---

## Roadmap

| Phase | Capability | Status | Evidence | Acceptance Criteria | Blockers |
|-------|------------|--------|----------|---------------------|----------|
| 1 | AI agent + tool integration | ✅ Implemented | `agent.py`, `tools/registry.py`, `tools/floorplan_generator.py` | Natural language → structured args → solver → validation → DXF/JSON | None |
| 2 | Basic geometry engine (CP-SAT room placement) | ✅ Implemented | `archai/homeai/geometry_engine.py`, `archai/layout/solver.py`, `test_layout.py` (9/9 pass) | Rooms placed on plot with exact dimensions, no overlaps, within bounds | None |
| 3 | Room relationships, entrance & circulation | 🟡 In progress (3.3) | See Phase 3 detail below | Adjacency constraints, entrance placement, circulation validation, private-room transit rejection | Bathroom accessible only through bedroom fails validation |
| 4 | Setbacks & building footprint | ⏳ Pending | — | Setback parameters, buildable envelope calculation | — |
| 5 | Physical wall generation | ⏳ Pending | — | Wall thickness, wall polygons from room edges | — |
| 6 | Door placement | ⏳ Pending | — | Door swing, placement on shared walls ≥ min width | — |
| 7 | Window placement | ⏳ Pending | — | Window placement on exterior walls | — |
| 8 | Architectural dimensions & annotations | ⏳ Pending | — | Dimension lines, room labels, area annotations | — |
| 9 | Visual preview & CAD export | 🟡 Partial | DXF export works (`archai/layout/dxf_export.py`), no visual preview | DXF + visual preview (SVG/HTML) | Visual preview not implemented |
| 10 | End-to-end functional evaluation | ⏳ Pending | — | Benchmark suite, regression coverage, CI | No benchmark suite |

---

## Phase 3 Detail: Room Relationships, Entrance & Circulation

### Phase 3.1: Topology Generation (Prior)
- **Status:** ✅ Implemented
- **Files:** `archai/homeai/topology_generator.py`, `archai/homeai/topology_optimizer.py`
- **Tests:** `test_adjacency.py` (16/16 pass)

### Phase 3.2: Adjacency Constraints — ✅ Implemented & Verified
- **Status:** ✅ Complete
- **Completion date:** 2026-12-17
- **Files modified:**
  - `tools/floorplan_generator.py`: `required_adjacencies`/`forbidden_adjacencies` fields, validation, integration with `solve_with_adjacencies()`, `adjacency_validation` in results/JSON
  - `test_floorplan_tool.py`: 8 new regression tests
  - `agent.py`: updated system prompt for adjacency constraint handling
- **Features verified:**
  - Required adjacency: mandatory shared wall ≥ 1 ft; corner contact explicitly rejected
  - Forbidden adjacency: no shared wall allowed
  - Contradiction detection: same pair required AND forbidden → rejected
  - Unknown room ID validation: rejected at tool level before solver
  - Self-referential rejection: room cannot be adjacent to itself
  - Backward compatibility: omitting adjacency fields preserves original behavior
  - JSON export: `adjacency_validation` in both runtime and JSON file
  - All existing guarantees preserved (dimensions, bounds, no-overlaps)
- **Test results:** 64/64 pass across 4 test suites (`test_adjacency.py`: 16, `test_floorplan_tool.py`: 34, `test_layout.py`: 9, `test_agent.py`: 5)
- **Evidence:** All test suites pass; live flow verified

### Phase 3.3: Entrance and Circulation — 🟡 Implemented in Code, Tests Pending
- **Status:** Implementation complete; regression tests not added
- **Files modified:**
  - `archai/homeai/constraint_schema.py`: Added `ConstraintKind.ENTRANCE_BOUNDARY`
  - `archai/homeai/geometry_engine.py`: Added `DEFAULT_OPENING_WIDTH_FT = 3.0`, entrance boundary constraints in CP-SAT model
  - `archai/layout/solver.py`: Extended `solve_with_adjacencies()` with `entrance_room_id`, `entrance_boundary`, `opening_width_ft`; added `_validate_adjacencies()` with entrance boundary validation, reachability BFS, private-room transit rejection
  - `tools/floorplan_generator.py`: Extended `generate_floorplan()` with same parameters; updated `TOOL_SPEC`
- **Features implemented:**
  - Entrance boundary validation: entrance room must touch specified plot boundary with sufficient opening width
  - Reachability from entrance: BFS traversal using configured opening width as minimum shared wall
  - Private room transit rejection: detects when private bedrooms/bathrooms are used as unintended transit routes
- **Entrance boundary values accepted:**
  - `"south"` / `"front"` / `"z=0"` (bottom edge)
  - `"north"` / `"back"` / `"z={plot_length}"` (top edge)
  - `"west"` / `"left"` / `"x=0"` (left edge)
  - `"east"` / `"right"` / `"x={plot_width}"` (right edge)
- **Known functional blocker:** Original 4-room 30×40 benchmark (living, kitchen, bedroom, bathroom with entrance=living@south) fails because bathroom is only reachable through bedroom → private-room transit rejection triggers.
- **Test additions needed (require user approval):**
  - Valid entrance placement
  - Invalid entrance boundary
  - Reachable room graph
  - Unreachable room detection
  - Insufficient shared boundary for planned opening
  - Private-room transit rejection
  - Passage area accounting
  - Impossible circulation constraints
  - Preservation of existing adjacency and geometric guarantees
- **Next task:** Add permanent regression tests for Phase 3.3 features; resolve circulation blocker (design decision on corridor/passage handling)

---

## Immediate Next Task

**Add Phase 3.3 regression tests and resolve circulation blocker.**

Options for circulation blocker:
1. Allow private-room transit with explicit user override
2. Add corridor/passage room type to provide alternate access
3. Relax private-room transit rejection for bathrooms attached to bedrooms
4. Require user to specify circulation paths explicitly

Decision required before proceeding.

---

## Verification Checklist

After any task completion, verify:
- [ ] All existing tests pass (`python -m pytest tests/ -v`)
- [ ] `python main.py` generates valid DXF
- [ ] No regression in Phase 3.2 features (64 tests)
- [ ] PROGRESS.md updated with new status
- [ ] SYSTEM_KNOWLEDGE.md updated if new constraints/decisions discovered

---

## Historical Completion Log

| Date | Task | Phase | Outcome |
|------|------|-------|---------|
| 2026-12-17 | ICM workspace setup | Meta | 8 ICM files created, 38/38 tests pass |
| 2026-12-17 | Phase 3.2 Adjacency Constraints | 3.2 | 64/64 tests pass, all features verified |
| 2026-12-17 | Phase 3.3 Entrance & Circulation (code) | 3.3 | Implementation complete, tests pending |
| 2026-12-19 | Documentation consolidation | Meta | README.md, SYSTEM_KNOWLEDGE.md, PROGRESS.md created/updated |
| 2026-12-19 | LibreCAD automation PoC | Meta | Verified ezdxf DXF creation, verification, modification; LibreCAD opens DXF but has no automation API |

---

## Acceptance Criteria by Phase

### Phase 1 (Complete)
- [x] Agent registers tools and executes them
- [x] Natural language parsed to structured arguments
- [x] Tool results returned to agent

### Phase 2 (Complete)
- [x] CP-SAT solver places rooms with exact dimensions
- [x] No overlaps, within bounds validation
- [x] DXF export with geometry verification
- [x] 9/9 layout tests pass

### Phase 3.2 (Complete)
- [x] Required adjacency: shared wall ≥ 1 ft
- [x] Forbidden adjacency: no shared wall
- [x] Contradiction detection
- [x] Unknown room ID rejection
- [x] Self-referential rejection
- [x] Backward compatibility
- [x] JSON export with adjacency_validation
- [x] 64/64 tests pass

### Phase 3.3 (In Progress)
- [x] Entrance boundary validation (CP-SAT + post-solve)
- [x] Reachability BFS from entrance
- [x] Private-room transit rejection
- [ ] Regression tests added
- [ ] Circulation blocker resolved
- [ ] All 64+ existing tests still pass

### Phase 4 (Pending)
- [ ] Setback parameters in floorplan generator
- [ ] Buildable envelope calculation
- [ ] Solver respects envelope

### Phase 5 (Pending)
- [ ] Wall thickness parameter
- [ ] Wall polygons from room edges
- [ ] Wall DXF layer

### Phase 6 (Pending)
- [ ] Door placement on shared walls ≥ min width
- [ ] Door swing direction
- [ ] Door DXF layer

### Phase 7 (Pending)
- [ ] Window placement on exterior walls
- [ ] Window sizing rules
- [ ] Window DXF layer

### Phase 8 (Pending)
- [ ] Dimension lines between room corners
- [ ] Room labels with type and area
- [ ] Area annotations
- [ ] Annotation DXF layer

### Phase 9 (Partial)
- [x] DXF export
- [ ] SVG/HTML visual preview
- [ ] Interactive viewer

### Phase 10 (Pending)
- [ ] Benchmark suite
- [ ] Regression coverage targets
- [ ] CI integration