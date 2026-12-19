# ArchAI ICM Root Map

**Purpose:** Single routing entry point for all natural-language requests in this workspace.

**Canonical Location:** `G:\Architect\ArchAI\.icm\ROOT_MAP.md`

---

## Routing Table

| User Request | Required Context | Optional Context | Skip Context | Capabilities | Output Destination |
|--------------|------------------|------------------|--------------|--------------|---------------------|
| "Explain the project" | `SYSTEM_KNOWLEDGE.md`, `PROGRESS.md`, `archai/**/*.py` (read-only) | `.icm/research/FLOORPLAN_RESEARCH_REPORT.md` | Workflow docs | `ecc:code-explorer` | Terminal response |
| "What should I work on next?" | `SYSTEM_KNOWLEDGE.md` (unresolved questions), `PROGRESS.md` (immediate next task), `requirements.md` (if approved) | `architecture.md` (if approved) | Workflow contracts | — | Terminal response |
| "I have a new feature idea" | `ROOT_MAP.md`, `SYSTEM_KNOWLEDGE.md` | — | — | — | `.icm/workflows/requirements_to_architecture/requirements.md` (state: `draft`) |
| "Research a solution" | `SYSTEM_KNOWLEDGE.md`, relevant code files | `.icm/research/FLOORPLAN_RESEARCH_REPORT.md` | Workflow docs | `ecc:deep-research`, `ecc:search-first` | Research notes in chat; may create `.icm/research/<topic>.md` |
| "Prepare requirements" | `ROOT_MAP.md`, `CONTRACT.md` (Input), `SYSTEM_KNOWLEDGE.md` | Existing requirements | — | `ecc:plan-prd` | `.icm/workflows/requirements_to_architecture/requirements.md` (state: `draft` → `awaiting_approval`) |
| "Design the architecture" | `requirements.md` (state: `approved`), `CONTRACT.md` (Input), `SYSTEM_KNOWLEDGE.md`, relevant code | — | — | `ecc:code-architect`, `ecc:planner` | `.icm/workflows/requirements_to_architecture/architecture.md` (state: `draft` → `awaiting_approval`) |
| "Implement an approved feature" | `architecture.md` (state: `approved`), relevant code | `requirements.md` | Workflow contracts | `ecc:feature-dev`, `ecc:python-patterns` | Code changes in `archai/`, `tools/`, `agent.py` |
| "Debug this problem" | Relevant code files, error logs | `SYSTEM_KNOWLEDGE.md` (known issues), `PROGRESS.md` (current blockers) | Workflow docs | `ecc:systematic-debugging`, `ecc:python-review` | Fix in place; update `SYSTEM_KNOWLEDGE.md` if new constraint discovered |
| "Review the code" | Changed files (git diff) | `SYSTEM_KNOWLEDGE.md` | Workflow docs | `ecc:python-review`, `ecc:code-review` | Terminal findings; may update `SYSTEM_KNOWLEDGE.md` |
| "Run tests" | `tests/`, `requirements.txt` | — | Workflow docs | `python -m pytest tests/ -v` | Terminal output |
| "Continue previous work" | `SYSTEM_KNOWLEDGE.md` (last state), `PROGRESS.md` (roadmap status), relevant workflow doc state | — | — | — | Resume from documented state |

---

## Context Loading Rules

1. **Always load first:** `ROOT_MAP.md` (this file) + `SYSTEM_KNOWLEDGE.md` + `PROGRESS.md`
2. **Load per route:** Required context from table above
3. **Never load unless needed:** Workflow contracts, research notes, unapproved drafts
4. **Code is authoritative:** For any domain rule (room minimums, solver params, validation), read the source file, not a markdown copy

---

## Workflow Entry Points

| Workflow | Trigger | Entry File | Approval Required |
|----------|---------|------------|-------------------|
| Requirements → Architecture | "Prepare requirements" or "I have a new feature idea" | `.icm/workflows/requirements_to_architecture/CONTRACT.md` | Yes (2 checkpoints) |

**All other requests** route to interactive chat with selective context loading — no workflow overhead.