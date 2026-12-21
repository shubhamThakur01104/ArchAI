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
- LLM-driven interview and knowledge proposals exist; no general deterministic natural-language constraint parser.
- No Vastu/directional constraint implementation (per project restrictions)
## Conversational interview
- `tools/requirements_interview.py` — session-local request, context, unresolved requirements and explicit approval gate.
- `agent.py` — update_requirements tool and generation authorization. Context is not a solver constraint; unsupported requirements require explicit resolution. Direct generator API unchanged.

## Persistent projects
- tools/project_memory.py stores local requirement snapshots and generation events in output/.projects (gitignored). Agent commands /project new NAME, list, open ID, history, close. Reopening restores requirements but not approval or chat history.

## Conversational revisions
- tools/design_revision.py: scoped edits on copied requirements, existing feasibility checks and fresh approval. Agent requires active project and saves changed snapshots. Natural language interpretation remains LLM-driven. No direct DXF edits or automatic rollback.

## Architectural knowledge
- `tools/design_knowledge.py:DesignKnowledge.read/propose/confirm/check` reads domain Markdown, validates proposals, persists confirmed rules and gates agent generation. `rules/history/revision` expose active rules and version history; retirement is append-only. See `design_knowledge/README.md`.
- Required unconditional layout minima and adjacency supported; conditions and preferences not executable. Direct Python calls bypass agent gate.

## Feasibility, alternatives and correction
- `tools/layout_alternatives.py:assess_feasibility(request)` checks necessary constraints; `generate_layout_alternatives(request,count=3)` calls generator and ranks bounded room-order variants.
- `tools/design_correction.py:correct_design(request)` uses feasibility, generator and saved reports; bounded regeneration, not direct DXF repair.
- `tools/design_revision.py:propose_revision(interview,edits)` copies requirements and requires fresh approval. `tools/project_memory.py:ProjectMemory.resume/save_requirements/record_generation` persists local events.
- Verification: source entry points inspected on master; agent runtime and persistence tests pending.

## Client programme foundation
`archai/homeai/client_planning.py:assess_client_program` checks optional structured family, room priorities and INR gross-area budget context. Interview status includes questions, conflicts and alternatives; conflicts block approval. No automatic room changes, market rates or solver enforcement of preferences.

`archai/homeai/site_program.py:assess_site_program` checks additional nonoverlapping parking/garden/courtyard/utility/future-stair reservations against caller-supplied plot, buildable and gross areas; optional interview context `site_program`. No geometric placement or structural certification.
`archai/homeai/vastu.py:assess_vastu` evaluates traditional room-center sectors relative to bounding-box center; off/preferred/strict. Generator strict mode rejects selected layout before export, not a directional solve. `archai/homeai/layout_scoring.py:score_layout` supplies advisory weighted metrics to `tools/layout_alternatives.py:generate_layout_alternatives`. Existing ranking criteria take precedence.

## Configurable rule evaluator
`archai/homeai/rule_engine.py:validate_rule/evaluate_rules` accepts versioned active snapshots with source, category, priority, room type and explicit thresholds or target type. No arbitrary executable expressions. Required unknown evidence blocks. Safety/regulatory entries must be required, enabled and scoped. Existing `tools/design_knowledge.py` remains persistence owner; schema adapter and protected retirement policy pending. No legal thresholds bundled.

## Accessibility and disaster resilience
`archai/homeai/accessibility.py:assess_accessibility(elements, requirements)` checks explicit approved min/max/true requirements against measured elements; no default legal thresholds. `archai/homeai/hazard_resilience.py:assess_hazards(site_assessments, review_evidence, additional_hazards)` tracks site-specific hazard levels, source and review evidence; unknown hazards require review. Additional hazards/reviews may be added without removing baseline checks. Evidence recording is not professional verification. Safety must take precedence during later integration; no construction approval.

