# LibreCAD Integration

**Purpose:** Create/modify DXF drawings programmatically, inspect them, verify geometry, and open them in LibreCAD — exposed to the agent as CAD tools with an active-drawing context.

## Implementation paths
- `tools/cad_tools.py` — `_ensure_app_id()`, `_get_active_drawing_path()`, `_load_drawing()`, `_find_entity_by_id()`, `_get_all_rooms()`, `create_drawing()`, `add_rectangle()`, `modify_rectangle()`, `inspect_drawing()`, `open_in_librecad()`, `verify_drawing()`, `TOOL_SPECS`
- `tools/dxf_generator.py` — `create_room_dxf()`, `calculate_area()` (legacy DXF tools)
- `agent.py` — registers these tools via `TOOL_SPECS` in the agent system prompt

## Entry points
- `tools/cad_tools.py:create_drawing(name="drawing")` — starts a drawing context
- `tools/cad_tools.py:add_rectangle(...)` / `modify_rectangle(...)` — CAD editing
- `tools/cad_tools.py:inspect_drawing()` / `verify_drawing()` — read/verify
- `tools/cad_tools.py:open_in_librecad(...)` — launches LibreCAD (waits for process)

## Dependencies
- `ezdxf` for DXF I/O; LibreCAD installed on the host for `open_in_librecad`
- `tools/registry.py` registers the tools; `agent.py` provides the natural-language entry

## Shared contracts
- Active-drawing context: most recent drawing path is remembered so `drawing_path` can be omitted
- Tools return JSON dicts; errors include messages
- `TOOL_SPECS` defines parameters for the LLM; tool execution goes through `registry.execute`

## Known limitations
- LibreCAD has no automation API; automation is done via ezdxf and LibreCAD is used only for opening/viewing (per the 2026-12-19 PoC)
- `librecad_help.txt` is an empty artifact (0 bytes) — not a functional reference