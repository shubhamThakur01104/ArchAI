# Requirements & Constraints

**Purpose:** Central schema for the constraint types, strengths, and origins a floorplan request may carry; validation of constraint intent before solving.

## Implementation paths
- `archai/homeai/constraint_schema.py` — `ConstraintKind`, `ConstraintStrength`, `ConstraintOrigin`, `ArchitecturalConstraint`
- `tools/floorplan_generator.py` — request fields, validation, `generate_floorplan()`
- `tools/validation.py` — `validate_dimension`, `validate_room_name`, `sanitize_filename`, `validate_output_path`, `MAX_DIMENSION`

## Entry points
- `constraint_schema.py:ConstraintKind` — enum of constraint types (including `ENTRANCE_BOUNDARY`)
- `tools/floorplan_generator.py:generate_floorplan()` — parses and validates constraints, builds the solver request
- `tools/validation.py:validate_dimension` — positive, finite, ≤ `MAX_DIMENSION`

## Dependencies
- `archai/homeai/constraint_schema.py` → `archai/layout/solver.py` (CP-SAT model construction)
- Room minimums from `archai/homeai/room_minimums.py` for feasibility checks

## Shared contracts
- Constraint kinds: adjacency (required/forbidden), entrance boundary, dimension, room minimum/maximum
- Strength: `MUST`/`SHOULD` semantics; unknown or contradictory constraints are rejected before solving
- Values are feet; exact-match tolerance 0.01 ft; adjacency minimum shared wall 1.0 ft (corner contact does not qualify)

## Known limitations
- No natural-language → constraint parser (Architext does text→layout, not text→constraints)
- No Vastu/directional constraint implementation (per project restrictions)
## Conversational interview
- `tools/requirements_interview.py` — session-local request, context, unresolved requirements and explicit approval gate.
- `agent.py` — update_requirements tool and generation authorization. Context is not a solver constraint; unsupported requirements require explicit resolution. Direct generator API unchanged.

## Persistent projects
- tools/project_memory.py stores local requirement snapshots and generation events in output/.projects (gitignored). Agent commands /project new NAME, list, open ID, history, close. Reopening restores requirements but not approval or chat history.

## Conversational revisions
- tools/design_revision.py: scoped edits on copied requirements, existing feasibility checks and fresh approval. Agent requires active project and saves changed snapshots. Natural language interpretation remains LLM-driven. No direct DXF edits or automatic rollback.

## Architectural knowledge
- tools/design_knowledge.py reads domain Markdown, validates LLM proposals, persists explicitly confirmed rules and checks agent generation requests. See design_knowledge/README.md for supported mappings and limitations.
