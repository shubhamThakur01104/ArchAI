"""Advisory checks on reserved furniture footprints, not construction approval."""
from math import isfinite
from shapely.geometry import box
from archai.layout.door_collision import swing_bounds

EPS = 1e-7


def _box(bounds):
    x,z,X,Z = map(float, bounds)
    if not all(map(isfinite, (x,z,X,Z))) or X <= x or Z <= z:
        raise ValueError("Invalid footprint")
    return box(x,z,X,Z)


def audit_furniture(rooms, walls_data, placed, *, clearance_ft=.5):
    """Check realized reservations; preserve existing conservative door policy.

    Clearance is the existing packing policy, not a regulatory minimum.
    Euclidean separation is reported independently of the grid search.
    """
    clearance_ft = float(clearance_ft)
    if not isfinite(clearance_ft) or clearance_ft < 0:
        raise ValueError("Invalid clearance")
    issues = []
    def issue(code, *ids):
        issues.append(dict(code=code, ids=list(ids)))
    room_shapes = {r["id"]: _box((r["x"],r["z"],r["x"]+r["width"],
                                  r["z"]+r["length"])) for r in rooms}
    walls = [(w["id"], _box(w["bounds"])) for w in walls_data["walls"]]
    doors = []
    for o in walls_data.get("openings", []):
        if o["kind"] != "door":
            continue
        x,z,X,Z = o["bounds"]
        d = float(o["width_ft"])
        approach = ((x-d,z-clearance_ft,X+d,Z+clearance_ft)
                    if o["rotation"] == 90 else
                    (x-clearance_ft,z-d,X+clearance_ft,Z+d))
        doors.append((o["id"], _box(approach),
                      [_box((a-clearance_ft,b-clearance_ft,A+clearance_ft,B+clearance_ft))
                       for a,b,A,B in swing_bounds(o)]))
    seen = set()
    previous = []
    for f in placed:
        fid = f["id"]
        if fid in seen:
            issue("duplicate_furniture_id", fid)
            continue
        seen.add(fid)
        shape = _box(f["bounds"])
        room = room_shapes.get(f["room_id"])
        if room is None or not room.buffer(EPS).covers(shape):
            issue("furniture_outside_room", fid)
        elif shape.distance(room.boundary)+EPS < clearance_ft:
            issue("furniture_wall_clearance", fid)
        s = f["symbol"]
        x,z = map(float,s["origin"])
        w,l = float(s["width"]),float(s["length"])
        rot = s["rotation"]
        if rot not in (0,90) or not all(isfinite(v) for v in (x,z,w,l)) or min(w,l)<=0:
            issue("invalid_furniture_symbol", fid)
        else:
            expected = _box((x,z,x+w,z+l) if rot == 0 else (x-l,z,x,z+w))
            if shape.symmetric_difference(expected).area > EPS:
                issue("furniture_symbol_footprint_mismatch", fid)
        for wid, wall in walls:
            if shape.intersection(wall).area > EPS:
                issue("furniture_wall_overlap", fid,wid)
        for oid, approach, swings in doors:
            if shape.intersection(approach).area > EPS:
                issue("furniture_door_approach_overlap", fid,oid)
            if any(shape.intersection(swing).area > EPS for swing in swings):
                issue("furniture_potential_door_swing_overlap", fid,oid)
        for other_id, other in previous:
            if shape.intersection(other).area > EPS:
                issue("furniture_overlap", fid,other_id)
            elif shape.distance(other)+EPS < clearance_ft:
                issue("furniture_pair_clearance", fid,other_id)
        previous.append((fid,shape))
    return dict(status="fail" if issues else "pass" if previous else "unknown",
                issues=issues, checked_count=len(previous), clearance_ft=clearance_ft,
                advisory=True, continuous_circulation_verified=False,
                construction_approval=False)
