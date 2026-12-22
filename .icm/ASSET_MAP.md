# ArchAI ICM CAD Asset Map

**Purpose:** Lightweight, centralized routing document for all downloaded CAD assets under `assets/`, so AI agents and future runtime tools can locate required assets without repeatedly scanning the entire assets directory. Companion machine-readable registry: `assets/catalog.json` (auto-enumerated via ezdxf).

**Scope constraint:** Do not move, rename, delete or duplicate downloaded assets. Source structure is preserved as downloaded.

---

## Asset categories and directory locations

| Category | Directory | Count (DXF files) | Notes |
|----------|-----------|-------------------|-------|
| Residential architecture (furniture & fittings) | `assets/architect3-lcad/Architect8-LCAD/` | 29 standalone + 2 library containers | `Furniture8/3000x3000/` (29 end-view/elevation pairs), `Complete8/Complete-Lib-E.dxf` & `Complete-Lib-V.dxf` (library containers), `Template8/ag-3000x3000-architech3.dxf` (1 template) |
| Electrical systems (schematic symbols) | `assets/electrical1-lcad/Electrical1-LCAD/` | 28 | Relay, breaker, fuse, motor, generator, CT/PT, wave trap, templates |
| Electronics (schematic symbols) | `assets/electronics3-lcad/Electronic8-LCAD/` | 152 | Passive/active components, valves, tubes, logic, examples, 40x40/80x80 symbol sets |
| Model railway (track) | `assets/modelrails/model railways/` | 304 | Fleischmann HO (Modelrail, Profirail), Märklin HO M, Roco HO Brass & Nickel-Silver |
| Plumbing systems (schematic symbols) | `assets/plumbing/Hydro/` | 16 | Valves, circulation, expansion vessel, gauges, flexible hoses |
| Root-level (uncategorized) | `assets/gas-stove-4-flames.dxf` | 1 | Kitchen appliance; categorized `uncategorized` (no library folder) |

**Catalog totals:** 562 entries = 533 file entries + 29 named-block entries.

---

## Architectural use cases

- **Residential architecture** — default residential architecture lookup: furniture & fittings for floorplan furnishing (beds, tables, chairs, sofas, toilets, baths, sinks, kitchen units, wardrobes).
- **Complete-Lib named blocks** — reusable blocks inserted via the Complete-Lib container files; mapped individually in `assets/catalog.json` without duplicating source files (see Named blocks below).
- **Electrical systems** — schematic electrical symbols only (relays, breakers, CT/PT, etc.); distinct from architectural lighting/fixture symbols. Indexed but outside the default residential architecture lookup.
- **Plumbing systems** — schematic plumbing symbols only (valves, gauges, expansion vessels); distinct from architectural sanitary ware. Indexed but outside the default residential architecture lookup.
- **Electronics** — schematic electronics symbols (components, valves, tubes, logic); outside the default residential architecture lookup.
- **Model railway** — track geometry (HO scale); outside the default residential architecture lookup.
- **Template** — `ag-3000x3000-architech3.dxf` title/template sheet.

---

## Asset IDs and catalog lookup categories

Each entry in `assets/catalog.json` carries a stable `asset_id` of the form `<category>-<slugified-stem>`, e.g. `residential_architecture-bed-double-e`, plus `search_aliases` derived from the filename. Lookup categories:

- `residential_architecture` (furniture, furniture_library, furniture_library_block, template, general) — default residential architecture lookup.
- `electrical_systems` (schematic_symbols) — indexed, outside default residential lookup.
- `plumbing_systems` (schematic_symbols) — indexed, outside default residential lookup.
- `electronics` (schematic_symbols) — indexed, outside default residential lookup.
- `model_railway` (track) — indexed, outside default residential lookup.
- `uncategorized` (general) — root-level assets without a library folder.

Query by `category`, `subcategory`, `object_type` (`standalone_geometry`, `library_container`, `named_block`), `search_aliases`, or `asset_id`.

---

## Named blocks (Complete-Lib files)

Mapped individually without duplicating source files:

**Complete-Lib-E.dxf** (end view / elevation orientation) — 15 blocks:
DRESSER, BEDSIDE TABLE, DOUBLE BED, WARDROBE, SOFA, LOUNGER, TV, COFFEE TABLE, TABLE, CHAIR, TOILET, BATH, SINK, KITCHEN SINK, BREAKFAST BAR.

**Complete-Lib-V.dxf** (front view orientation) — 14 blocks:
V-BEDTABLE, V-DRAWERS, V-CHAIR, V-SOFA, V-FRIDGE, V-WORKTOP, V-COFFEETABLE, V-BATH, V-BED, V-TOILET, V-BASIN, V-RDTABLE, V-SINK, V-COOKER.

