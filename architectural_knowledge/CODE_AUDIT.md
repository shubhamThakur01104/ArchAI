# Phase 3 targeted static audit
Scope: master source inspection, not execution. Existing solver, topology generator/optimizer, validator, floorplan tool, intelligent pipeline/generator, room minimums, design knowledge, planning rules, Vastu, ventilation and drawing pipeline inspected (some by relevant excerpts).

## Findings
1. `archai/homeai/intelligent_candidate_generation.py:generate_candidates` explores room permutations, deduplicates geometry; does not explicitly choose distinct architectural zoning concepts. Existing `topology_generator.py` already has hub, split and linear families; reuse them, expose distinct family selection and geometry diversity rather than a second solver.
2. `intelligent_planning_pipeline.py:plan_candidates` permits only compactness and ventilation weights; ventilation metric is requested-window coverage, not openable area or airflow. Furniture fit, privacy quality, useful circulation and dining/kitchen functional quality are not explicit ranking metrics there. Reuse drawing pipeline diagnostics before final ranking; unknowns remain unknown.
3. `room_minimums.py` hardcoded architectural defaults include bedroom 140 sqft, master 160, living 150, kitchen 60, bathroom 40. These are not universal statutory minima; reconcile approved dimensions, source guidance and applicable law. Do not automatically reduce or enlarge rooms.
4. `tools/design_knowledge.py` already supports proposed/confirmed compiled rules and retirement. New catalog schema differs; no loader connection found in inspected entry points. Audit adapter contract and use existing approval flow, not parallel rule engine.
5. `planning_rules.py` has zone classification and access restrictions; solver has required/forbidden adjacency and ownership. Preserve user separation rules; distinguish adjacency, access and distance. Exact separation threshold requires approval.
6. `ventilation_analysis.py` computes known openable area and facade potential, explicitly marks compliance unverified. Reuse, add conditional NBC checks only with applicable climate and opening details.
7. `drawing_pipeline.py` already jointly optimizes doors/furniture and reports circulation, ventilation and geometry audits. `floorplan_generator.py` calls solver and drawing pipeline; conceptual pipeline is separate/opt-in. Need end-to-end integration trace before implementation.
8. `vastu.py` supports off mode and assessment; keep optional, source verification pending.

## Rule coverage mapping (partial implementation evidence, not acceptance)
PLN-001: compile_constraints/feasibility; PLN-002/CHI-001–006: topology generator/optimizer, explicit diversity gap; PLN-003/CHI-009: zone/topology and facade screening, quality gap; CIR-001/CHI-007–008: access graph and drawing circulation, ranking gap; DIM-001/NEU-001–002: furniture/door pipeline, source-specific clearance unverified; QA-001–002: candidate optimization and joint drawing refinement, integrated ranking gap; NEU-003–008: kitchen/dining source-specific checks not verified; NEU-009/NBC-005–006: ventilation screening partial; NBC-001–003: room defaults exist, legal applicability unresolved; NBC-004: access/forbidden adjacency partial, all opening types unverified; NBC-007–008: height/courtyard compliance not verified.

## Next acceptance
Trace actual production and opt-in entry points, review full relevant functions and existing tests, then approve bounded adapter/ranking changes. Benchmark fixed 30x40 2BHK brief with orientation/setbacks and explicit dimensions, compare baseline and revised DXF in LibreCAD; no full regression run unless requested. No runtime changes, no tests executed, no DXF produced. Full audit and root-cause confirmation remain pending.

