"""Advisory audit of realized plan geometry in feet.

Does not regenerate walls, move rooms, or certify construction compliance.
Supply original wall data to independently check opening material conservation.
"""
from math import isfinite
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.errors import GEOSException

AREA_EPS = 1e-7
LINEAR_EPS = 1e-7


def _rectangle(bounds):
    x, z, X, Z = map(float, bounds)
    if not all(map(isfinite, (x, z, X, Z))) or not (x < X and z < Z):
        raise ValueError("Invalid rectangle bounds")
    return box(x, z, X, Z)


def audit_geometry(rooms, walls_data, *, allowed_bounds, plot_geometry=None,
                   original_walls=None):
    """Return advisory checks on actual wall cells and realized openings.

    Shared edges are allowed; positive-area intersections above AREA_EPS
    are reported. Missing original wall evidence is explicitly unknown.
    """
    issues = []
    checks = {}
    def issue(code, *ids):
        issues.append({"code": code, "ids": list(ids)})

    def collect(records, kind, shape_fn):
        shapes = {}
        for record in records:
            rid = record.get("id")
            if not isinstance(rid, str) or not rid or rid in shapes:
                issue("invalid_or_duplicate_" + kind + "_id", str(rid))
                continue
            try:
                shape = shape_fn(record)
                if shape.is_empty or not shape.is_valid or shape.area <= 0:
                    raise ValueError("Invalid polygon")
                shapes[rid] = shape
            except (ValueError, TypeError, KeyError, OverflowError, GEOSException):
                issue("invalid_" + kind + "_geometry", rid)
        return shapes

    def room_shape(r):
        x, z, w, l = (float(r[k]) for k in ("x", "z", "width", "length"))
        return _rectangle((x, z, x+w, z+l))

    def wall_shape(r):
        points = [(float(x), float(z)) for x, z in r["polygon"]]
        if not all(isfinite(v) for p in points for v in p):
            raise ValueError("Nonfinite polygon")
        shape = Polygon(points)
        if not shape.is_valid:
            raise ValueError("Invalid polygon")
        if shape.symmetric_difference(_rectangle(r["bounds"])).area > AREA_EPS:
            issue("wall_polygon_bounds_mismatch", r["id"])
        return shape

    def pairs(shapes, kind):
        items = list(shapes.items())
        for i, (aid, a) in enumerate(items):
            for bid, b in items[i+1:]:
                if a.equals(b):
                    issue("duplicate_" + kind + "_geometry", aid, bid)
                elif a.intersection(b).area > AREA_EPS:
                    issue(kind + "_overlap", aid, bid)

    try:
        envelope = _rectangle(allowed_bounds).buffer(LINEAR_EPS, join_style=2)
        rs = collect(rooms, "room", room_shape)
        ws = collect(walls_data["walls"], "wall", wall_shape)
        if not rs:
            issue("missing_rooms")
        if not ws:
            issue("missing_wall_material")
        pairs(rs, "room")
        pairs(ws, "wall")
        for rid, room in rs.items():
            for wid, wall in ws.items():
                if room.intersection(wall).area > AREA_EPS:
                    issue("wall_room_encroachment", wid, rid)
        for kind, shapes in (("room", rs), ("wall", ws)):
            for rid, shape in shapes.items():
                if not envelope.covers(shape):
                    issue(kind + "_outside_envelope", rid)
                if plot_geometry is not None and not plot_geometry.contains_footprint(
                        list(shape.exterior.coords)):
                    issue(kind + "_outside_survey_setbacks", rid)
        checks["room_wall_geometry"] = "fail" if issues else "pass"
        checks["survey_containment"] = ("unknown" if plot_geometry is None else
            "fail" if any(i["code"].endswith("_outside_survey_setbacks") for i in issues)
            else "pass" if checks["room_wall_geometry"] == "pass" else "unknown")
        start = len(issues)
        openings = collect(walls_data.get("openings", []), "opening",
                           lambda r: _rectangle(r["bounds"]))
        pairs(openings, "opening")
        for oid, opening in openings.items():
            if not envelope.covers(opening):
                issue("opening_outside_envelope", oid)
            for wid, wall in ws.items():
                if opening.intersection(wall).area > AREA_EPS:
                    issue("opening_not_clear", oid, wid)
        checks["opening_clearance"] = ("fail" if len(issues) > start else
            "pass" if "openings" in walls_data and checks["room_wall_geometry"] == "pass"
            else "unknown")
        checks["opening_material_conservation"] = "unknown"
        if original_walls is not None and "openings" in walls_data:
            start = len(issues)
            source = collect(original_walls["walls"], "source_wall", wall_shape)
            pairs(source, "source_wall")
            if not source:
                issue("missing_source_wall_material")
            before = unary_union(list(source.values()))
            after = unary_union(list(ws.values()))
            cuts = unary_union(list(openings.values()))
            if cuts.difference(before).area > AREA_EPS:
                issue("opening_outside_original_material")
            if before.difference(cuts).symmetric_difference(after).area > AREA_EPS:
                issue("wall_material_conservation_mismatch")
            checks["opening_material_conservation"] = ("fail" if len(issues) > start
                else "pass" if checks["opening_clearance"] == "pass" else "unknown")
    except (ValueError, TypeError, KeyError, OverflowError, GEOSException) as exc:
        issue("audit_input_or_geometry_error", str(exc))
    return {"status": "fail" if issues else "unknown" if not checks or
            "unknown" in checks.values() else "pass", "checks": checks,
            "issues": issues, "advisory": True, "construction_approval": False}
