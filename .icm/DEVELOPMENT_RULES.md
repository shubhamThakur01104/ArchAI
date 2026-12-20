# Development Rules

Session-level rules for every ArchAI development task. Global security and workflow rules in `CLAUDE.md` remain in force; this file adds operational discipline. Where they conflict, the stricter rule applies.

## Operating rules

1. **Strict task scope** — Do only what the request asks. Do not refactor, rename, or "clean up" unrelated code. If something looks wrong outside scope, report it and wait.
2. **Two corrections, then blocker** — If the same error appears twice after fixes, stop. Report it as a blocker with evidence (command, input, observed vs. expected). Do not keep retrying.
3. **Respect time budgets** — Honor existing execution time budgets. Use bounded command execution (timeouts, no unbounded loops, background jobs you can stop). A request does not override a budget.
4. **Read only what's relevant** — Read only the ICM/context docs and exact source files the routing map names for the request. No broad `archai/**` sweeps and no whole-repo reads for ordinary questions.
5. **Reuse before new** — Reuse existing modules, helpers, and patterns before creating new implementations. New code only when the existing code cannot do the job.
6. **Complete functional groups** — Implement a whole functional group rather than a partial stub. Do not prematurely optimize or add infrastructure "just in case".
7. **No unrequested tests or samples** — Do not create test files or sample outputs unless explicitly requested. Existing tests in `tests/` are extended when relevant.
8. **No temp clutter** — Avoid temporary scripts, docs, and reports. Do not delete anything you created without approval. Keep the root free of diagnostics and duplicate files.
9. **Validation honesty** — Distinguish DXF structural validation (entity/geometry checks on the file) from actual LibreCAD visual verification (opening/viewing the drawing). Never claim visual verification you did not perform; state which one you ran.
10. **Stop when done** — Stop immediately once the requested task is complete: report what changed, files touched, verification, and gaps, then wait. Do not start follow-on work.

## Inherited rules (still in force)

**Security / Git / destructive operations**
- No secrets (API keys, passwords, tokens) in code or commits; use `.env` (gitignored) and keep `.env.example` with placeholders.
- No commit or push without explicit approval.
- No file deletion, dropped database collections, or destructive commands without approval — describe what would be removed and the impact first.
- No "works" claims without evidence: report exactly what ran and what happened, including failures. Say what could not be verified and why.

**Workflow approval gates**
- Requirements → Architecture: two mandatory human approval checkpoints; docs move `draft` → `awaiting_approval` → `approved` → `superseded`.
- All other requests: interactive chat with selective context loading — no workflow overhead.
- Ask first for new dependencies, schema/API changes, architectural changes, multi-file tasks, and ambiguous requirements.

## Permanent engineering rules

| ID | Requirement | Verification |
|---|---|---|
| ENG-001 | Never weaken validation to make a benchmark pass. | Review validator diff and negative cases. |
| ENG-002 | Reject architecturally invalid candidates; try valid alternatives. | Check actual layout against ARC rules. |
| ENG-003 | Revalidate all constraints after coordinate changes. | Bounds, overlaps, dimensions, adjacency, openings and circulation pass. |
| ENG-004 | Shared-wall adjacency is not permitted door connectivity. | Compare allowed edges with actual door graph. |
| ENG-005 | Maintain consistent geometric units and tolerances. | Check solver/export conversions and boundary cases. |
| ENG-006 | Never hardcode benchmark coordinates or room IDs. | Verify generic behavior with existing relevant cases. |
| ENG-007 | Successful DXF generation does not prove architectural correctness. | Separate execution, structural and visual results. |
| ENG-008 | Visual defects require actual editable DXF inspection in LibreCAD. | Record manual inspection evidence; HTML is not a substitute. |
| ENG-009 | Fix root causes rather than superficial workarounds. | Document cause, change and remaining limitations. |
| ENG-010 | Preserve existing functionality. | Run relevant existing regression checks when authorized; follow rule 7 for new tests/samples. |

## Mandatory knowledge maintenance

Before implementation/debugging, read ARCHITECTURAL_RULES.md and relevant LESSONS_LEARNED.md entries via ROOT_MAP.md. Check changes against applicable rule IDs. After each completed task, record newly discovered durable rules (unique ID, scope, acceptance criteria), confirmed or suspected causes, rejected approaches, solutions and verification evidence in the appropriate canonical file. Update PROGRESS.md with current status only. Do not silently remove or weaken rules; request approval for exceptions. Do not mark a reported or implemented fix as verified without evidence. Keep CLAUDE.md thin and cross-reference rather than duplicate knowledge. This workflow does not authorize unrelated runtime edits, new test files or sample DXFs.
