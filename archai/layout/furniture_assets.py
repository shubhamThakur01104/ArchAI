"""Render approved plan-view CAD furniture inside existing optimizer footprints."""
import math
import re

from archai.layout.asset_loader import AssetCatalog, AssetLoader, AssetError
from archai.layout.architectural_symbols import draw_furniture


# Exact semantic tokens, not arbitrary substring matches.
_KIND_TERMS = {
    "bed": ("bed",), "sofa": ("sofa",), "table": ("table",),
    "wardrobe": ("wardrobe",), "counter": ("counter", "worktop"),
    "toilet": ("toilet",), "basin": ("basin",),
    "shower": ("shower",), "kitchen_counter": ("worktop", "counter"),
    "fridge": ("fridge", "refrigerator"),
}
_PLAN_VIEWS = {"top view", "plan view", "top", "plan"}


def _matches(entry, kind):
    if entry.get("category") != "residential_architecture":
        return False
    if entry.get("subcategory") not in ("furniture", "furniture_library_block"):
        return False
    if entry.get("object_type") not in ("standalone_geometry", "named_block"):
        return False
    if str(entry.get("orientation", "")).strip().casefold() not in _PLAN_VIEWS:
        return False
    if entry.get("source_units_raw") != 4 or entry.get("scale_verification_required"):
        return False
    # Only use names/aliases that explicitly identify the requested object.
    aliases = entry.get("search_aliases", [])
    tokens = set(re.findall(r"[a-z0-9]+", " ".join(aliases).casefold()))
    if kind == "bed" and tokens.intersection({"table", "bedside", "dresser"}):
        return False
    if kind == "table" and tokens.intersection({"bed", "bedside"}):
        return False
    return bool(tokens.intersection(_KIND_TERMS.get(kind, ())))


def _inside(actual, reserved, tolerance=1e-6):
    lo, hi = actual
    x, y, X, Y = reserved
    return (all(math.isfinite(v) for v in (*lo, *hi))
            and lo[0] >= x-tolerance and lo[1] >= y-tolerance
            and hi[0] <= X+tolerance and hi[1] <= Y+tolerance
            and abs(lo[2]) <= tolerance and abs(hi[2]) <= tolerance)


def render_furniture(doc, placed, *, catalog=None):
    """Use native-size CAD blocks only when they fit the reserved footprint.

    No nonuniform scaling or optimizer changes. Missing or incompatible
    assets retain the original editable symbol and an explicit report.
    SVG/HTML remain schematic, not a rendering of imported CAD geometry.
    """
    model = doc.modelspace()
    records = []
    try:
        catalog = catalog if catalog is not None else AssetCatalog()
        loader = AssetLoader(doc, catalog)
        entries = catalog.search()
        catalog_error = None
    except (AssetError, OSError, ValueError) as exc:
        loader = None
        entries = []
        catalog_error = str(exc)

    for item in placed:
        symbol = item["symbol"]
        kind = symbol["kind"]
        record = dict(id=item["id"], kind=kind, mode="procedural",
                      asset_id=None, reason=None)
        candidates = [e for e in entries if _matches(e, kind)]
        failures = []
        for entry in candidates:
            ref = None
            try:
                result = loader.insert(entry["asset_id"], symbol["origin"],
                                       rotation=symbol["rotation"])
                ref = result["reference"]
                w, h = result["size_ft"]
                # Preserve actual asset size. Require a close match to the
                # requested furniture size, not merely a tiny object that fits.
                if not (.90*symbol["width"] <= w <= symbol["width"]+1e-6
                        and .90*symbol["length"] <= h <= symbol["length"]+1e-6):
                    raise AssetError("Native dimensions do not match requested footprint")
                if not _inside(result["bounds_ft"], item["bounds"]):
                    raise AssetError("Imported geometry exceeds reserved footprint")
                record.update(mode="cad_asset", asset_id=entry["asset_id"],
                              bounds_ft=result["bounds_ft"],
                              license_status=result["license_status"],
                              redistribution_approved=False)
                break
            except (AssetError, ValueError, TypeError, RuntimeError) as exc:
                if ref is not None and ref.is_alive:
                    model.delete_entity(ref)
                failures.append(dict(asset_id=entry["asset_id"], reason=str(exc)))
        if record["mode"] == "procedural":
            from archai.layout.floorplanner_assets import render_native_symbol
            native_id = render_native_symbol(model, symbol, item["bounds"])
            if native_id is not None:
                record.update(mode="floorplanner_asset", asset_id=native_id,
                              license_status="CC0-1.0", redistribution_approved=True)
        if record["mode"] == "procedural":
            draw_furniture(model, **symbol)
            record["reason"] = (catalog_error or
                                ("No compatible native-size asset" if candidates
                                 else "No catalog-confirmed plan-view asset"))
        if failures:
            record["rejected_assets"] = failures
        records.append(record)
    return dict(items=records,
                imported_count=sum(r["mode"] == "cad_asset" for r in records),
                floorplanner_count=sum(r["mode"] == "floorplanner_asset" for r in records),
                fallback_count=sum(r["mode"] == "procedural" for r in records),
                preview_mode="schematic",
                redistribution_approved=False if any(r["mode"] == "cad_asset" for r in records) else None)
