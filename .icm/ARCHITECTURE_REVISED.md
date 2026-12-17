# ArchAI ICM Architecture - Revised Proposal

**Status:** Draft for approval | **Date:** 2026-12-17

---

## Summary of Changes from Previous Proposal

| Issue | Previous Approach | Revised Approach |
|-------|-------------------|------------------|
| 1. AI workspace vs App runtime | Conflated development workflow with floorplan pipeline | Separate: ICM manages **development of ArchAI**; floorplan pipeline stays as application code |
| 2. Formal workflow | Added extra mandatory human checkpoints | Only **Requirements → Architecture** with explicit approval gates; routine tasks stay in interactive chat |
| 3. Project preservation | Proposed restructuring | All existing files preserved; new ICM files only in `.icm/` directory |
| 4. Working documents | Template placeholders | Actual documents created **when work requires them** with explicit state tracking |
| 5. Context routing | Scattered across files | Single **Root Map** with concise routing table |
| 6. Capability integration | Proposed new agents/skills | Registry of **existing** capabilities (skills, MCP, tools) with when-to-use guidance |
| 7. Source of truth | Risked duplicating domain rules | Code is authoritative; docs reference code locations |
| 8. Continuous improvement | Lesson recording only | **Correct authoritative source files** after approval |
| 9. Workflow state | Implicit in conversation | Explicit states: `draft`, `awaiting_approval`, `approved`, `superseded` |
| 10. Minimal system | Added folders for "completeness" | Only 5 core ICM components, no extra folders |

---

## 1. Folder Tree

```
G:\Architect\ArchAI\
├── .icm/                          # ICM workspace (NEW - only ICM files here)
│   ├── ROOT_MAP.md                # Single routing entry point
│   ├── CAPABILITY_REGISTRY.md     # When to use each existing capability
│   ├── SYSTEM_KNOWLEDGE.md        # Shared facts, decisions, constraints
│   ├── workflows/
│   │   └── requirements_to_architecture/
│   │       ├── CONTRACT.md        # Input/Do/Output/Human Check contracts
│   │       ├── requirements.md    # Created when needed (state: draft|awaiting_approval|approved|superseded)
│   │       └── architecture.md    # Created when needed (state: draft|awaiting_approval|approved|superseded)
│   └── scripts/                   # Only genuinely necessary deterministic scripts
├── archai/                        # EXISTING - Application runtime (UNCHANGED)
│   ├── homeai/                    # Geometry engine, topology, validation
│   └── layout/                    # Solver, validator, DXF export
├── tools/                         # EXISTING - Agent tools (UNCHANGED)
│   ├── floorplan_generator.py
│   ├── dxf_generator.py
│   ├── registry.py
│   └── validation.py
├── agent.py                       # EXISTING - Conversational agent (UNCHANGED)
├── main.py                        # EXISTING - Single-room DXF generator (UNCHANGED)
├── test_*.py                      # EXISTING - Tests (UNCHANGED)
├── requirements.txt               # EXISTING - Dependencies (UNCHANGED)
├── .env / .env.example            # EXISTING - Config (UNCHANGED)
├── output/                        # EXISTING - Generated DXF/JSON (UNCHANGED)
├── experiments/                   # EXISTING - Research notebooks (UNCHANGED)
└── FLOORPLAN_RESEARCH_REPORT.md   # EXISTING - Research (UNCHANGED)
```

**Key principle:** Only `.icm/` and its contents are new. Everything else is preserved exactly.

---

## 2. Component Responsibilities

### 2.1 Root Map (`.icm/ROOT_MAP.md`)
Single entry point for routing natural-language requests. Defines for each route:
- Required context (what MUST be loaded)
- Optional context (what MAY help)
- Skip context (what should NOT be loaded to save tokens)
- Relevant capabilities (from Capability Registry)
- Output destination (where results go)

### 2.2 Stage Folders with Contracts (`.icm/workflows/requirements_to_architecture/`)
Only **one** formal workflow: **Requirements → Architecture** with human approval gates.

Each stage has a `CONTRACT.md` defining:
| Contract | Purpose |
|----------|---------|
| **Input** | What artifacts/state must exist before starting |
| **Do** | What work is performed (steps, capabilities used) |
| **Output** | What artifacts are produced, where stored, what state they enter |
| **Human Check** | Explicit approval required before next stage |

