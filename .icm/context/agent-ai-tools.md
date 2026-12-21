# AI Agent + Tool Integration

**Purpose:** Conversational agent that parses natural language, selects registered tools, executes them, and returns results to the LLM.

## Implementation paths
- `agent.py` — `ArchAIAgent` class, `SYSTEM_PROMPT`, `run_tool_loop`, `main`
- `tools/registry.py` — `ToolRegistry`, `ToolSpec`, `registry` singleton
- `tools/floorplan_generator.py` — `generate_floorplan`, `TOOL_SPEC`
- `tools/dxf_generator.py` — `calculate_area`, `create_room_dxf`, `TOOL_SPECS`
- `tools/cad_tools.py` — `create_drawing`, `add_rectangle`, `modify_rectangle`, `inspect_drawing`, `open_in_librecad`, `verify_drawing`, `TOOL_SPECS`

## Entry points
- `agent.py:ArchAIAgent.run_tool_loop()` — tool-calling loop (max 5 iterations)
- `agent.py:main()` — interactive terminal entry
- `tools/registry.py:ToolRegistry.register/execute` — tool dispatch
- `tools/floorplan_generator.py:generate_floorplan()` — primary generation tool

## Dependencies
- `openai` client (FreeLLMAPI endpoint via `.env`)
- `tools.registry` for execution; `tools.floorplan_generator` for DXF export; `tools/dxf_generator` and `tools/cad_tools` for CAD operations

## Shared contracts
- Every tool exposes a `TOOL_SPEC` / `TOOL_SPECS` list with name, description, parameters, and `execute` callback
- Tool results are JSON dicts; errors return `{"error": ...}` with a message
- `generate_floorplan()` accepts rooms, plot dimensions, optional adjacency and entrance constraints

## Known limitations
- `max_tool_iterations = 5` — stops and returns a message if exceeded
- Agent requires a working FreeLLMAPI endpoint; no offline mode
## Additional dispatch paths
- `agent.py:ArchAIAgent.execute_tool_call/chat/project_command` route tools, approval and project commands. Dependencies: RequirementsInterview, DesignKnowledge, ProjectMemory, alternatives, correction, revision and unified package tools; see requirements-constraints.md.
- Verification: main.py restored in 4ac275c; runtime import and dispatch retest pending.

## Primary interface: Claude Code MCP
- Entry: `python -m tools.mcp_server serve` (stdio, optional official Python MCP SDK; no FreeLLMAPI credentials).
- Register from repository root: `claude mcp add --transport stdio archai -- G:\Architect\ArchAI\.venv\Scripts\python.exe -m tools.mcp_server serve` (run from project root; verify CLI syntax locally).
- Tools: create_project, list_projects, get_project_status, update_requirements, revise_requirements, read_design_rules, generate_approved_floorplan.
- Use project IDs explicitly. Requirements and feasibility reuse RequirementsInterview, ProjectMemory and DesignKnowledge. Store only structured project records under output/.projects.
- Show exact request/context and unresolved items. Human runs ` .venv\Scripts\python.exe -m tools.mcp_server approve PROJECT_ID` in a separate terminal, reviews and types displayed phrase. Claude must not run approval. Generation consumes receipt before solver invocation; changed snapshot or knowledge revision invalidates it. Approval is conceptual only, not a security sandbox against an agent with unrestricted filesystem/shell access.
- Do not concurrently edit the same project via legacy agent. MCP project lock serializes adapter operations; after a crash inspect stale .mcp.lock before manual recovery. No automatic retries.
- Existing agent remains optional. Advanced services and candidate optimization are not yet exposed via MCP. Runtime verification pending.

## Explicit mode skills
- .claude/skills/architect/SKILL.md: user-invoked /architect; seven MCP tools; no shell, edits or alternate generators; local human approval and manual DXF acceptance.
- .claude/skills/developer/SKILL.md: user-invoked /developer; existing ICM development and authorization rules. Switching mode does not authorize changes.
- Skill allowed-tools is not a denylist. For technical isolation use a separate Claude Code session with locally verified deny permissions for shell, edits, delegation and other non-MCP tools; never use bypass-permissions. Do not overwrite existing user settings or hooks. Hard mode isolation and installed-version skill discovery remain unverified. Switching to developer in a restricted session requires exiting and starting a normal session.

## Architect-controlled dimension review
- `tools/mcp_server.py`: Pydantic request/room/budget schemas, strict canonical dimensions, legacy null cleanup on update. `review_room_dimensions(project_id, options)` compares saved, compact, preferred and spacious schedules using existing area and client budget checks; explicit ranges, fixed rooms preserved, no persistence or solver. Eight MCP tools; allow new tool locally. Automatic mode uses architect/AI-proposed bounds, not autonomous sizing. Runtime verification pending.

- Functional review extension: optional typed functional_briefs keyed by room ID (furniture dimensions and clearance, vehicle clearance rectangles, explicit stair parameters), gross_allowance_fraction and outdoor_room_ids. Reuses furniture packing and stair geometry; static parking only. Returns per-room checks, candidate-specific cost scenario/lower bound, knowledge conflicts and exact scheduled area. Outdoor IDs affect cost only, not solver placement. No saved changes, ventilation remains unknown before layout. Runtime pending.

Geometry diagnostics: optional geometry_labels selects up to two distinct returned schedules, geometry_seconds 1..20 shared solver budget, blocked_sides explicit. One attempt per schedule, no DXF, no selection. Reuses intelligent planning pipeline geometry-only mode; missing statutory rules remain unknown, confirmed request conflicts block. Parking/stairs remain rectangles, custom opening width blocked, default solver circulation policy applies. No budget certification or airflow validation.

Placed functional review runs only after geometry/opening checks pass. Reuses furniture placement with actual openings, ventilation analysis, static functional rectangles, and clear plus uncut wall footprint cost proxy. No maneuvering, stair access, continuous passage, airflow or statutory area certification. All modeled rooms charged; bounding void is not necessarily waste.

Access geometry reports hypothetical straight side-by-side vehicle access and conservative lower stair landing contact. No gate is added to the drawing; no turning, headroom or upper-floor certification. Failed screening is not proof of impossibility.

Optional ranking_weights requires geometry_labels. Positive weights for compactness, usable_space, ventilation, furniture, cost_efficiency. Geometry and dimension bounds gate comparison; missing weighted evidence yields no score. Cost adequacy capped at one, furniture supplied items only, ventilation window coverage. Advisory preferred ID is not approval or statutory validation.

Exact candidate export: review_room_dimensions with geometry_labels and persist_proposals=true saves eligible proposal snapshots without changing requirements. Human runs python -m tools.mcp_server approve-candidate PROJECT_ID SNAPSHOT_ID in separate terminal, reviews current requirements and exact proposal, then types displayed APPROVE CONCEPT phrase. generate_approved_floorplan(project_id,snapshot_id) consumes receipt and exports exact geometry. Changed requirements/knowledge invalidate snapshots. Conceptual only, unresolved requirements may remain, no statutory certification, no furniture/services export. No solver rerun.
