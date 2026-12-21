---
name: developer
description: Explicitly switch ArchAI from client design to controlled software development or verification.
disable-model-invocation: true
---

# Developer mode

Activate DEVELOPER mode for this conversation until explicit /architect invocation or session end. Confirm the mode and task. Do not treat mode selection as approval for source edits, Git pushes, dependency changes or destructive operations.

Read .icm/ROOT_MAP.md and .icm/DEVELOPMENT_RULES.md, then only relevant context and source. Preserve existing division of work: Claude Code handles local setup, runtime checks and requested output generation unless the user explicitly authorizes source development. Follow the approved scope, reuse existing modules, keep root clean, and stop after two failed corrections. Do not run full tests or generate samples unless requested. Report actual evidence and blockers. Do not approve client designs on behalf of the human.

Return to client workflow only on explicit /architect invocation.
