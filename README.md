# ArchAI — AI-Controlled Floorplan Generation

**ArchAI** is a Python system that generates dimensionally accurate, validation-checked floorplans from structured room requirements. It uses a CP-SAT constraint solver (OR-Tools) to place rooms on a rectangular plot while satisfying adjacency, circulation, and geometric constraints.

---

## Version 1 Scope

| Phase | Capability | Status |
|-------|------------|--------|
| 1 | AI agent + tool integration | ✅ Implemented |
| 2 | Basic geometry engine (CP-SAT room placement) | ✅ Implemented |
| 3 | Room relationships, entrance & circulation | 🟡 In progress (Phase 3.3) |
| 4 | Setbacks & building footprint | ⏳ Pending |
| 5 | Physical wall generation | ⏳ Pending |
| 6 | Door placement | ⏳ Pending |
| 7 | Window placement | ⏳ Pending |
| 8 | Architectural dimensions & annotations | ⏳ Pending |
| 9 | Visual preview & CAD export | 🟡 Partial (DXF only) |
| 10 | End-to-end functional evaluation | ⏳ Pending |

**Current functional blocker**: The original four-room 30×40 ft benchmark fails circulation validation because the bathroom is accessible only through the bedroom (private-room transit rejection).

---

## Installation

```bash
# Clone and enter the repository
cd ArchAI

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# Install dependencies
pip install -r requirements.txt
```

**Requirements**: Python 3.10+, OR-Tools, ezdxf, Pydantic

---

## Usage

### 1. Single-room DXF generation (standalone)
```bash
python main.py
```
Generates a 12×14 ft bedroom DXF in `output/`.

### 2. Multi-room floorplan via Python API
```python
from tools.floorplan_generator import generate_floorplan

result = generate_floorplan(
    plot_width=30.0,
    plot_length=40.0,
    rooms=[
        {"id": "living", "type": "living_room", "width": 14.0, "length": 16.0},
        {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
        {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
        {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
    ],
    required_adjacencies=[{"source": "kitchen", "target": "living"}],
    forbidden_adjacencies=[{"source": "kitchen", "target": "bathroom"}],
    entrance_room_id="living",
    entrance_boundary="south",
    opening_width_ft=3.0,
)

print(result["success"], result["status"])
print(result["output_files"])
```

### 3. Conversational agent
```bash
python agent.py
```
Natural language → structured args → solver → validation → DXF/JSON export.

---

## Output

- **JSON**: Room coordinates, dimensions, validation results, adjacency validation
- **DXF**: CAD-compatible drawing for architectural review

Generated files appear in `output/` (gitignored).

---

## Authoritative Documentation

| Document | Purpose |
|----------|---------|
| `.icm/ROOT_MAP.md` | Canonical routing for all development requests |
| `.icm/SYSTEM_KNOWLEDGE.md` | Decisions, constraints, authoritative code references |
| `.icm/PROGRESS.md` | Single roadmap and progress tracker |
| `.icm/CAPABILITY_REGISTRY.md` | When to use each development capability |
| `.icm/workflows/requirements_to_architecture/CONTRACT.md` | Formal Requirements→Architecture workflow |

---

## Development Workflow

1. **Read `.icm/ROOT_MAP.md` first** — routes your request
2. **Consult `.icm/SYSTEM_KNOWLEDGE.md`** — approved decisions & constraints
3. **Check `.icm/CAPABILITY_REGISTRY.md`** — which skill/tool to use
4. **Follow `.icm/PROGRESS.md`** — roadmap & immediate next task

**Formal workflow**: Requirements → Architecture (two mandatory human approvals). Routine work (debugging, testing, minor fixes) uses interactive chat directly.

---

## Validation

```bash
# Run all tests
python -m pytest tests/ -v

# Single-room DXF verification
python main.py
```

All tests must pass before any changes are considered complete.