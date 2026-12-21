# CAD Asset Mapping Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lightweight, centralized mapping system for all downloaded CAD assets so AI agents and runtime tools can locate required assets without repeatedly scanning the entire assets directory. Produces `.icm/ASSET_MAP.md`, `assets/catalog.json`, and updates to `.icm/ROOT_MAP.md`, `.icm/CAPABILITY_REGISTRY.md`, `.icm/PROGRESS.md`.

**Architecture:** A Python enumeration script (kept in /tmp, not committed to the repo) walks `assets/` with ezdxf, reads each DXF file's header (version, units), computes geometry bounding boxes where measurable, maps named blocks in `Complete-Lib-E.dxf` and `Complete-Lib-V.dxf` individually, and emits `assets/catalog.json`. A hand-written `.icm/ASSET_MAP.md` documents categories, use cases, classifications, missing categories, and unit/licensing restrictions. Three ICM index files are then edited to add one routing entry each.

**Tech Stack:** Python 3, ezdxf 1.4.5 (already installed), JSON.

**Spec:** The user's pasted "ArchAI — ICM CAD Asset Mapping" objective and task list.

## Global Constraints

- Do not move, rename, delete or duplicate downloaded assets.
- Do not create unnecessary folders or documentation.
- Do not modify existing application source code.
- Do not implement the asset loader yet.
- Do not invent filenames, dimensions, units, licenses or capabilities.
- Treat unitless assets as requiring scale verification.
- Treat uncertain licenses as unverified.
- Distinguish physical architectural objects from schematic electrical and plumbing symbols.
- Keep model railway and electronics assets indexed but outside the default residential architecture lookup.
- Do not generate DXF files, install dependencies or run full pytest.
- Do not commit or push.
- Validate catalog JSON syntax, unique asset IDs and referenced file paths.

## Review Focus

- Duplicate or non-unique asset IDs across 533 files + ~31 named blocks → caught by uniqueness validation.
- Referenced file paths that don't exist on disk → caught by path-existence validation.
- Unitless assets (raw $INSUNITS == 0) mislabeled as a real unit → flagged "requires scale verification".
- Schematic electrical/electronics/plumbing symbols confused with physical architectural furniture → separate categories.
- Model railway and electronics included in catalog but excluded from default residential architecture lookup → flagged in ASSET_MAP.md.

---

### Task 1: Write and run the catalog enumeration script

**Files:**
- Create (temporary, outside repo): `/tmp/generate_asset_catalog.py`
- Create: `assets/catalog.json`

**Interfaces:**
- Consumes: none (reads `assets/` directly)
- Produces: `assets/catalog.json` with one entry per DXF file (533) plus one entry per named block in the two Complete-Lib files (~31)

- [ ] **Step 1: Write enumeration script**

