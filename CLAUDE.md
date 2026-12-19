# ArchAI Project Instructions

## ICM Workspace Integration

**At session start for any development work on ArchAI, read `.icm/ROOT_MAP.md` first.** This is the canonical routing map for all natural-language requests in this workspace.

**Also read `.icm/PROGRESS.md` at session start** for the current roadmap and immediate next task. Update `.icm/PROGRESS.md` after every completed task.

The ICM (Interactive Claude Memory) workspace manages the **development of ArchAI** — it is separate from ArchAI's application runtime (floorplan generation pipeline in `archai/` and `tools/`).

---

## Global Rules (from `~/.claude/CLAUDE.md`)

All global rules apply. Critical rules:

🚫 Never put secrets in code or commits — use `.env` (gitignored)
🚫 Never commit or push without explicit approval
🚫 Never delete files or run destructive commands without approval
🚫 Never claim something works without evidence — run checks and report exactly what happened

⚠️ Ask first before: new dependencies, schema/API changes, architectural changes, multi-file tasks, ambiguous requirements

✅ Read relevant existing code first and reuse what's there
✅ Prefer simplest solution meeting requirements
✅ Report problems noticed outside current task
✅ Lay out tradeoffs for design choices and let user decide
✅ Challenge assumptions; distinguish verified vs. unverified

---

## Project Structure

```
G:\Architect\ArchAI\
├── .icm/                          # ICM workspace (development workflow only)
│   ├── ROOT_MAP.md                # Canonical routing — READ FIRST
│   ├── CAPABILITY_REGISTRY.md     # When to use each capability
│   ├── SYSTEM_KNOWLEDGE.md        # Decisions, constraints, code references
│   ├── PROGRESS.md                # Single roadmap and progress tracker
│   ├── workflows/
│   │   └── requirements_to_architecture/
│   │       ├── CONTRACT.md        # Input/Do/Output/Human Check contracts
│   │       ├── requirements.md    # Created when needed (state-tracked)
│   │       └── architecture.md    # Created when needed (state-tracked)
│   ├── scripts/                   # Only genuinely necessary scripts
│   └── research/                  # Created on demand
├── archai/                        # Application runtime (UNCHANGED)
│   ├── homeai/                    # Geometry engine, topology, validation
│   └── layout/                    # Solver, validator, DXF export
├── tools/                         # Agent tools (UNCHANGED)
├── tests/                         # All automated tests (UNCHANGED)
├── agent.py                       # Conversational agent (UNCHANGED)
├── main.py                        # Single-room DXF generator (UNCHANGED)
├── requirements.txt               # Dependencies (UNCHANGED)
├── .env / .env.example            # Config (UNCHANGED)
├── output/                        # Generated DXF/JSON (UNCHANGED)
├── experiments/                   # Research notebooks & diagnostic scripts (UNCHANGED)
├── references/                    # Reference assets (milestone HTML, etc.)
└── output/                        # Generated DXF/JSON (UNCHANGED)
```

---

## Key Principles

1. **Code is authoritative** — For domain rules (room minimums, solver params, validation), read the source file, not a markdown copy
2. **Single formal workflow** — Requirements → Architecture with two mandatory human approval checkpoints
3. **Routine work bypasses workflow** — Debugging, research, testing, minor fixes use interactive chat with selective context loading
4. **No invented capabilities** — Use only what's documented in `.icm/CAPABILITY_REGISTRY.md`
5. **State-tracked documents** — Requirements and architecture docs have explicit states: `draft` → `awaiting_approval` → `approved` → `superseded`
6. **PROGRESS.md is authoritative** for roadmap and development status; update after every completed task

---

## File Creation Discipline (Permanent)

- Before creating any file, inspect existing files for the same responsibility.
- Prefer updating an existing relevant file instead of creating a new one.
- Create a new file only when no suitable file exists or a genuinely separate responsibility requires it.
- Do not create multiple scripts, reports or test files unnecessarily for a single task.
- Do not create versioned copies such as final, final_v2, updated, new or fixed files.
- Replace outdated implementations rather than maintaining redundant versions.
- Identify dead code, obsolete functions, unused imports and redundant implementations.
- Remove obsolete code only after verifying references, dependencies and receiving approval where required.
- Do not retain unused code merely for historical purposes. Git history serves that purpose for committed files.
- Never remove working functionality while performing cleanup.

