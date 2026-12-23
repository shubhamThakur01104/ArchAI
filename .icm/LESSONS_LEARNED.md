# Lessons Learned

Persistent defect history. Status: observed / suspected / implemented-reported / runtime-verified / visually-verified. Only advance status with evidence. Entries below are based on user-provided screenshots and implementation reports, not a fresh execution.

## LES-001 — Bedroom access (2026-12-20)
- Rules: ARC-001, ARC-004, ARC-005; ENG-001, ENG-004.
- Problem: User observed kitchen-to-bedroom door and missing living-to-bedroom door in CASE A.
- Root cause: suspected door selection or topology policy; exact cause not independently established.
- Rejected approach: treating graph reachability alone as sufficient.
- Required solution: permitted room-type edges, door-ready shared walls, actual door graph validation; regenerate invalid candidates.
- Status: observed; correction and visual acceptance pending.

## LES-002 — Shared bathroom and privacy (2026-12-20)
- Rules: ARC-002, ARC-003, ARC-005; ENG-001, ENG-002.
- Problem: four-room benchmark could require private-bedroom transit to bathroom.
- Reported cause: privacy-safe tree could not construct valid network.
- Rejected approach: allowing private transit whenever all remaining rooms are private.
- Required solution: explicit bathroom ownership, public circulation and alternative topology/corridor.
- Status: reported workaround is not accepted as verified correction.

## LES-003 — Partition threshold (2026-12-20)
- Rules: ARC-008; ENG-003, ENG-005, ENG-009.
- Problem: reported 0.37 ft gap below 0.375 ft partition threshold.
- Reported solution: post-solver coordinate nudge in floorplan_generator.py.
- Risk: changes can invalidate bounds, adjacency, dimensions or other partitions.
- Required solution: consistent solver units and wall separation constraints; full revalidation after any coordinate adjustment.
- Status: implemented-reported; not independently verified.

## LES-004 — Openings and junctions (2026-12-20)
- Rules: ARC-006, ARC-007, ARC-008; ENG-007, ENG-008.
- Problem: suspected uncut wall faces and irregular junctions in DXF; reports describe incomplete integration.
- Required solution: reuse existing placement/cut functions, verify physical geometry and clean junctions.
- Status: pending visual and runtime verification; inspect current integration before changes.

## LES-005 — Annotation readability (2026-12-20)
- Rules: ARC-011; ENG-007, ENG-008.
- Problem: rectangular placeholders instead of readable labels/dimensions in LibreCAD photograph.
- Root cause: unconfirmed; investigate viewer mode, fonts, text/dimension styles and DXF entities.
- Rejected approach: claiming successful export or existing style proves readability.
- Required solution: readable accurate labels and dimensions in actual LibreCAD.
- Status: observed; visual verification pending.

## LES-006 — Passing report is not visual acceptance (2026-12-20)
- Rules: ENG-001, ENG-007, ENG-008, ENG-010.
- Evidence: user reports CASE A solved, physical connectivity valid and DXF generated, but inappropriate bedroom access observed in earlier drawing. Latest reported DXF: output/22_1BHK_30x40_South/22_1BHK_30x40_South.dxf.
- Required solution: report actual door pairs, host walls, widths and permitted paths; independently inspect editable DXF in LibreCAD.
- Status: runtime success reported; visual acceptance not established.

## LES-007 — Mirrored door connections (2026-12-21)
- Evidence: reported integration failures from duplicate undirected room pairs in drawing_intent.py; place_doors correctly rejects duplicates.
- Correction f1f9d81: select unique physical connections, enforce privacy and ownership symmetrically, connect public rooms before private leaves. Do not weaken duplicate rejection.
- Status: implementation confirmed on master; runtime and visual verification pending.

## LES-008 — Corrupted Python source (2026-12-21)
- Evidence: main.py contained prose/error output rather than Python; agent and legacy DXF imports blocked.
- Correction 4ac275c: recover historical public API and vertical dimension angle. Check actual source and imports; never save tool errors as source. Historical annotation settings require verification.
- Status: implementation confirmed; runtime pending.

## LES-009 — Preserve solver geometry (2026-12-21)
- Follow-up to LES-003: a7277db removes post-solver gap nudge. CP-SAT eighth-foot coordinates represent 0.375 ft exactly. Any future coordinate change requires full revalidation.
- Status: implementation confirmed; benchmark pending.

## Entry template
Date / lesson ID / related rule IDs / problem and evidence / confirmed or suspected root cause / rejected approaches / implemented or required solution / verification status and evidence / remaining limitations.

## LES-010 — Tool registration and regression contracts
- Reported agent import failed because floorplan TOOL_SPEC disappeared. Restore schema and registration together (817ed2d); verify direct registry and agent import separately.
- Standalone room entrance is not private-room transit; scope exception to exactly one room. Bounds-only door records require conservative clearance rather than invented swing metadata.
- Shared-wall adjacency is not exclusive door access. Legacy zero-gap fixtures and contradictory exterior wall assertions must not override physical geometry. Preserve structured solver diagnostics pending API contract decision.
- Status: source fixes committed; runtime and visual verification pending.

## LES-011 — Sanitary orientation and door hinges (2026-12-23)
- Evidence: benchmark screenshots show missing toilet and shower; source only considered two fixture orientations and one single-door hinge. Procedural toilet tank at local +z conflicts with previous assumed +z use side.
- Correction: four sanitary rotations, local -z use convention, both single-door hinges with matching collision/rendering, inward bathroom swing search preference. Native asset use-side convention still requires verification.
- Status: source committed; runtime and visual verification pending. Uniform clearance and approach reservations remain conservative; do not remove without validated replacement.