## Construction feasibility
`archai/homeai/construction_feasibility.py:assess_construction(project, evidence, additional_reviews, budget)` tracks project-specific reviews for soil, structure, foundation, materials, utilities, access, hazards, local regulations, future floors, basement and adjacent buildings. Optional cost estimate uses supplied gross area/rates. Baseline safety reviews cannot be removed by advisory overrides. Independent module; no automatic foundation selection or engineering approval.

## Structural planning
`archai/homeai/structural_planning.py:assess_structure(columns, beams, alignment_tolerance_ft, max_review_span_ft, future_floors, openings)` accepts caller-proposed floor-indexed column points, beam endpoint IDs and rectangular opening reservations. Reports centerline spans, alignment and coordination flags. Threshold is caller supplied and advisory. Always requires professional review; no actual structural load analysis or approval. Integration deferred.

## Central planning review
`archai/homeai/planning_coordinator.py:PlanningCoordinator.evaluate(project)` evaluates registered PlanningModule callbacks with explicit dependencies and common result status. `archai/homeai/planning_adapters.py:build_coordinator` registers nine domain adapters; project keys contain keyword arguments for the respective independent functions. Mandatory missing/failed/unknown results block screening. Structural review always remains outstanding in this phase. This is not the solver or a construction approval gate yet. No agent schema changes.

## Shared project snapshot
`archai/homeai/project_model.py:prepare_project` normalizes room_schedule, client_context, placed_rooms, connections, entry_room_id, bathroom_owners, openings, blocked_sides, plot north and location latitude/jurisdiction into domain keyword arguments. Conflicting explicit overrides rejected. `planning_adapters.evaluate_project` normalizes then evaluates all 15 registered domains. Domain-specific inputs still needed; no inferred hazard data or automatic solver control. Runtime unverified.

## Location intelligence
`assess_location(location, evidence, providers, as_of)` requires site_reference and coordinates; records carry domain, site_reference, source, observed_on, valid_until, scope and value. Conflicts, stale records and missing site-level hazard evidence require review. `evaluate_project` consumes location_evidence and derives hazard inputs. Provider callbacks are injectable; no live API connectors or authentication implemented. Climate/regulatory records are retained, not translated into solver constraints.

## Independent conflict and feasibility review
`resolve_conflicts(requirements, conflicts, priority_order=...)` ranks explicit incompatible sets; protected safety/regulatory/physical priorities fixed, no applied changes. `assess_feasibility(rooms, buildable_area_sqft=..., wall_allowance_sqft=..., circulation_allowance_sqft=..., budget=...)` checks necessary area/budget bounds only. `review_alternatives(rooms, alternatives, feasibility_inputs=..., protected_room_ids=...)` evaluates explicit candidate schedules, rejects protected room changes, never selects a candidate. No automatic conflict discovery, geometry proof, rule persistence or solver integration yet.

`detect_conflicts(requirements)` identifies pairwise min/max/exact contradictions per subject/metric and opposing undirected access constraints. Output feeds `resolve_conflicts`; units must already be normalized. `generate_alternatives(rooms, flexible_dimensions=..., feasibility_inputs=..., protected_room_ids=..., max_candidates=8)` proposes bounded dimension reductions only with explicit minima, no room deletion or automatic selection. No exhaustive search, rule compliance or geometry proof.

`compile_constraints(requirements, units_per_ft=8)` splits required/preferred normalized bounds and access constraints; conservative grid rounding, exact off-grid and unsupported required metrics block readiness; detects grid conflicts. `rank_candidates(candidates, required_checks, weights)` rejects missing/failed hard checks, ranks complete normalized metrics; `select_candidate` requires explicit approval. Checks are caller supplied, not authenticated; no production solver integration or approval certification.

`validate_candidate` reuses layout validator, wall generation, partition opening bounds, access graph and configurable rule checks. Approved exact room schedule, explicit rectangular permitted bounds, optional surveyed PlotGeometry, internal door proposals (id/partition_id/offset_ft/width_ft), entry room and ownership. Derives access from valid partition openings rather than supplied graph. Entrance/window realization remain unknown; no actual CAD opening audit, statutory or structural approval. Adapter to canonical LayoutCandidate pending.