### 2.3 Meaningful Human Checkpoints
Only **two** mandatory checkpoints:
1. **Requirements approved** → Architecture phase begins
2. **Architecture approved** → Implementation begins (via normal chat, not ICM workflow)

Routine work (debugging, research, testing, minor fixes) happens in interactive chat **without** ICM workflow overhead.

### 2.4 Shared System Knowledge (`.icm/SYSTEM_KNOWLEDGE.md`)
Single source of truth for:
- Approved decisions with dates
- Active constraints (from code, not invented)
- Unresolved questions with owners
- Cross-references to authoritative code locations
- **No duplication** of dynamic values (room minimums, solver params, etc.)

### 2.5 Small Deterministic Scripts (`.icm/scripts/`)
Only created when genuinely necessary (e.g., a validation script that must run identically every time). Prefer existing tools (`pytest`, `python -m`, registry execution).

---

## 3. Root Map - Routing Table

| User Request | Required Context | Optional Context | Skip Context | Capabilities | Output Destination |
|--------------|------------------|------------------|--------------|--------------|---------------------|
| "Explain the project" | `SYSTEM_KNOWLEDGE.md`, `archai/**/*.py` (read-only) | `FLOORPLAN_RESEARCH_REPORT.md` | Workflow docs | `ecc:code-explorer` | Terminal response |
| "What should I work on next?" | `SYSTEM_KNOWLEDGE.md` (unresolved questions), `requirements.md` (if approved) | `architecture.md` (if approved) | Workflow contracts | — | Terminal response |
| "I have a new feature idea" | `ROOT_MAP.md`, `SYSTEM_KNOWLEDGE.md` | — | — | — | `.icm/workflows/requirements_to_architecture/requirements.md` (state: `draft`) |
| "Research a solution" | `SYSTEM_KNOWLEDGE.md`, relevant code files | `FLOORPLAN_RESEARCH_REPORT.md` | Workflow docs | `ecc:deep-research`, `ecc:search-first` | Research notes in chat; may create `.icm/research/<topic>.md` |
| "Prepare requirements" | `ROOT_MAP.md`, `CONTRACT.md` (Input), `SYSTEM_KNOWLEDGE.md` | Existing requirements | — | `ecc:plan-prd` | `.icm/workflows/requirements_to_architecture/requirements.md` (state: `draft` → `awaiting_approval`) |
| "Design the architecture" | `requirements.md` (state: `approved`), `CONTRACT.md` (Input), `SYSTEM_KNOWLEDGE.md`, relevant code | — | — | `ecc:code-architect`, `ecc:planner` | `.icm/workflows/requirements_to_architecture/architecture.md` (state: `draft` → `awaiting_approval`) |
| "Implement an approved feature" | `architecture.md` (state: `approved`), relevant code | `requirements.md` | Workflow contracts | `ecc:feature-dev`, `ecc:python-patterns` | Code changes in `archai/`, `tools/`, `agent.py` |
| "Debug this problem" | Relevant code files, error logs | `SYSTEM_KNOWLEDGE.md` (known issues) | Workflow docs | `ecc:systematic-debugging`, `ecc:python-review` | Fix in place; update `SYSTEM_KNOWLEDGE.md` if new constraint discovered |
| "Review the code" | Changed files (git diff) | `SYSTEM_KNOWLEDGE.md` | Workflow docs | `ecc:python-review`, `ecc:code-review` | Terminal findings; may update `SYSTEM_KNOWLEDGE.md` |
| "Run tests" | `test_*.py`, `requirements.txt` | — | Workflow docs | `pytest` | Terminal output |
| "Continue previous work" | `SYSTEM_KNOWLEDGE.md` (last state), relevant workflow doc state | — | — | — | Resume from documented state |

---

## 4. Workflow Contracts: Requirements → Architecture

### 4.1 Requirements Stage (`.icm/workflows/requirements_to_architecture/CONTRACT.md`)

```markdown
# Requirements Stage Contract

## Input
- User feature idea (from chat)
- SYSTEM_KNOWLEDGE.md (current constraints, decisions, unresolved questions)
- Existing codebase (archai/, tools/, agent.py) for reference

## Do
1. Clarify scope with user (interactive chat)
2. Write software requirements (functional + non-functional)
3. Reference authoritative code locations for any domain constraints
4. Mark state: `draft` → `awaiting_approval`

## Output
- File: `.icm/workflows/requirements_to_architecture/requirements.md`
- State: `awaiting_approval`
- Contains: feature overview, functional requirements, non-functional requirements, acceptance criteria, open questions, code references

## Human Check
- **Mandatory**: User reviews and explicitly approves requirements
- User may: approve, request changes, or reject
- On approval: state → `approved`, Architecture stage may begin
- On changes: state → `draft`, repeat Do phase
```