Each named block has its own `asset_id`, `geometry_bbox`, `orientation`, and `named_block_name`, pointing at the shared container `relative_path`.

---

## Classifications

**Immediate (in scope, done):**
- Centralized routing doc (`.icm/ASSET_MAP.md`) + machine-readable registry (`assets/catalog.json`).
- Routing entry in `.icm/ROOT_MAP.md`, capability entry in `.icm/CAPABILITY_REGISTRY.md`, milestone in `.icm/PROGRESS.md`.
- Named-block mapping for both Complete-Lib files.
- Validation: JSON syntax, unique asset IDs, referenced path existence (all 562 paths confirmed present).

**Future (planned, not implemented):**
- Runtime asset loader (marked planned in CAPABILITY_REGISTRY.md).
- DXF block-reference resolution, insertion-point/scale normalization, visual preview generation.

**Out of scope:**
- Moving, renaming, deleting, or duplicating assets.
- Modifying application source code (`archai/`, `tools/`, `agent.py`).
- Implementing the asset loader in this session.
- Generating DXF files, installing dependencies, running full pytest.
- Committing or pushing.

---

## Missing asset categories

The following categories appear to be absent or under-represented (based on directory enumeration only; not confirmed against original download source):
- Architectural doors, windows, and entrances as distinct physical objects (currently represented only within furniture/Complete-Lib blocks).
- Kitchen fixtures and sanitary ware as a distinct category from general furniture.
- Architectural lighting fixtures and switches (electrical folder holds schematic symbols only).
- Structural elements (columns, beams, stairs, foundations).
- Site/landscape elements.
- Additional title blocks/templates beyond the single `ag-3000x3000-architech3.dxf`.

---

## Unit and licensing restrictions

**Units:** `source_units` read from each DXF header `$INSUNITS`. Values observed: Millimeters (545 entries), Unitless (17 entries). Unitless assets require scale verification before use in a feet-based floorplan pipeline. The 17 unitless assets: `assets/gas-stove-4-flames.dxf` and all 16 `assets/plumbing/Hydro/*.dxf` files.

**Licensing:** All license statuses recorded as `unverified` (no license file present in `assets/`; READMEs state parts supplied "without any Warranty" under GPL terms, but this is not treated as a confirmed license). Treat uncertain licenses as unverified; do not invent license terms.

**Physical vs schematic:** Physical architectural objects (residential furniture/fittings) are distinguished from schematic electrical, plumbing, and electronics symbols, which are indexed but kept out of the default residential architecture lookup.

**Model railway & electronics:** Indexed in `assets/catalog.json` but explicitly outside the default residential architecture lookup.


## Runtime loader (2026-12-21)
`archai/layout/asset_loader.py`: `AssetCatalog.get/search/path`, `AssetLoader.insert`. Native block import via ezdxf xref, millimeters to feet, explicit unitless scale, reusable definitions, rotated bounds and license metadata. Default search is residential; orientation must be checked explicitly: elevation/front-view assets are not confirmed plan-view furniture. Historical planned/out-of-scope notes above refer to mapping milestone only. Runtime and visual checks pending; no automatic placement or pipeline integration. Failed imports may leave unused block definitions in destination; discard destination on import failure if atomicity is required.


## Furniture integration
`archai/layout/furniture_assets.py:render_furniture` automatically selects explicitly catalog-labelled top/plan-view furniture only; front/elevation/unidentified entries excluded. Native size and actual rotated bounds must fit existing optimizer footprint. Missing/incompatible assets use procedural fallback. No orientation metadata was changed without visual evidence. Runtime and LibreCAD verification pending.


## Service asset integration
`archai/layout/service_assets.py:ServiceAssetRenderer` is called by electrical/plumbing DXF exporters. Only explicit architectural plan-view classifications and known mm units qualify; schematic libraries excluded. Electrical symbols uniformly fit existing marker envelope; plumbing native size must match reserved footprint. Fallback retains existing symbols. No asset metadata changed. Export reports include asset_rendering; rejected imports may leave unused definitions and source drawing may already contain licensed assets. Runtime/visual verification pending.

- FloorPlanner CC0 reuse: `assets/floorplanner/furnishings.json` contains 11 upstream SVGs with blob provenance; `archai/layout/floorplanner_assets.py:render_native_symbol` converts restricted rect/line/circle/ellipse outlines (curves approximated as polylines), inches to feet, 0/90 rotation, native footprint matching and bounds checks. `furniture_assets.py` uses this after existing CAD candidates and before procedural fallback. No GUI dependency, optimizer changes or full library import. Runtime and LibreCAD verification pending; feature branch only.
