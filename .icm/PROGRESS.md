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
| 8 | Dimensions & annotations | Partial — DXF dimensions exist; annotation pipeline partial | `dxf_export.py:draw_dimension()` | Full annotation layer pending |
| 9 | Visual preview & CAD export | DXF verified; SVG/HTML export exists; visual preview basic | `dxf_export.py`, `svg_export.py` | No interactive viewer |
| 10 | End-to-end evaluation | Pending | — | No benchmark suite / CI |

---

## Current Status Summary

- **Adjacency (3.2):** Code implemented and verified historically (64/64 across 4 suites, 2026-12-17). Not re-verified this session.
- **Entrance & circulation (3.3):** Code implemented (entrance boundary, reachability BFS, private-room transit rejection). Historical: 4-room 30×40 benchmark fails because bathroom is only reachable through bedroom. Regression tests not added.
- **Electrical/Plumbing/Structural/Multistorey/Estimation:** Modules exist with pipeline/export entry points; integration into the floorplan generator tool and runtime verification not established.
- **LibreCAD:** `tools/cad_tools.py` exists (ezdxf create/modify/inspect/verify + `open_in_librecad` launch); LibreCAD has no automation API (2026-12-19 PoC).

---

## Blockers & Next Task

**Blocker:** Phase 3.3 circulation — 4-room benchmark fails private-room transit rejection.

**Immediate next task:** Add permanent regression tests for Phase 3.3 and resolve the circulation blocker. Options: (1) allow private-room transit with explicit override; (2) add corridor/passage room type; (3) relax transit rejection for bathrooms attached to bedrooms; (4) require explicit circulation paths. Decision required.

---

## Verification (informational)

- Historical: 64/64 tests across 4 suites (2026-12-17); 9/9 layout; 16/16 adjacency; 5 agent tests. These are historical results, not a current verification run. Re-run `python -m pytest tests/ -v` only when code changes are made.

---

## Historical Completion Log

| Date | Task | Outcome |
|------|------|---------|
| 2026-12-17 | ICM workspace setup | 8 ICM files, 38/38 tests pass |
| 2026-12-17 | Phase 3.2 Adjacency Constraints | 64/64 tests pass, features verified |
| 2026-12-17 | Phase 3.3 Entrance & Circulation (code) | Implementation complete, tests pending |
| 2026-12-19 | Documentation consolidation | README/SYSTEM_KNOWLEDGE/PROGRESS created/updated |
| 2026-12-19 | LibreCAD automation PoC | ezdxf DXF create/verify/modify works; LibreCAD has no automation API |
| 2026-12-20 | ICM modular context restructure | 11 context docs; ROOT_MAP sole mandatory doc; source unmodified |

## Permanent knowledge management (2026-12-20)

Documentation rulebooks established: ARCHITECTURAL_RULES.md (ARC-001–012), DEVELOPMENT_RULES.md (ENG-001–010), LESSONS_LEARNED.md (LES-001–006). ROOT_MAP.md routes development to these files. No runtime code changed or tests executed in this documentation task.

Latest user-reported CASE A execution succeeded and generated DXF, but appropriate bedroom/shared-bathroom circulation and visual acceptance remain unverified. Follow ARC-001–005; do not relax private transit to pass benchmarks. Current implementation work may be ahead of this branch; reconcile progress with the active development branch before merging, preserving newer evidence. Next acceptance: inspect actual door pairs and editable DXF in LibreCAD.
