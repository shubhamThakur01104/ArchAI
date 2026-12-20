# ArchAI Project Instructions

## ICM Startup (mandatory)

Read `.icm/ROOT_MAP.md` only at session start — the sole mandatory ICM document. It routes the request to the relevant `.icm/context/<feature>.md` and exact source files. Load other ICM docs only when relevant: `PROGRESS.md` (roadmap/status/blockers/next task), `SYSTEM_KNOWLEDGE.md` (shared architecture/cross-feature contracts), `workflows/.../CONTRACT.md` (requirements→architecture workflow), `research/...` (research notes). Update `PROGRESS.md` after every completed task.

---

## Development Rules (mandatory)

Read `DEVELOPMENT_RULES.md` at the start of every ArchAI development session, before making changes. It defines session discipline: strict task scope, two corrections then blocker, time budgets and bounded command execution, context loading, reuse-before-build, complete functional groups without premature optimization, no unrequested test/sample files or temp clutter, DXF structural vs. LibreCAD visual validation, and stopping when the task is complete. It complements — and does not replace — the Global Rules, Key Principles, and workflow approval gates below.

---

## Global Rules

🚫 No secrets in code/commits — use `.env` (gitignored)
🚫 No commit/push without explicit approval
🚫 No file deletion or destructive commands without approval
🚫 No "works" claims without evidence — report exactly what ran

⚠️ Ask first: new dependencies, schema/API changes, architectural changes, multi-file tasks, ambiguous requirements

✅ Read relevant code first and reuse it
✅ Simplest solution meeting the requirement
✅ Report problems noticed outside the current task
✅ Lay out tradeoffs and let the user decide
✅ Challenge assumptions; distinguish verified vs. unverified

---

## Key Principles

1. **Code is authoritative** — for domain rules, read the source, not a markdown copy
2. **Single formal workflow** — Requirements → Architecture with two mandatory human approval checkpoints
3. **Routine work bypasses workflow** — debugging/research/testing/minor fixes use selective context loading
4. **No invented capabilities** — only those in `.icm/CAPABILITY_REGISTRY.md`
5. **State-tracked docs** — `draft` → `awaiting_approval` → `approved` → `superseded`
6. **`PROGRESS.md` authoritative** for current status/next task

---

## Discipline & Placement

- **Files:** inspect before creating; prefer updating; no versioned copies; remove obsolete code only after verifying references and approval.
- **Tests:** in `tests/`; extend existing files; experiments in `experiments/`.
- **Docs:** `README.md` overview/usage; `PROGRESS.md` current status; `SYSTEM_KNOWLEDGE.md` shared architecture; source = behavior. No separate completion reports.
- **Flow:** read routing map → understand implementation → reuse files → implement approved functionality → verify → clean up → update `PROGRESS.md` → report and stop.
- **Placement:** generated DXF/SVG/JSON → `output/floorplans/`; previews → `output/previews/`; results → `output/results/`; logs → `output/logs/`. Keep the root free of temporary/diagnostic/duplicate files. Do not modify solver logic, architectural behavior, or unrelated functionality.