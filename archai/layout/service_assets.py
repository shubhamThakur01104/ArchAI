"""Catalog-backed service symbols, preserving existing placement envelopes."""
import math
import re

from archai.layout.asset_loader import AssetCatalog, AssetLoader, AssetError
from archai.layout.architectural_symbols import draw_electrical, draw_plumbing
from archai.layout.furniture_assets import _inside, _PLAN_VIEWS


# Explicit architectural classifications only. Schematic library entries
# must never be mistaken for physical installation fixtures.
_RULES = {
    "light": ("light", "luminaire"),
    "fan": ("fan",),
    "switch": ("switch",),
    "socket": ("socket", "outlet"),
    "toilet": ("toilet",),
    "sink": ("sink", "basin"),
    "kitchen_sink": ("sink",),
    "shower": ("shower",),
}


class ServiceAssetRenderer:
    def __init__(self, doc):
        self.doc = doc
        self.model = doc.modelspace()
        self.records = []
        self.attempted_import = False
        self.error = None
        try:
            catalog = AssetCatalog()
            self.loader = AssetLoader(doc, catalog)
            self.entries = catalog.search(category=None)
        except (AssetError, OSError, ValueError) as exc:
            self.entries = []
            self.error = str(exc)

    def _candidates(self, service, kind):
        for e in self.entries:
            if e.get("object_type") not in ("standalone_geometry", "named_block"):
                continue
            if e.get("source_units_raw") != 4 or e.get("scale_verification_required"):
                continue
            if str(e.get("orientation", "")).strip().casefold() not in _PLAN_VIEWS:
                continue
            category, sub = e.get("category"), e.get("subcategory")
            if service == "electrical":
                if (category, sub) != ("electrical_systems", "architectural_fixtures"):
                    continue
            elif (category, sub) not in (
                ("plumbing_systems", "architectural_fixtures"),
                ("residential_architecture", "furniture"),
                ("residential_architecture", "furniture_library_block"),
                ("residential_architecture", "sanitary_fixtures"),
            ):
                continue
            tokens = set(re.findall(r"[a-z0-9]+", " ".join(e.get("search_aliases", [])).casefold()))
            if not tokens.intersection(_RULES[kind]):
                continue
            if kind == "kitchen_sink" and "kitchen" not in tokens:
                continue
            if kind == "sink" and "kitchen" in tokens:
                continue
            yield e

    def _render(self, service, fixture_id, kind, origin, width, length,
                rotation, bounds, layer, fallback, centered=False):
        record = dict(id=fixture_id, kind=kind, mode="procedural", asset_id=None)
        failures = []
        for entry in self._candidates(service, kind):
            ref = None
            try:
                self.attempted_import = True
                # Electrical symbols are diagram markers, uniformly scaled to
                # fit the existing square envelope. Plumbing retains native size.
                name, factor, w, h, _ = self.loader._load(entry["asset_id"], None)
                w, h = w*factor, h*factor
                scale = min(width/w, length/h) if centered else 1.0
                if not centered and not (.9*width <= w <= width+1e-6
                                         and .9*length <= h <= length+1e-6):
                    raise AssetError("Native fixture dimensions do not fit")
                if centered:
                    point = (origin[0]-w*scale/2, origin[1]-h*scale/2)
                else:
                    point = origin
                result = self.loader.insert(entry["asset_id"], point,
                                            rotation=rotation, scale=scale)
                ref = result["reference"]
                if not _inside(result["bounds_ft"], bounds):
                    raise AssetError("Imported geometry exceeds reserved envelope")
                ref.dxf.layer = layer
                record.update(mode="cad_asset", asset_id=entry["asset_id"],
                              bounds_ft=result["bounds_ft"],
                              license_status=result["license_status"])
                break
            except (AssetError, ValueError, TypeError, RuntimeError) as exc:
                if ref is not None and ref.is_alive:
                    self.model.delete_entity(ref)
                failures.append(dict(asset_id=entry["asset_id"], reason=str(exc)))
        if record["mode"] == "procedural":
            fallback()
            record["reason"] = self.error or ("No compatible asset" if failures else
                                              "No catalog-confirmed architectural plan-view asset")
        if failures:
            record["rejected_assets"] = failures
        self.records.append(record)

    def electrical(self, fixture, size, layer):
        if not math.isfinite(size) or size <= 0:
            raise ValueError("Invalid electrical symbol size")
        x, y = fixture["origin"]
        def fallback():
            for e in draw_electrical(self.model, (x, y), kind=fixture["kind"], size=size):
                e.dxf.layer = layer
        self._render("electrical", fixture["id"], fixture["kind"], (x,y),
                     size, size, 0, (x-size/2,y-size/2,x+size/2,y+size/2),
                     layer, fallback, centered=True)

    def plumbing(self, fixture, layer):
        symbol = fixture["symbol"]
        def fallback():
            for e in draw_plumbing(self.model, **symbol):
                e.dxf.layer = layer
        self._render("plumbing", fixture["id"], fixture.get("kind", symbol["kind"]),
                     symbol["origin"], symbol["width"], symbol["length"],
                     symbol.get("rotation", 0), fixture["bounds"], layer, fallback)

    def report(self):
        return dict(items=self.records,
                    imported_count=sum(r["mode"] == "cad_asset" for r in self.records),
                    fallback_count=sum(r["mode"] == "procedural" for r in self.records),
                    asset_import_attempted=self.attempted_import,
                    redistribution_approved=False if self.attempted_import else None,
                    source_drawing_license_review_required=True)
