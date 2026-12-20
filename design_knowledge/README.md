# Architectural knowledge
Write ordinary English or Hindi in layout/instructions.md, elevation/instructions.md, electrical/instructions.md, plumbing/instructions.md or general/instructions.md. Create only folders you need. Ask ArchAI to read and learn the relevant instructions, or teach it directly in chat. Review extracted rules and type /knowledge approve CODE to confirm. /knowledge list shows saved rules.

Only required unconditional layout minimum width/length and shared-wall adjacency rules currently have executable mappings. Room types match exactly ignoring case; adjacency applies to every matching pair. Other rules are recorded as unsupported; required unsupported rules block agent floorplan generation until retired or replaced through a confirmed revision. Do not confirm unsupported mandatory rules unless you intend this restriction. Preferred rules are advisory. Editing Markdown does not automatically replace confirmed rules. No automatic image or DXF analysis. Local single-user compiled records are not encrypted; do not store secrets. Source text may be sent to the configured LLM.

## Revising rules
Ask in ordinary language to replace or retire a rule. Review the old and new rules and confirm with /knowledge approve CODE. /knowledge list shows active rules; /knowledge history shows all records. Revisions preserve old records. Concurrent sessions are unsupported.
