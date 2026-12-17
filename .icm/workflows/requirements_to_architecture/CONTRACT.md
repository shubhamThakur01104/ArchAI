# Requirements → Architecture Workflow Contract

**Purpose:** Define the Input, Do, Output, and Human Check contracts for the single formal development workflow.

**Workflow Trigger:** User says "Prepare requirements", "Design the architecture", or "I have a new feature idea"

---

## Stage 1: Requirements

### Input
- User feature idea (from chat conversation)
- `SYSTEM_KNOWLEDGE.md` (current constraints, decisions, unresolved questions)
- Existing codebase (`archai/`, `tools/`, `agent.py`) for reference — read relevant files only
- `ROOT_MAP.md` for routing context

### Do
1. Clarify scope with user through interactive chat
2. Write software requirements document covering:
   - Feature overview and rationale
   - Functional requirements (what the system must do)
   - Non-functional requirements (performance, security, usability, etc.)
   - Acceptance criteria (testable, specific)
   - Open questions requiring user decisions
   - References to authoritative code locations for any domain constraints
3. Save as `.icm/workflows/requirements_to_architecture/requirements.md` with state `draft`
4. Iterate with user until ready for approval

### Output
- **File:** `.icm/workflows/requirements_to_architecture/requirements.md`
- **State:** `awaiting_approval`
- **Front-matter:**
```yaml
---
state: awaiting_approval
created_at: YYYY-MM-DD
updated_at: YYYY-MM-DD
---
```

### Human Check (MANDATORY)
- **User must explicitly approve** before Architecture stage begins
- User may: **approve** (state → `approved`), **request changes** (state → `draft`, repeat Do), or **reject** (workflow ends)
- No automatic progression — approval is a deliberate user action
- Record approval in front-matter:
```yaml
---
state: approved
approved_by: user
approved_at: YYYY-MM-DD
---
```

---

## Stage 2: Architecture

### Input
- `requirements.md` (state: `approved` — **enforced**, not assumed)
- `SYSTEM_KNOWLEDGE.md`
- Existing codebase for patterns, conventions, integration points
- `ROOT_MAP.md` for routing context

### Do
1. Design software architecture covering:
   - Component diagram (text-based)
   - Interface specifications (inputs, outputs, contracts)
   - Data models and schemas
   - File change list (existing files to modify, new files to create)
   - Integration plan (how new code connects to `archai/`, `tools/`, `agent.py`)
   - Risks and mitigations
   - Test strategy
2. Reference existing patterns in `archai/`, `tools/`, `agent.py`
3. Save as `.icm/workflows/requirements_to_architecture/architecture.md` with state `draft`
4. Iterate with user until ready for approval

### Output
- **File:** `.icm/workflows/requirements_to_architecture/architecture.md`
- **State:** `awaiting_approval`
- **Front-matter:**
```yaml
---
state: awaiting_approval
created_at: YYYY-MM-DD
updated_at: YYYY-MM-DD
requires: requirements.md (approved)
---
```

### Human Check (MANDATORY)
- **User must explicitly approve** before Implementation begins
- User may: **approve** (state → `approved`), **request changes** (state → `draft`, repeat Do), or **reject** (workflow ends)
- No automatic progression — approval is a deliberate user action
- Record approval in front-matter:
```yaml
---
state: approved
approved_by: user
approved_at: YYYY-MM-DD
requires: requirements.md (approved)
---
```

---

## Post-Approval: Implementation

- Implementation proceeds via **normal interactive chat** (not ICM workflow)
- Context: `architecture.md` (state: `approved`), `requirements.md` (state: `approved`), relevant code
- Capabilities: `ecc:feature-dev`, `ecc:python-patterns`, `ecc:python-review` (mandatory after changes)
- Changes made directly to `archai/`, `tools/`, `agent.py`, tests as needed
- No additional ICM workflow overhead

---

## State Machine

```
Requirements: draft → awaiting_approval → approved → superseded
Architecture: draft → awaiting_approval → approved → superseded
```

**Transitions:**
- `draft` → `awaiting_approval`: Author signals readiness for review
- `awaiting_approval` → `approved`: User explicitly approves
- `awaiting_approval` → `draft`: User requests changes
- `approved` → `superseded`: New feature workflow replaces this one

---

## Enforcement Rules

1. **Architecture stage CANNOT start** unless `requirements.md` has state `approved`
2. **Implementation CANNOT start** unless `architecture.md` has state `approved`
3. **No implicit approval** — "sounds good" in chat is not approval; front-matter must be updated
4. **No skipping stages** — each stage's Human Check is mandatory
5. **Routine work bypasses workflow** — debugging, research, testing, minor fixes use interactive chat directly