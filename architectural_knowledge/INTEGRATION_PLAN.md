# Integration plan — audit first

Scope: single-floor residential 20x40, 25x50, 30x40 ft; 2BHK/3BHK subject to feasibility. No services, structural, elevation or 3D changes.

Audit tools/floorplan_generator.py, archai/homeai/topology_generator.py, archai/layout/solver.py, archai/layout/validator.py and archai/layout/drawing_pipeline.py (paths pending verification). Map existing behavior, gaps and conflicts. Preserve fixed user dimensions unless approved. Do not activate rules automatically.

First benchmark: 30x40 2BHK with explicit orientation, setbacks and requirements. Compare baseline and revised DXF on access, privacy, furniture fit, openings, dimensions, walls and manual LibreCAD review.
