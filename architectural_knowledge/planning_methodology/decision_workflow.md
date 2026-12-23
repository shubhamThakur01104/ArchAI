# Architectural decision workflow — proposed, inactive

Source: Mark Karlen, Space Planning Basics, third edition (2009), printed pp. 6–8, 19, 26–27, 36–37, 81–82, 99–100. Selected passages reviewed; not a full chapter audit.

## Source-derived guidance
- Criteria matrix (pp. 6–8, 19): organize requirements, spatial relationships, environmental needs and privacy; reuse the brief during evaluation.
- Relationship diagram (p. 19): represent relative proximity separately from travel connections. This abstract diagram is not a scaled floor plan.
- Concept exploration (pp. 36–37): explore alternatives and refine promising arrangements. Rectangular block planning is useful for CAD but may exclude other shapes.
- Rough plan (pp. 81–82): introduce realistic construction thickness, circulation and dimensionally demanding spaces; refer back to the criteria matrix. Existing service locations constrain the example in the book; do not import its example dimensions or circulation percentage as universal rules.
- Refinement (pp. 99–100): development of the preliminary drawing is also a planning activity, not just presentation.

## Proposed ArchAI adaptation (not claims from the book)
| Stage | Input | Output | Gate |
|---|---|---|---|
| Brief | Plot, road, setbacks, room needs | Criteria matrix | Unknown mandatory inputs identified |
| Relationships | Matrix | Typed graph | Proximity and access represented separately |
| Concepts | Graph and envelope | Distinct block candidates | No unsupported changes to fixed room requirements |
| Rough plan | Candidate and dimensions | Geometry including walls and openings | Feasibility, access and clearance checks |
| Review | Geometry and matrix | Per-criterion findings | Reject hard violations; unknowns remain visible |
| Refine | Findings | Revised candidate | Revalidate; bounded search |
| Export | Accepted geometry | Editable DXF | Manual LibreCAD review |

Use existing solver and validator after auditing their contracts. No runtime changes yet. For residential use, local regulations and client constraints take precedence. Service routing remains frozen. The user's kitchen/pooja versus toilet separation preference requires explicit distance semantics before numerical enforcement; no direct access is required by the project brief.

## Evaluation
Compare candidate adjacency, usable circulation, privacy, daylight opportunity and furniture fit. Do not claim ventilation compliance merely from exterior exposure. No invented scoring weights or universal dimensions. Return infeasibility or unresolved status rather than silently relaxing fixed requirements. Candidate count and search budget are proposed configuration, not book mandates.
