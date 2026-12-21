# ArchAI ICM Capability Registry

**Purpose:** Document when to use each existing capability. No invented capabilities.

---

## 1. Claude Code Skills (Project/Global)

| Skill | Invocation | When to Use | When NOT to Use |
|-------|------------|-------------|-----------------|
| `architect` | `/architect` | Client design via ArchAI MCP, no source changes | Development or setup |
| `developer` | `/developer` | Explicitly authorized development or local verification | Client design |
| `ecc:code-explorer` | `Skill("ecc:code-explorer")` | Understanding unfamiliar code, tracing execution paths, mapping architecture layers | Simple lookups you can do with Grep/Read |
| `ecc:code-architect` | `Skill("ecc:code-architect")` | Designing new feature architecture, analyzing codebase patterns | Minor bug fixes, single-file changes |
| `ecc:feature-dev` | `Skill("ecc:feature-dev")` | Implementing approved features with codebase understanding | Research, debugging, unapproved work |
| `ecc:planner` | `Skill("ecc:planner")` | Multi-step implementation plans, risk assessment | Single-file changes, trivial tasks |
| `ecc:python-review` | `Skill("ecc:python-review")` | **Mandatory** after any Python code change | Non-Python code |
| `ecc:systematic-debugging` | `Skill("ecc:systematic-debugging")` | Any bug, test failure, unexpected behavior — **before proposing fixes** | Working code changes |
| `ecc:deep-research` | `Skill("ecc:deep-research")` | Multi-source investigation with citations, competitive analysis | Quick fact checks, known answers |
| `ecc:search-first` | `Skill("ecc:search-first")` | Finding existing patterns in codebase before writing new code | Known file locations |
| `ecc:plan-prd` | `Skill("ecc:plan-prd")` | Writing requirements documents (PRDs) | Architecture design |

**Note:** Skills are invoked via the `Skill` tool. Do not call agents directly for these — use the skill system.

---

## 2. MCP Servers

| Server | Tool Prefix | Capability | When to Use |
|--------|-------------|------------|-------------|
| `archai` (local setup pending) | `mcp__archai__*` | Persistent requirements, feasibility, revisions, approved floorplan generation | Client architectural projects; see agent-ai-tools.md |
| `blender` | `mcp__blender__*` | 3D generation, rendering, scene inspection | Only when user explicitly requests 3D assets or Blender operations |

---

## 3. ArchAI Runtime Functions (Python Libraries)

**These are application runtime functions — NOT development workflow capabilities.**
Documented here for reference; invoked by application code, not by ICM workflows.

| Module | Key Functions/Classes | Called By | Authoritative Source |
|--------|----------------------|-----------|---------------------|
| `archai.homeai.geometry_engine` | `LayoutGeometryEngine`, `CPSolver` | `archai.layout.solver` | `archai/homeai/geometry_engine.py` |
| `archai.homeai.topology_generator` | `generate_topology_candidates` | `archai.layout.solver` | `archai/homeai/topology_generator.py` |
| `archai.homeai.topology_optimizer` | `optimize_topologies` | `archai.layout.solver` | `archai/homeai/topology_optimizer.py` |
| `archai.homeai.candidate_contract` | `LayoutCandidate`, `SolvedRect` | `archai.layout.solver` | `archai/homeai/candidate_contract.py` |
| `archai.layout.solver` | `LayoutSolver`, `solve_layout` | `archai.layout.service_assets` | `ServiceAssetRenderer.electrical/plumbing/report` | Electrical and plumbing DXF exporters | `archai/layout/service_assets.py` |
| `archai.layout.furniture_assets` | `render_furniture` | `drawing_pipeline.build_drawing` | `archai/layout/furniture_assets.py` |
| `archai.layout.asset_loader` | `AssetCatalog.get/search/path`, `AssetLoader.insert` | Explicit Python caller; pipeline integration pending | `archai/layout/asset_loader.py` |
| `tools.floorplan_generator` | `archai/layout/solver.py` |
| `archai.layout.validator` | `validate_layout`, `validate_room_dimensions`, `validate_bounds`, `validate_no_overlaps` | `tools.floorplan_generator` | `archai/layout/validator.py` |
| `archai.layout.dxf_export` | `export_layout_dxf`, `verify_dxf_geometry` | `tools.floorplan_generator` | `archai/layout/dxf_export.py` |
| `tools.floorplan_generator` | `generate_floorplan` (tool spec) | `agent.py` via registry | `tools/floorplan_generator.py` |
| `tools.dxf_generator` | `calculate_area`, `create_room_dxf` (tool specs) | `agent.py` via registry | `tools/dxf_generator.py` |
| `tools.registry` | `registry.register`, `registry.execute` | `agent.py`, `tools.floorplan_generator` | `tools/registry.py` |
| `tools.validation` | `validate_dimension`, `validate_room_name`, `sanitize_filename`, `validate_output_path` | `tools.floorplan_generator` | `tools/validation.py` |

**Key distinction:** These are called by the **application** (`agent.py`, floorplan generator). The ICM workspace does NOT wrap them in development workflows.

---

## 4. Local Scripts/Tools

| Tool | Command | Purpose | When to Use |
|------|---------|---------|-------------|
| `pytest` | `pytest test_*.py -v` | Run all tests | "Run tests" route |
| `python -m tools.floorplan_generator` | Direct module execution | Debug floorplan generation directly | Debugging floorplan tool |
| `python agent.py` | Run conversational agent | Manual agent testing | Testing agent interactively |
| `python main.py` | Single-room DXF generator | Standalone room DXF creation | Testing DXF output |
| ICM workspace mapping | Consult `ROOT_MAP.md` → feature group → source files | Locate feature implementation files without exploring entire repo | Token-efficient development: find relevant code for a feature request |
| Asset inventory & lookup | `assets/catalog.json` + `.icm/ASSET_MAP.md` | Canonical machine-readable registry + routing doc | Resolve asset category, ID, bbox, path from filename or search alias; runtime lookup implemented in `archai/layout/asset_loader.py` |

---

## 5. Capability Selection Rules

1. **Prefer skills over agents** for process tasks (planning, debugging, review, research)
2. **Use agents** only for independent parallel work (broad searches, multi-file analysis)
3. **Never invent capabilities** — if not listed here, it doesn't exist
4. **Verify existence** before invoking — check this registry first
5. **Runtime functions ≠ development capabilities** — don't confuse application code with workspace tools