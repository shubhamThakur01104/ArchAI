# ArchAI Project Instructions

## ICM Workspace Integration

**At session start for any development work on ArchAI, read `.icm/ROOT_MAP.md` first.** This is the canonical routing map for all natural-language requests in this workspace.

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
├── agent.py                       # Conversational agent (UNCHANGED)
├── main.py                        # Single-room DXF generator (UNCHANGED)
├── test_*.py                      # Tests (UNCHANGED)
├── requirements.txt               # Dependencies (UNCHANGED)
├── .env / .env.example            # Config (UNCHANGED)
├── output/                        # Generated DXF/JSON (UNCHANGED)
├── experiments/                   # Research notebooks (UNCHANGED)
└── FLOORPLAN_RESEARCH_REPORT.md   # Research (UNCHANGED)
```

---

## Key Principles

1. **Code is authoritative** — For domain rules (room minimums, solver params, validation), read the source file, not a markdown copy
2. **Single formal workflow** — Requirements → Architecture with two mandatory human approval checkpoints
3. **Routine work bypasses workflow** — Debugging, research, testing, minor fixes use interactive chat with selective context loading
4. **No invented capabilities** — Use only what's documented in `.icm/CAPABILITY_REGISTRY.md`
5. **State-tracked documents** — Requirements and architecture docs have explicit states: `draft` → `awaiting_approval` → `approved` → `superseded`

---

## Common Requests & Routing

| Request | Action |
|---------|--------|
| "Explain the project" | Read `SYSTEM_KNOWLEDGE.md` + relevant code |
| "I have a new feature idea" | Creates `.icm/workflows/requirements_to_architecture/requirements.md` (draft) |
| "Prepare requirements" | Follows `CONTRACT.md` Stage 1 |
| "Design the architecture" | Requires approved requirements; follows `CONTRACT.md` Stage 2 |
| "Implement an approved feature" | Normal chat with `architecture.md` (approved) context |
| "Debug this problem" | `ecc:systematic-debugging` skill + relevant code |
| "Review the code" | `ecc:python-review` skill (mandatory after changes) |
| "Run tests" | `pytest test_*.py -v` |
| "Continue previous work" | Read `SYSTEM_KNOWLEDGE.md` for last state |

---

## Validation Requirements

After any ICM changes, all existing tests must pass:
- `pytest test_floorplan_tool.py -v` (24 tests)
- `pytest test_layout.py -v` (9 tests)  
- `pytest test_agent.py -v` (5 tests)
- `python main.py` (single-room DXF generation)

Application runtime behavior must remain unchanged.