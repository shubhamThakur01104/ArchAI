"""Catalog-backed CAD imports. All target drawing coordinates are feet."""
from pathlib import Path
import hashlib
import json
import math

import ezdxf
from ezdxf import bbox, xref
from ezdxf.math import Vec3


class AssetError(ValueError):
    """An asset cannot safely be resolved or imported."""


class AssetCatalog:
    def __init__(self, root=None):
        self.root = Path(root or Path(__file__).resolve().parents[2]).resolve()
        try:
            data = json.loads((self.root / "assets/catalog.json").read_text(encoding="utf-8"))
            if data["schema_version"] != 1:
                raise AssetError("Unsupported catalog schema")
            self.entries = {e["asset_id"]: e for e in data["entries"]}
            if len(self.entries) != len(data["entries"]):
                raise AssetError("Duplicate asset IDs")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise AssetError(f"Invalid asset catalog: {exc}") from exc

    def get(self, asset_id):
        try:
            return dict(self.entries[asset_id])
        except KeyError as exc:
            raise AssetError(f"Unknown asset: {asset_id}") from exc

    def search(self, query="", *, category="residential_architecture",
               subcategory=None, object_type=None, orientation=None):
        terms = query.casefold().replace("-", " ").split()
        results = []
        for e in self.entries.values():
            if any(value is not None and e.get(key) != value for key, value in
                   (("category", category), ("subcategory", subcategory),
                    ("object_type", object_type), ("orientation", orientation))):
                continue
            haystack = " ".join([e["asset_id"], *e.get("search_aliases", [])])
            haystack = haystack.casefold().replace("-", " ").replace("_", " ")
            if all(term in haystack for term in terms):
                results.append(dict(e))
        return sorted(results, key=lambda e: e["asset_id"])

    def path(self, entry):
        base = (self.root / "assets").resolve()
        path = (self.root / entry["relative_path"]).resolve()
        if not path.is_relative_to(base) or path.suffix.lower() != ".dxf":
            raise AssetError("Asset path must be a DXF inside assets/")
        if not path.is_file():
            raise AssetError(f"Local asset missing: {entry['relative_path']}")
        return path


def _positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise AssetError("Scale must be finite and positive")
    return value


class AssetLoader:
    """One loader per destination document; imports reusable native DXF blocks.

    Insertion anchors the lower-left of the unrotated source bounds.
    Rotation is in degrees around that anchor. No automatic placement.
    """

    def __init__(self, doc, catalog=None):
        self.doc = doc
        self.catalog = catalog or AssetCatalog()
        if doc.units not in (0, 2):
            raise AssetError("Destination must use feet (or explicitly unitless feet)")
        self._cache = {}

    def _load(self, asset_id, unitless_feet_per_unit):
        entry = self.catalog.get(asset_id)
        kind = entry.get("object_type")
        if kind not in ("standalone_geometry", "named_block"):
            raise AssetError("Select a standalone asset or named block, not a library")
        path = self.catalog.path(entry)
        try:
            source = ezdxf.readfile(path)
            units = source.units
            if units != entry.get("source_units_raw"):
                raise AssetError("Source units differ from catalog")
            if units == 4:
                if unitless_feet_per_unit is not None:
                    raise AssetError("Explicit unitless scale only applies to unitless assets")
                factor = 1 / 304.8
            elif units == 0:
                if unitless_feet_per_unit is None:
                    raise AssetError("Unitless asset requires verified feet per source unit")
                factor = _positive(unitless_feet_per_unit)
            else:
                raise AssetError(f"Unsupported source units: {units}")
            key = (asset_id, factor)
            if key in self._cache:
                return self._cache[key]
            if kind == "named_block":
                name = entry.get("named_block_name")
                if not name or name not in source.blocks:
                    raise AssetError("Named block missing from source")
                # Stage only the selected block, retaining its nested resources.
                model = source.modelspace()
                for entity in list(model):
                    model.delete_entity(entity)
                model.add_blockref(name, (0, 0, 0))
            bounds = bbox.extents(source.modelspace())
            if not bounds.has_data:
                raise AssetError("Asset has no measurable geometry")
            lo, hi = bounds.extmin, bounds.extmax
            if not all(math.isfinite(v) for v in (*lo, *hi)):
                raise AssetError("Invalid asset bounds")
            if hi.x <= lo.x or hi.y <= lo.y:
                raise AssetError("Asset must have nonzero XY extent")
            if abs(hi.z - lo.z) > 1e-7:
                raise AssetError("Nonplanar asset is not supported")
            stem = "ARCHAI_ASSET_" + hashlib.sha256(repr(key).encode()).hexdigest()[:20]
            name = stem
            suffix = 1
            while name in self.doc.blocks:
                name = f"{stem}_{suffix}"
                suffix += 1
            block = self.doc.blocks.new(name, base_point=lo)
            # XREF loader imports dependent blocks, layers and styles with
            # conflict-safe names rather than silently reusing foreign resources.
            loader = xref.Loader(source, self.doc, conflict_policy=xref.ConflictPolicy.NUM_PREFIX)
            loader.load_modelspace(target_layout=block)
            loader.execute()
            if not len(block):
                raise AssetError("Import produced an empty block")
            imported = bbox.extents(block)
            if not imported.has_data or not imported.extmin.isclose(lo) or not imported.extmax.isclose(hi):
                raise AssetError("Imported bounds differ from source")
            result = (name, factor, hi.x-lo.x, hi.y-lo.y, entry)
            self._cache[key] = result
            return result
        except AssetError:
            raise
        except Exception as exc:
            raise AssetError(f"Cannot import {asset_id}: {exc}") from exc

    def insert(self, asset_id, position, *, rotation=0, scale=1,
               unitless_feet_per_unit=None):
        """Insert into modelspace; return reference, actual bounds and metadata."""
        point = Vec3(position)
        rotation = float(rotation)
        scale = _positive(scale)
        if not all(math.isfinite(v) for v in (*point, rotation)):
            raise AssetError("Position and rotation must be finite")
        name, factor, width, height, entry = self._load(asset_id, unitless_feet_per_unit)
        factor *= scale
        ref = self.doc.modelspace().add_blockref(
            name, point, dxfattribs=dict(xscale=factor, yscale=factor,
                                        zscale=factor, rotation=rotation))
        try:
            bounds = bbox.extents([ref])
            if not bounds.has_data:
                raise AssetError("Inserted asset has no measurable bounds")
            return dict(reference=ref, asset_id=asset_id,
                        bounds_ft=(tuple(bounds.extmin), tuple(bounds.extmax)),
                        size_ft=(width*factor, height*factor),
                        orientation=entry.get("orientation"),
                        license_status=entry.get("license_status", "unverified"),
                        redistribution_approved=False)
        except Exception:
            self.doc.modelspace().delete_entity(ref)
            raise