```python
# /tmp/generate_asset_catalog.py
import json, glob, os, re
import ezdxf
from ezdxf.math import BoundingBox

ROOT = "G:/Architect/ArchAI"
ASSETS = os.path.join(ROOT, "assets")
OUT = os.path.join(ROOT, "assets", "catalog.json")

UNIT_NAMES = {0:"Unitless",1:"Inches",2:"Feet",3:"Miles",4:"Millimeters",5:"Centimeters",6:"Meters",7:"Kilometers"}

def slug(s):
    return re.sub(r'[^A-Za-z0-9]+','-',s).strip('-').lower()

def aliases_from_stem(stem):
    parts = [p for p in re.split(r'[^A-Za-z0-9]+', stem) if p]
    base = ' '.join(parts).lower()
    out = {base, stem.lower()}
    for p in parts: out.add(p.lower())
    return sorted(out)

def categorize(rel):
    r = rel.replace('\\','/')
    if 'architect3-lcad' in r:
        cat = 'residential_architecture'
        if 'Complete8' in r: sub = 'furniture_library'
        elif 'Template8' in r: sub = 'template'
        elif 'Furniture8' in r: sub = 'furniture'
        else: sub = 'general'
    elif 'electrical1-lcad' in r:
        cat, sub = 'electrical_systems', 'schematic_symbols'
    elif 'electronics3-lcad' in r:
        cat, sub = 'electronics', 'schematic_symbols'
    elif 'modelrails' in r:
        cat, sub = 'model_railway', 'track'
    elif 'plumbing' in r:
        cat, sub = 'plumbing_systems', 'schematic_symbols'
    else:
        cat, sub = 'uncategorized', 'general'
    return cat, sub

def orientation_of(filename):
    m = re.search(r'-([EV])(?:\.dxf)?$', filename, re.I)
    if m:
        return {'E':'Elevation/end view','V':'View/front view'}[m.group(1).upper()]
    return 'unidentified'

def bbox_of_entities(entities):
    bb = BoundingBox()
    for e in entities:
        try: bb.add(e.bbox())
        except Exception: pass
    if bb.has_data:
        s = bb.size
        return {"min":[round(float(bb.extmin.x),3),round(float(bb.extmin.y),3)],
                "max":[round(float(bb.extmax.x),3),round(float(bb.extmax.y),3)],
                "width":round(float(s.x),3),"height":round(float(s.y),3)}
    return None

entries = []
seen_ids = set()

def add_entry(entry):
    aid = entry["asset_id"]
    if aid in seen_ids:
        raise SystemExit(f"DUPLICATE ASSET ID: {aid}")
    seen_ids.add(aid)
    entries.append(entry)

# 1) One entry per DXF file
dxf_files = sorted(glob.glob(os.path.join(ASSETS, "**", "*.dxf"), recursive=True))
for fpath in dxf_files:
    rel = os.path.relpath(fpath, ROOT).replace('\\','/')
    fname = os.path.basename(fpath)
    stem = os.path.splitext(fname)[0]
    try:
        doc = ezdxf.readfile(fpath)
        version = doc.dxfversion
        raw_unit = doc.header.get('$INSUNITS')
        unit_name = UNIT_NAMES.get(raw_unit, f'raw:{raw_unit}')
        msp = doc.modelspace()
        kinds = {}
        inserts = []
        for e in msp:
            kinds[e.dxftype()] = kinds.get(e.dxftype(),0)+1
            if e.dxftype()=='INSERT':
                inserts.append(e.dxf.name)
        is_lib = rel.endswith('Complete-Lib-E.dxf') or rel.endswith('Complete-Lib-V.dxf')
        # geometry bbox: for library containers use named blocks; otherwise modelspace
        if is_lib:
            geometry = None
            for b in doc.blocks:
                bb = bbox_of_entities(b)
                if bb:
                    geometry = bb; break
        else:
            geometry = bbox_of_entities(msp)
        cat, sub = categorize(rel)
        aid = f"{cat}-{slug(stem)}"
        entry = {
            "asset_id": aid,
            "relative_path": rel,
            "category": cat,
            "subcategory": sub,
            "object_type": "library_container" if is_lib else "standalone_geometry",
            "search_aliases": aliases_from_stem(stem),
            "dxf_version": version,
            "source_units_raw": raw_unit,
            "source_units": unit_name,
            "geometry_bbox": geometry,
            "orientation": orientation_of(fname),
            "named_block_references": inserts if inserts else None,
            "license_status": "unverified",
            "validation_status": "parsed",
            "intended_usage": f"{cat} asset for {sub}",
            "priority": "high" if cat=='residential_architecture' else ("medium" if cat in ('electrical_systems','plumbing_systems') else "low"),
            "scale_verification_required": raw_unit == 0,
        }
        add_entry(entry)
    except Exception as exc:
        aid = f"parse-error-{slug(stem)}"
        add_entry({
            "asset_id": aid, "relative_path": rel, "category": "uncategorized",
            "subcategory": "parse_error", "object_type": "standalone_geometry",
            "search_aliases": [stem.lower()], "dxf_version": None,
            "source_units_raw": None, "source_units": None,
            "geometry_bbox": None, "orientation": "unidentified",
            "named_block_references": None, "license_status": "unverified",
            "validation_status": f"parse_error:{exc}",
            "intended_usage": None, "priority": "low",
            "scale_verification_required": True,
        })

# 2) Named block entries for the two Complete-Lib files
for lib_rel in ['assets/architect3-lcad/Architect8-LCAD/Furniture8/Complete8/Complete-Lib-E.dxf',
                'assets/architect3-lcad/Architect8-LCAD/Furniture8/Complete8/Complete-Lib-V.dxf']:
    lib_path = os.path.join(ROOT, lib_rel)
    doc = ezdxf.readfile(lib_path)
    version = doc.dxfversion
    raw_unit = doc.header.get('$INSUNITS')
    unit_name = UNIT_NAMES.get(raw_unit, f'raw:{raw_unit}')
    orientation = 'Elevation/end view' if lib_rel.endswith('Complete-Lib-E.dxf') else 'View/front view'
    for b in doc.blocks:
        if b.name.startswith('*'):
            continue  # skip *Model_Space / *Paper_Space
        bb = bbox_of_entities(b)
        aid = f"residential_architecture-furniture-lib-{slug(lib_rel)}-{slug(b.name)}"
        add_entry({
            "asset_id": aid,
            "relative_path": lib_rel,
            "category": "residential_architecture",
            "subcategory": "furniture_library_block",
            "object_type": "named_block",
            "search_aliases": aliases_from_stem(b.name) + [b.name.lower()],
            "dxf_version": version,
            "source_units_raw": raw_unit,
            "source_units": unit_name,
            "geometry_bbox": bb,
            "orientation": orientation,
            "named_block_references": None,
            "named_block_name": b.name,
            "license_status": "unverified",
            "validation_status": "parsed",
            "intended_usage": "Reusable residential furniture block inserted via Complete-Lib container",
            "priority": "high",
            "scale_verification_required": raw_unit == 0,
        })

# Validate referenced paths exist
for e in entries:
    if not os.path.exists(os.path.join(ROOT, e["relative_path"])):
        raise SystemExit(f"MISSING FILE: {e['relative_path']}")

catalog = {
    "schema_version": 1,
    "generated_at": None,
    "source": "assets/ directory enumeration via ezdxf",
    "total_entries": len(entries),
    "file_entries": sum(1 for e in entries if e["object_type"] in ("standalone_geometry","library_container")),
    "named_block_entries": sum(1 for e in entries if e["object_type"]=="named_block"),
    "entries": entries,
}
with open(OUT,'w',encoding='utf-8') as fh:
    json.dump(catalog, fh, indent=2, ensure_ascii=False)
print("Wrote", OUT, "entries:", len(entries))
print("Duplicate IDs: none (would have raised)")
```
- [ ] **Step 2: Validate catalog JSON syntax, unique IDs, and paths**

