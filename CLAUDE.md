# ArchAI Project Instructions

Documentation is consolidated. Canonical rules and routing live in `.icm/`; this file is a thin entry point for Claude Code.

## Development Rules
@./.icm/DEVELOPMENT_RULES.md

## Startup & Routing Map
@./.icm/ROOT_MAP.md

## Working modes
Invoke `/architect` for client design or `/developer` for explicitly authorized development/setup. Stay in the selected mode until the user switches or ends the session. Default to architectural design for client requests. Skills guide behavior, not hard permission isolation.

## Architectural design mode (default)
Use ArchAI MCP tools for client projects; do not edit source or create ad hoc generators. Read .icm/context/agent-ai-tools.md for the MCP workflow. Ask missing requirements, show exact proposed inputs and unresolved constraints, and request separate human terminal approval before generation. Never execute the approval command yourself. Report actual DXF path and stop for manual LibreCAD review. If MCP is unavailable, report setup blocker; do not bypass approval via Python or shell. Development mode only on explicit request.

## Git workflow
Use `dev` for development and local testing; `master` is reserved for explicitly approved, verified releases. Follow the branch and release policy in `.icm/DEVELOPMENT_RULES.md`. Do not merge or tag on behalf of the user without approval.
