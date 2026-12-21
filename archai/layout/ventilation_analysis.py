"""Conceptual opening screening, not airflow simulation or code certification."""
from math import isfinite

SIDES={"north","south","east","west"}


def assess_ventilation(rooms, openings, *, blocked_sides=(), opening_details=None):
    blocked=set(blocked_sides)
    if blocked-SIDES:
        raise ValueError("Unknown blocked facade")
    details=opening_details or {}
    result=[]
    for room in rooms:
        rid=room["id"]
        if room.get("is_outdoor"):
            continue
        windows=[o for o in openings if o.get("kind")=="window" and o.get("room_id")==rid]
        available=[o for o in windows if o.get("side") in SIDES-blocked]
        sides=sorted({o["side"] for o in available})
        openable=0.
        unknown=[]
        for o in available:
            d=details.get(o["id"])
            if d is None:
                unknown.append(o["id"])
                continue
            h,f=float(d["height_ft"]),float(d["openable_fraction"])
            if not isfinite(h) or not isfinite(f) or h<=0 or not 0<=f<=1:
                raise ValueError("Invalid opening height or openable fraction")
            openable+=float(o["width_ft"])*h*f
        kind=str(room.get("type","")).lower()
        exhaust=any(k in kind for k in ("kitchen","bath","toilet"))
        result.append(dict(room_id=rid,available_window_sides=sides,
                           blocked_window_ids=[o["id"] for o in windows if o.get("side") in blocked],
                           known_openable_area_sqft=openable,unknown_opening_ids=unknown,
                           cross_ventilation_potential=len(sides)>=2,
                           exhaust_review_required=exhaust,
                           requires_review=not sides or bool(unknown) or exhaust,
                           airflow_verified=False,daylight_verified=False))
    return dict(rooms=result,requires_review=any(r["requires_review"] for r in result),
                compliance="unverified",site_exposure_assumed=not bool(blocked))
