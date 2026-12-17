# ArchAI Stabilization Report

## Confirmed Bugs
1. **OR-Tools 10.x Deprecation**: `NewIntVar` deprecated → replaced with `new_int_var` wrapper in `geometry_engine.py`
2. **Geometry Validator Bug**: `dimension_errors` unconditionally appended room labels in `geometry_validator.py:348` → moved inside failure-only block
3. **System Prompt Accuracy**: AI made unsupported claims about directional placement, Vastu, regulatory compliance → updated `SYSTEM_PROMPT` in `agent.py`

## Issues That Were Not Actual Bugs
4. **Tool Registration**: `generate_floorplan` registered exactly once — duplicate registration raises `ValueError`, no double-registration occurs
5. **Solver Execution Limits**: 30s timeout per attempt, max 3 retries via `CP_SOLVER_MAX_ATTEMPTS`, timeouts distinguished from infeasibility, single-worker config preserved

## Files Modified
- `archai/homeai/geometry_engine.py` — OR-Tools API modernization (30+ calls replaced)
- `archai/homeai/geometry_validator.py` — fixed dimension_errors reporting bug
- `agent.py` — updated SYSTEM_PROMPT with accuracy guardrails

## Automated Test Results
All 38 tests pass:
- `test_floorplan_tool.py`: 24/24 passed
- `test_layout.py`: 9/9 passed
- `test_agent.py`: 5/5 passed
- `python main.py`: single-room DXF generation verified

## Live API Test Results
- `python main.py`: Bedroom 12×14 ft DXF generated and verified — geometry PASSED, area 168 sq ft verified
- Valid four-room layout: 540 sq ft total, 45% plot allocation, all validations passed
- Impossible layouts correctly rejected (exceeds plot, total area exceeds, cannot tile)
- Solver timeout handling distinguishes infeasible from timeout

## Remaining Limitations
- 2495+ OR-Tools deprecation warnings still exist (Add, AddBoolOr, NewBoolVar, Value calls) — planned for follow-up
- No Vastu/directional constraint implementation yet (per project restrictions)
- Multi-story support deferred (per research report)

## Files Recommended for Next Git Checkpoint
- `archai/homeai/geometry_engine.py`
- `archai/homeai/geometry_validator.py`
- `agent.py`