Run the script; it raises on duplicate IDs or missing paths. Then independently load `assets/catalog.json` with `json.load`, assert it parses, count entries, and assert every `relative_path` exists under the repo.

- [ ] **Step 3: Report coverage**

Print counts by category, unit, validation status, and list unitless assets requiring scale verification.

---

### Task 2: Write `.icm/ASSET_MAP.md`

**Files:**
- Create: `.icm/ASSET_MAP.md`

**Interfaces:**
- Consumes: findings from Task 1 (categories, counts, unitless assets, license notes)
- Produces: the asset routing document

- [ ] **Step 1: Write ASSET_MAP.md**

Sections: asset categories & directory locations; architectural use cases; asset IDs / catalog lookup categories; immediate / future / out-of-scope classifications; missing asset categories; unit & licensing restrictions. Include the Complete-Lib named-block mapping summary and note that model railway & electronics are indexed but outside the default residential architecture lookup.

- [ ] **Step 2: Review against constraints**

Confirm no asset filenames, dimensions, units, licenses or capabilities are invented; unitless assets flagged; schematic vs physical distinguished.

---

### Task 3: Update ICM index files

**Files:**
- Modify: `.icm/ROOT_MAP.md` — add one concise routing entry for asset-related requests (Routing Table + Feature Index).
- Modify: `.icm/CAPABILITY_REGISTRY.md` — add asset inventory & lookup capability; mark runtime asset loader as planned, not implemented.
- Modify: `.icm/PROGRESS.md` — add the mapping milestone.

**Interfaces:**
- Consumes: catalog.json coverage numbers from Task 1
- Produces: edited ICM index files

- [ ] **Step 1: Add ROOT_MAP.md routing entry**

Add a row to the Routing Table ("Asset/catalog lookup" → `.icm/ASSET_MAP.md` + `assets/catalog.json`) and a row to the Feature Index ("CAD asset catalog" → `.icm/ASSET_MAP.md`, `assets/catalog.json`).

- [ ] **Step 2: Add CAPABILITY_REGISTRY.md entry**

Add a table row documenting `assets/catalog.json` as the canonical machine-readable registry and `.icm/ASSET_MAP.md` as the routing doc; mark "runtime asset loader: planned, not implemented".

- [ ] **Step 3: Add PROGRESS.md milestone**

Add a dated entry under Historical Completion Log (or current status) recording the asset mapping milestone, catalog coverage, and that the loader is not yet implemented.

- [ ] **Step 4: Final review**

Re-read all three edited files and confirm the changes are concise, accurate, and limited to the asset-mapping scope.
