# Permanent Architectural Rules

Residential design defaults for ArchAI, approved as development requirements on 2026-12-20. These are not a certification of local building-code compliance. Exceptions require explicit user approval and must not override applicable safety or legal constraints. Runtime enforcement and visual verification are separate from documentation.

| ID | Rule and scope | Acceptance criterion |
|---|---|---|
| ARC-001 | No kitchen-to-bedroom or kitchen-to-bathroom door by default; kitchen is not a transit room. | Actual door graph contains no such edges or transit paths. |
| ARC-002 | Shared bathrooms must be independently accessible without passing through bedrooms. | Entrance-to-shared-bath path uses public circulation only. |
| ARC-003 | Attached bathroom belongs to its explicitly assigned bedroom. | Actual door connects to owner; no unrelated private transit. |
| ARC-004 | Bedrooms must have independent access from living, lobby or corridor. | Each bedroom has a permitted physical door and reachable public path. |
| ARC-005 | Private rooms must not be transit routes to unrelated rooms. | Reject invalid paths even when every room is reachable. |
| ARC-006 | Doors must cut actual openings in their host walls. | Both wall faces interrupted across opening; valid width, jamb clearance and swing. |
| ARC-007 | Windows must cut host-wall openings and be appropriately positioned on exterior walls by default. | Valid host, clearance, no overlapping openings; inspect DXF. |
| ARC-008 | Wall junctions must be clean and thickness consistent. | No duplicate, overlapping or dangling wall segments at L/T junctions. |
| ARC-009 | Minimize unintended unused space without sacrificing setbacks, ventilation or intentional open space. | Account for footprint, rooms, partitions, circulation and intentional voids. |
| ARC-010 | Furniture must not obstruct circulation or door swings. | Clearance and collision checks pass; inspect DXF. |
| ARC-011 | Room dimensions represent clear internal measurements. | Labels and dimensions agree with clear geometry and are readable in LibreCAD. |
| ARC-012 | Habitable rooms require appropriate ventilation. | Verify openings and applicable project/local requirements; flag unknown compliance. |

| ARC-013 | Mandatory kitchen and temple/pooja/puja separation from all toilets, bathrooms and washrooms, including attached facilities; independent of Vastu or conceptual mode. No shared wall or direct doorway. Avoid nearby placement, corner contact and vertical stacking; numeric minimum clearance awaits user approval. | Solver rejects forbidden adjacency; access graph rejects direct connections. Verify realized geometry and proximity separately; never silently relax. Runtime regression and visual verification pending. |

For circulation, distinguish geometric adjacency, permitted connections and actual generated openings. If no valid network exists, try another topology or a suitable corridor; otherwise report infeasibility. Never silently relax a rule.

See LESSONS_LEARNED.md for evidence and unresolved defects.