### 4.2 Architecture Stage (`.icm/workflows/requirements_to_architecture/CONTRACT.md`)

```markdown
# Architecture Stage Contract

## Input
- requirements.md (state: `approved`)
- SYSTEM_KNOWLEDGE.md
- Existing codebase (for patterns, conventions, integration points)

## Do
1. Design software architecture (components, interfaces, data flow, integration points)
2. Reference existing patterns in archai/, tools/, agent.py
3. Identify affected files and new files needed
4. Mark state: `draft` → `awaiting_approval`

## Output
- File: `.icm/workflows/requirements_to_architecture/architecture.md`
- State: `awaiting_approval`
- Contains: component diagram (text), interface specs, data models, file change list, integration plan, risks/mitigations

## Human Check
- **Mandatory**: User reviews and explicitly approves architecture
- User may: approve, request changes, or reject
- On approval: state → `approved`, Implementation begins via normal chat
- On changes: state → `draft`, repeat Do phase
```

---

## 5. Output Locations & State Tracking

| Artifact | Location | State Values | State Transitions |
|----------|----------|--------------|-------------------|
| Requirements | `.icm/workflows/requirements_to_architecture/requirements.md` | `draft` → `awaiting_approval` → `approved` → `superseded` | User approval moves forward; new feature supersedes |
| Architecture | `.icm/workflows/requirements_to_architecture/architecture.md` | `draft` → `awaiting_approval` → `approved` → `superseded` | User approval moves forward; new feature supersedes |
| Research notes | `.icm/research/<topic>.md` (created on demand) | `active` → `archived` | Manual |
| System knowledge | `.icm/SYSTEM_KNOWLEDGE.md` | Single living document | Append-only with timestamps |

**Each workflow document header includes:**
```markdown
---
state: approved
approved_by: user
approved_at: 2026-12-17
supersedes: (previous doc path if any)
---
```

---

## 6. Capability Registry (`.icm/CAPABILITY_REGISTRY.md`)

### 6.1 Claude Code Skills (Project/Global)
| Skill | When to Use | When NOT to Use |
|-------|-------------|-----------------|
| `ecc:code-explorer` | Understanding unfamiliar code | Simple lookups you can do with Grep/Read |
| `ecc:code-architect` | Designing new feature architecture | Minor bug fixes |
| `ecc:feature-dev` | Implementing approved features | Research/debugging |
| `ecc:planner` | Multi-step implementation plans | Single-file changes |
| `ecc:python-review` | Reviewing Python changes (mandatory post-edit) | Non-Python code |
| `ecc:systematic-debugging` | Any bug, test failure, unexpected behavior | Working code changes |
| `ecc:deep-research` | Multi-source investigation with citations | Quick fact checks |
| `ecc:search-first` | Finding existing patterns in codebase | Known locations |
| `ecc:plan-prd` | Writing requirements documents | Architecture design |

### 6.2 MCP Servers
| Server | Capability | When to Use |
|--------|------------|-------------|
| `blender` | 3D generation, rendering | Only when user explicitly requests 3D assets |

### 6.3 ArchAI Runtime Functions (Python Libraries - NOT for Development Workflow)
| Module | Purpose | Called By |
|--------|---------|-----------|
| `archai.homeai.geometry_engine` | CP-SAT layout solving | `tools/floorplan_generator.py` |
| `archai.homeai.topology_generator` | Topology candidates | `archai.layout.solver` |
| `archai.layout.validator` | Independent geometry validation | `tools/floorplan_generator.py` |
| `archai.layout.dxf_export` | DXF file generation | `tools/floorplan_generator.py` |
| `tools.registry` | Tool registration for agent | `agent.py` |

**Critical distinction:** These are **application runtime** functions. The ICM workspace does NOT wrap them in workflows. They are documented in `SYSTEM_KNOWLEDGE.md` with code references.

### 6.4 Local Scripts/Tools
| Tool | Purpose | When to Use |
|------|---------|-------------|
| `pytest` | Run tests | "Run tests" route |
| `python -m tools.floorplan_generator` | Direct tool testing | Debugging floorplan generation |
| `python agent.py` | Run conversational agent | Manual testing |

