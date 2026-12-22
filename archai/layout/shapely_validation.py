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
                   original_walls=None, exterior_thickness=0.75, interior_thickness=0.375):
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
        checks["wall_material_and_partitions"] = "unknown"
        checks["opening_target_alignment"] = "unknown"
        checks["opening_material_conservation"] = "unknown"
        if original_walls is not None and "openings" in walls_data:
            start = len(issues)
            source = collect(original_walls["walls"], "source_wall", wall_shape)
            pairs(source, "source_wall")
            if not source:
                issue("missing_source_wall_material")
            # Independently reconstruct the intended uncut material from
            # clear room rectangles and square-corner exterior offsets.
            # Do not reuse the wall generator's compressed cell algorithm.
            wall_start = start
            try:
                ext = float(exterior_thickness)
                gap = float(interior_thickness)
                if not all(isfinite(v) and v > 0 for v in (ext, gap)):
                    raise ValueError("Invalid expected wall thickness")
                clear = unary_union(list(rs.values()))
                shells = unary_union([box(x-ext, z-ext, X+ext, Z+ext)
                                      for x, z, X, Z in
                                      (shape.bounds for shape in rs.values())])
                expected_partitions = {}
                items = list(rs.items())
                for i, (aid, a) in enumerate(items):
                    for bid, b in items[i+1:]:
                        for first, second in ((a, b), (b, a)):
                            x, z, X, Z = first.bounds
                            u, v, U, V = second.bounds
                            lo, hi = max(z, v), min(Z, V)
                            if hi-lo > LINEAR_EPS and abs(u-X-gap) < LINEAR_EPS:
                                expected_partitions[frozenset((aid, bid))] = box(X, lo, u, hi)
                            lo, hi = max(x, u), min(X, U)
                            if hi-lo > LINEAR_EPS and abs(v-Z-gap) < LINEAR_EPS:
                                expected_partitions[frozenset((aid, bid))] = box(lo, Z, hi, v)
                interior = unary_union(list(expected_partitions.values())).difference(clear)
                expected_material = shells.union(interior).difference(clear)
                actual_material = unary_union(list(source.values()))
                if expected_material.difference(actual_material).area > AREA_EPS:
                    issue("missing_expected_wall_material")
                if actual_material.difference(expected_material).area > AREA_EPS:
                    issue("excess_wall_material")
                actual_interior = unary_union([source[w["id"]] for w in original_walls["walls"]
                    if w.get("kind") == "interior" and w["id"] in source])
                if interior.symmetric_difference(actual_interior).area > AREA_EPS:
                    issue("interior_wall_classification_mismatch")
                actual_pairs = set()
                for p in original_walls.get("partitions", []):
                    owners = frozenset(p["room_ids"])
                    if owners in actual_pairs or owners not in expected_partitions:
                        issue("unexpected_or_duplicate_partition", p["id"])
                    elif expected_partitions[owners].symmetric_difference(
                            _rectangle(p["bounds"])).area > AREA_EPS:
                        issue("partition_geometry_mismatch", p["id"])
                    if abs(float(p["thickness_ft"])-gap) > LINEAR_EPS or not isfinite(float(p["thickness_ft"])):
                        issue("partition_thickness_mismatch", p["id"])
                    actual_pairs.add(owners)
                for owners in expected_partitions.keys() - actual_pairs:
                    issue("missing_shared_partition", *sorted(owners))
                for w in original_walls["walls"]:
                    kind = w.get("kind")
                    thickness = float(w["thickness_ft"])
                    if kind not in ("interior", "exterior") or not isfinite(thickness) or abs(
                            thickness - (gap if kind == "interior" else ext)) > LINEAR_EPS:
                        issue("wall_thickness_metadata_mismatch", w["id"])
            except (ValueError, TypeError, KeyError, OverflowError, GEOSException) as exc:
                issue("wall_expectation_error", str(exc))
            checks["wall_material_and_partitions"] = (
                "fail" if len(issues) > wall_start else
                "pass" if checks["room_wall_geometry"] == "pass" and source else "unknown")
            # Validate realized opening metadata against original targets,
            # independently of the cut_openings implementation.
            opening_start = len(issues)
            targets = {w["id"]: w for w in original_walls["walls"]}
            targets.update({p["id"]: p for p in original_walls.get("partitions", [])})
            for record in walls_data["openings"]:
                oid = record["id"]
                if oid not in openings:
                    continue
                try:
                    target = targets[record["wall_id"]]
                    x, z, X, Z = map(float, target["bounds"])
                    t = float(target["thickness_ft"])
                    width = float(record["width_ft"])
                    offset = float(record["offset_ft"])
                    realized_t = float(record["wall_thickness"])
                    rotation = float(record["rotation"])
                    origin = tuple(map(float, record["origin"]))
                    if (record["kind"] not in ("door", "window") or len(origin) != 2
                            or not all(isfinite(v) for v in
                                (t, width, offset, realized_t, rotation, *origin))
                            or min(t, width) <= 0):
                        raise ValueError("Invalid opening metadata")
                    vertical = abs(X-x-t) < LINEAR_EPS
                    horizontal = abs(Z-z-t) < LINEAR_EPS
                    if vertical == horizontal:
                        raise ValueError("Ambiguous opening target")
                    length = Z-z if vertical else X-x
                    if offset <= LINEAR_EPS or offset+width >= length-LINEAR_EPS:
                        issue("opening_end_material_missing", oid)
                    expected = (box(x, z+offset, X, z+offset+width) if vertical
                                else box(x+offset, z, x+offset+width, Z))
                    expected_origin = (X, z+offset) if vertical else (x+offset, z)
                    if expected.symmetric_difference(openings[oid]).area > AREA_EPS:
                        issue("opening_target_geometry_mismatch", oid)
                    if abs(realized_t-t) > LINEAR_EPS:
                        issue("opening_thickness_mismatch", oid)
                    if abs(rotation-(90 if vertical else 0)) > LINEAR_EPS or any(
                            abs(a-b) > LINEAR_EPS for a,b in zip(origin, expected_origin)):
                        issue("opening_symbol_alignment_mismatch", oid)
                    owners = set(target["room_ids"])
                    compatible = unary_union([source[w["id"]]
                        for w in original_walls["walls"] if w["id"] in source
                        and w["kind"] == target.get("kind", "interior")
                        and owners.issubset(w["room_ids"])])
                    if openings[oid].difference(compatible).area > AREA_EPS:
                        issue("opening_crosses_unrelated_material", oid)
                    if plot_geometry is not None and not plot_geometry.contains_footprint(
                            list(openings[oid].exterior.coords)):
                        issue("opening_outside_survey_setbacks", oid)
                except (ValueError, TypeError, KeyError, OverflowError, GEOSException):
                    issue("invalid_opening_target_or_metadata", oid)
            checks["opening_target_alignment"] = (
                "fail" if len(issues) > opening_start else
                "pass" if checks["opening_clearance"] == "pass" else "unknown")
            if plot_geometry is not None and any(i["code"] == "opening_outside_survey_setbacks" for i in issues):
                checks["survey_containment"] = "fail"
            start = len(issues)
            before = unary_union(list(source.values()))
            after = unary_union(list(ws.values()))
            cuts = unary_union(list(openings.values()))
            if cuts.difference(before).area > AREA_EPS:
                issue("opening_outside_original_material")
            if before.difference(cuts).symmetric_difference(after).area > AREA_EPS:
                issue("wall_material_conservation_mismatch")
            checks["opening_material_conservation"] = ("fail" if len(issues) > start
                else "pass" if checks["opening_clearance"] == "pass" and checks["wall_material_and_partitions"] == "pass" else "unknown")
    except (ValueError, TypeError, KeyError, OverflowError, GEOSException) as exc:
        issue("audit_input_or_geometry_error", str(exc))
    return {"status": "fail" if issues else "unknown" if not checks or
            "unknown" in checks.values() else "pass", "checks": checks,
            "issues": issues, "advisory": True, "construction_approval": False}
