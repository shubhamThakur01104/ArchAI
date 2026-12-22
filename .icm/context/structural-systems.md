# Structural Systems

**Purpose:** Generate structural geometry (grid-based columns/beams/slabs/footings with openings), run the structural planning pipeline, export structural DXF, and draw stairs/stair geometry.

## Implementation paths
- `archai/layout/structural_geometry.py` — `positive()`, `rectangle()`, `overlaps()`, `build_structure(x_grid, z_grid, *, allowed_bounds, column_size, beam_size, slab_bounds, slab_thickness, footing_size=None, openings=(), rooms=(), omit_columns=(), omit_beams=())`
- `archai/layout/structural_pipeline.py` — `plan_structure(x_grid, z_grid, *, base_path=None, output_path=None, allow_conflicts=False, **geometry_options)`
- `archai/layout/structural_export.py` — `export_structural_dxf(base_path, output_path, structure)`
- `archai/layout/staircase.py` — `plan_stair(height_ft, *, kind='straight', width_ft=3.5, max_riser_ft=7/12, tread_ft=10/12, landing_ft=None, origin=(0,0))`
- `archai/layout/staircase_export.py` — `draw_stair(msp, stair, *, layer='STAIRS')`, `export_floor_stairs(base_path, output_path, building, floor_id)`
- `archai/layout/architectural_symbols.py` — symbol helpers used with stair/structural drawing

## Entry points
- `structural_geometry.py:build_structure()` — builds the structural model (columns, beams, slab, footings)
- `structural_pipeline.py:plan_structure()` — runs structural planning and writes output
- `structural_export.py:export_structural_dxf()` — exports structural DXF
- `staircase.py:plan_stair()` — computes stair geometry (riser/tread/landing)
- `staircase_export.py:export_floor_stairs()` — exports per-floor stair DXF

## Dependencies
- `drawing_pipeline.py` / rooms + wall data → structural geometry (opening cuts)
- `dxf_export.py` base geometry → structural/stair exports
- `multistorey.py:plan_building(floors, connections)` coordinates multiple floors/stairs

## Shared contracts
- Grid-based structural model: x_grid/z_grid define column/beam spacing; sizes in feet; openings cut from geometry
- Structural conflicts detectable (`allow_conflicts=False` default); omit lists for columns/beams
- Stairs: max riser 7/12 ft, default tread 10/12 ft, default width 3.5 ft, kind `'straight'`
- Stair export uses `STAIRS` layer by default; per-floor export takes a building + floor id

## Known limitations
- Structural planning is not yet integrated as a first-class floorplan-generator phase (workflow Phase 10-style)
- No code-level structural engineering verification (load calculations, code compliance)
- Structural grid proposals (f19c67f), feature/structural-planning: `archai/layout/structural_grid.py:propose_structural_grids` reuses build_structure for bounded dense/sparse full-axis grids, envelope-inset columns and conservative clear-room projection gaps. Explicit member dimensions and advisory span threshold; rank by drafting conflicts/span flags. No room relocation, engineering sizing, new dependencies or runtime checks. Full-axis strategy may miss feasible staggered grids; door/window and survey coordination pending. Next improve local column candidates and beam/opening coordination. External structural library evaluation pending; dev/master unchanged.

- Optional PyNite adapter (4087725), requirements-structural.txt (0280da4): upstream JWock82/Pynite main pyproject and MIT LICENSE inspected, version 3.3.0, Python >=3.11, classifiers through 3.13, numpy>=2.4, scipy, matplotlib, prettytable. Base numpy 2.5.5 satisfies declared minimum; Windows Python 3.15 wheel/runtime compatibility unverified. No visualization extras. `archai/layout/structural_analysis.py:analyze_frame` explicit SI nodes, members, materials, sections, supports, nodal loads and combinations; sparse linear analysis with stability check, finite nodal displacement/reaction results. No inferred gravity, member forces extraction, capacity, slab/seismic analysis or independent equilibrium verification. Standalone adapter; geometry-to-frame bridge and runtime checks pending. Base requirements/dev/master unchanged.

- Geometry-to-frame bridge (37b1f27): `archai/layout/structural_frame.py:build_frame`, `analyze_structure_frame` convert issue-free single-storey structural reports from CAD feet to SI X/Y(vertical)/Z nodes, column/beam centerlines, stable source IDs. Explicit per-member material/section/rotation and per-column base restraints required; loads and combinations passed to existing PyNite adapter. No automatic stiffness, gravity, slab or footing model, multistorey conversion, independent geometry verification or engineering approval. Source only; no tests, samples or new dependencies. Next verify upstream API and extract member forces. Dev unchanged during Claude testing.