---

## 7. System Knowledge - Single Source of Truth

`.icm/SYSTEM_KNOWLEDGE.md` contains (append-only, timestamped):

### 7.1 Approved Decisions
```
## Decision Log
- 2026-12-17: ICM workspace uses .icm/ only; no existing files moved
- 2026-12-17: Floorplan pipeline stays as application code (not ICM workflow)
- 2026-12-17: Room minimums defined in archai/homeai/room_minimums.py (authoritative)
```

### 7.2 Active Constraints (referenced from code, not duplicated)
```
## Constraints (source: archai/homeai/room_minimums.py)
- Minimum bedroom: 70 sq ft, min dimension 7 ft
- Minimum bathroom: 35 sq ft, min dimension 5 ft
- Solver timeout: 30 seconds (tools/floorplan_generator.py:32)
- Max rooms per floorplan: 20 (tools/floorplan_generator.py:31)
- Max plot dimension: 5000 ft (tools/floorplan_generator.py:32)
```

### 7.3 Unresolved Questions
```
## Open Questions
- [2026-12-17] Parking allocation module - not in any candidate (per FLOORPLAN_RESEARCH_REPORT.md)
- [2026-12-17] Multi-story support - deferred per research report
```

### 7.4 Code References
```
## Authoritative Locations
- Room minimums: archai/homeai/room_minimums.py:ROOM_MINIMUMS
- Solver config: tools/floorplan_generator.py:LayoutSolver.__init__
- Validation rules: tools/validation.py:validate_dimension
- Tool specs: tools/floorplan_generator.py:TOOL_SPEC
```

---

## 8. Continuous Improvement Process

When user corrects the AI:

1. **Identify cause** — Which instruction, workflow, or context file led to the error?
2. **Locate source** — Find the authoritative file (in `.icm/` or code)
3. **Propose correction** — Draft the exact change to the source file
4. **Apply after approval** — Edit the authoritative source
5. **Verify no contradiction** — Check against `SYSTEM_KNOWLEDGE.md` and existing instructions

**Example:** If AI invents a room standard not in code → Locate `room_minimums.py` as source → Update `SYSTEM_KNOWLEDGE.md` to reference it explicitly → Verify no other docs duplicate the values.

---

## 9. Validation Plan (Tests for Architecture)

| Test | Description | Success Criteria |
|------|-------------|------------------|
| **Fresh-session understanding** | New session reads `ROOT_MAP.md` + `SYSTEM_KNOWLEDGE.md` | Can explain project, current state, and next steps without conversation history |
| **New feature routing** | "I have a new feature idea" | Creates `requirements.md` in `draft` state in correct location |
| **Approval enforcement** | Attempt architecture without approved requirements | Blocked with clear message referencing contract |
| **Selective context loading** | "Debug this problem" loads only relevant code + `SYSTEM_KNOWLEDGE.md` | No workflow docs loaded; token count minimal |
| **Skill selection** | "Review the code" invokes `ecc:python-review` | Correct skill used; no inappropriate skills |
| **Knowledge retrieval** | "What are the room minimums?" | Answers from `SYSTEM_KNOWLEDGE.md` referencing `room_minimums.py` |
| **Valid file references** | All paths in `.icm/` docs resolve to existing files | No broken links |
| **App behavior preserved** | Run existing tests after ICM setup | All `test_*.py` pass; agent.py works unchanged |

---

## 10. What Is NOT in This Architecture

- ❌ No conversion of floorplan pipeline stages into ICM workflows
- ❌ No additional mandatory human checkpoints beyond Requirements/Architecture approval
- ❌ No new agents, skills, plugins, or MCP servers
- ❌ No duplication of domain rules (room minimums, solver params) in markdown
- ❌ No folders created for "completeness" (only `.icm/` and its subdirectories)
- ❌ No claiming markdown enforces runtime behavior (code is authoritative)

---

## 11. Approval Request

**Please review and approve this revised architecture.** 

Upon approval, I will:
1. Create the `.icm/` directory structure
2. Write `ROOT_MAP.md`, `CAPABILITY_REGISTRY.md`, `SYSTEM_KNOWLEDGE.md` (initial)
3. Write the Requirements→Architecture workflow `CONTRACT.md`
4. Verify all file references resolve
5. Run existing tests to confirm no regression

**No implementation begins until you approve.**