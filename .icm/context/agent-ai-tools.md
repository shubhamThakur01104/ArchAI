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