- Member response extraction (a21694a): inspected upstream Pynite/PhysMember.py main scalar response signatures; structural_analysis.analyze_frame now returns member_results keyed by combination and analytical member ID, 11 equally spaced local stations per member, axial/shear/moment/torsion/displacements in SI, signed sampled minima/maxima and station locations. Existing frame source_map links CAD IDs. Not exact continuous extrema, relative span deflection, capacity or design verification. Upstream release/API runtime compatibility and numerical benchmark pending; no tests or DXF generated, dev/master untouched. Next explicit load generation and equilibrium screening.

- Gravity load generation (852cca8), distributed adapter (fcea7fa): structural_loads.generate_gravity_loads uses explicit gravity, mass density, section area, beam tributary widths, slab/finish and live pressures, wall line loads; produces full-length global FY loads and source ledger/case totals. structural_analysis and structural_frame accept distributed_loads, reuse upstream add_member_dist_load. No automatic tributary coverage, slab opening deductions, code factors, joint volume corrections or equilibrium verification. Source only; runtime pending. Next column placement and equilibrium screening. Dev/master unchanged.

- Structural site hazard intake `structural_site_review.review_site_hazards` (377fdec): mandatory roadmap requirement for location-specific earthquake, landslide, flood, cyclone, snow and subsidence evidence; unknown remains unknown, no automatic safety or sizing, geotechnical/site suitability review required. Live authoritative data and pipeline integration pending. `structural_coordination.audit_structural_coordination` (779cc9e) adds standalone Shapely column/opening overlap and optional survey containment screening; no beam elevation verification. Local candidate optimization and integration pending. No tests or DXF generation; dev/master unchanged.

- Local column candidates (7cb7034): structural_candidates.propose_local_grids generates bounded dense/sparse axes from room edge gaps, filters individual intersections against clear rooms, realized openings, slab holes and optional survey, reuses build_structure and coordination audit, ranks geometric conflicts, connectivity, isolated columns and span flags. Includes mandatory location hazard intake; no automatic hazard sizing, beam bridging, slab coverage, door swing/elevation or engineering verification. No solver changes, new dependencies, tests or DXF. Next multistorey alignment and load equilibrium. Dev/master unchanged.

- Multistorey frame (2479d0b): structural_multistorey.build_multistorey_frame reuses single-storey bridge, stacks explicit heights with shared joints at exact matching plan centers, rejects unsupported upper columns, retains base-only restraints and storey-qualified source IDs. Bounded 10 storeys/400 nodes/1000 members; location hazard intake mandatory, future unmodeled floors explicitly excluded. analyze_multistorey_frame forwards explicit nodal/distributed loads. No transfer system, diaphragm, foundation stiffness, capacity or seismic verification. Source only; runtime pending. Next foundation/geotechnical coordination and equilibrium screening. Dev/master unchanged.

- Foundation screening (7a641ef): `archai/layout/structural_foundation.py:screen_foundations` maps explicit base support reactions to isolated footing footprints, service combinations and additional downward loads; gross average pressure comparison only with sourced allowable gross pressure. Flags overlap, missing footings, eccentric geometry, survey/envelope conflicts and uplift review. Mandatory site hazard intake; no automatic sizing, settlement, slope stability, eccentric bearing or engineering approval. Runtime pending; next structural DXF integration and equilibrium review. Dev/master unchanged.

- Structural drawing package (1b37ef7): structural_package.export_structural_package coordinates explicit floor geometry and realized openings, optional survey, mandatory site hazard evidence, then exports separate editable floor DXFs via existing structural_export (3b078bf dark layer colors and bounded review notes). Fresh output folder, geometry conflict gate, no source overwrite. No analytical diagrams, independent base correspondence or atomic rollback; runtime and LibreCAD pending. Next source integration review and equilibrium screening. Dev/master unchanged.

- Structural workflow (e74c557), equilibrium (34340d8/faef4f1): structural_workflow.review_structural_project connects explicit floor geometry coordination, multistorey frame, gravity ledger, PyNite and optional DXF package. Global force/moment balance per combination includes nodal forces/couples, exact integrated full-length linear distributed loads and reactions; failed equilibrium flags analysis and blocks workflow drawing export. Foundation screening remains separate; no automatic sizing, lateral hazard analysis, production tool integration or numerical benchmark. Source only; runtime pending. Dev/master unchanged. Next bounded source corrections and runtime acceptance handoff.