---

## Test and Diagnostic Discipline (Permanent)

- All automated tests belong inside `tests/`.
- Extend existing relevant test files instead of creating new files unnecessarily.
- Keep reusable experiments inside `experiments/`.
- Keep temporary diagnostic artifacts outside the repository root.
- Preserve useful benchmark evidence.
- Clean up temporary files after their purpose is fulfilled and deletion is approved.

---

## Documentation Discipline (Permanent)

- `README.md` is authoritative for project overview and usage.
- `.icm/PROGRESS.md` is authoritative for roadmap, current task and progress.
- `.icm/SYSTEM_KNOWLEDGE.md` is authoritative for architectural decisions and permanent project knowledge.
- Application source code is authoritative for actual behavior and numerical constraints.
- Do not generate separate completion reports, summaries or delivery documents.
- Update existing authoritative documents instead.

---

## Task Execution Discipline (Permanent)

For every development task:

1. Read the ICM routing map and progress tracker.
2. Understand the relevant existing implementation.
3. Identify files that can be reused or updated.
4. Implement only the approved functionality.
5. Verify the actual functional output.
6. Identify unnecessary artifacts created during the task.
7. Update the canonical progress tracker.
8. Stop and report the result.

---

## Common Requests & Routing

| Request | Action |
|---------|--------|
| "Explain the project" | Read `SYSTEM_KNOWLEDGE.md` + `PROGRESS.md` + relevant code |
| "I have a new feature idea" | Creates `.icm/workflows/requirements_to_architecture/requirements.md` (draft) |
| "Prepare requirements" | Follows `CONTRACT.md` Stage 1 |
| "Design the architecture" | Requires approved requirements; follows `CONTRACT.md` Stage 2 |
| "Implement an approved feature" | Normal chat with `architecture.md` (approved) context |
| "Debug this problem" | `ecc:systematic-debugging` skill + relevant code |
| "Review the code" | `ecc:python-review` skill (mandatory after changes) |
| "Run tests" | `python -m pytest tests/ -v` |
| "Continue previous work" | Read `SYSTEM_KNOWLEDGE.md` + `PROGRESS.md` for last state |

---

## Validation Requirements

After any ICM changes, all existing tests must pass:
- `python -m pytest tests/ -v` (85 tests)
- `python main.py` (single-room DXF generation)

Application runtime behavior must remain unchanged.

---

## Clean-Root Policy (Permanent)

**The project root must remain clean, organized and free from generated artifacts, temporary files, diagnostic scripts and unnecessary documentation.**

### Mandatory File Placement Rules

| Category | Destination |
|----------|-------------|
| All unit/integration/regression/benchmark/diagnostic test scripts | `tests/` |
| Exploratory and experimental scripts | `experiments/` |
| Generated DXF, SVG, floor plan JSON files | `output/floorplans/` |
| Generated HTML previews, PNG images, screenshots | `output/previews/` |
| Result files, benchmark results, diagnostic reports, execution summaries | `output/results/` |
| Execution logs, error logs, debugging logs | `output/logs/` |
| Reference designs and supporting materials | `references/` |
| Persistent AI context, project knowledge, workflow contracts, progress records | `.icm/` |

### Root Directory Restrictions

Only essential project entry points, dependency manifests, configuration files, repository metadata, primary documentation and established top-level directories are permitted in the root.

**Never create in the root:**
- Test or diagnostic scripts
- Result files (`result.txt`, etc.)
- Generated floor plans
- Temporary files
- Debugging logs
- Benchmark outputs
- Redundant implementation reports
- Temporary HTML previews
- Duplicate documentation

Before creating any file, determine its correct destination and check whether an equivalent file already exists. If the appropriate destination is unclear, ask for approval rather than creating the file in the root.

### Enforcement

- After any task, verify: test discovery works, all regression tests pass (85 tests), `python main.py` generates valid DXF in `output/floorplans/`
- No misplaced generated artifacts may remain in the root
- Do not modify solver logic, architectural behavior, benchmark requirements or unrelated application functionality