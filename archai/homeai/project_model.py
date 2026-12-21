"""Shared conceptual project snapshot; no inferred site or regulatory data."""
from copy import deepcopy
from math import isfinite

def prepare_project(project):
    """Normalize common fields into domain keyword arguments.

    Canonical room_schedule is pre-design; placed_rooms is candidate geometry.
    Explicit conflicting domain overrides are rejected, not silently replaced.
    Legacy domain-only inputs remain supported.
    """
    if not isinstance(project,dict): raise ValueError("Project must be an object")
    p=deepcopy(project)
    def put(domain,key,value):
        target=p.setdefault(domain,{})
        if not isinstance(target,dict): raise ValueError("Invalid domain inputs")
        if key in target and target[key]!=value: raise ValueError("Conflicting "+domain+"."+key)
        target[key]=deepcopy(value)
    for field in ("room_schedule","placed_rooms"):
        if field not in p: continue
        rooms=p[field]
        if not isinstance(rooms,list) or any(not isinstance(r,dict) or not isinstance(r.get("id"),str) or not r["id"] for r in rooms):
            raise ValueError("Invalid room list")
        if len({r["id"] for r in rooms})!=len(rooms): raise ValueError("Duplicate room IDs")
        if field=="placed_rooms":
            for r in rooms:
                for k in ("x","z","width","length"):
                    v=r.get(k)
                    if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or (k in ("width","length") and v<=0):
                        raise ValueError("Invalid placed room geometry")
    if "room_schedule" in p: put("client","rooms",p["room_schedule"])
    if "client_context" in p: put("client","context",p["client_context"])
    if "placed_rooms" in p:
        for domain in ("architecture","rules","ventilation","daylight","vastu","layout_score"):
            put(domain,"rooms",p["placed_rooms"])
    if "connections" in p:
        for domain in ("architecture","rules"): put(domain,"connections",p["connections"])
    if "entry_room_id" in p: put("architecture","entry",p["entry_room_id"])
    if "bathroom_owners" in p: put("architecture","owners",p["bathroom_owners"])
    if "openings" in p:
        put("ventilation","openings",p["openings"])
        windows=[o for o in p["openings"] if o.get("kind")=="window"]
        for domain in ("daylight","climate"): put(domain,"windows",windows)
    if "blocked_sides" in p:
        for domain in ("ventilation","climate"): put(domain,"blocked_sides",p["blocked_sides"])
    if "plot" in p and "north_angle_deg" in p["plot"]:
        for domain in ("daylight","climate","vastu","layout_score"): put(domain,"north_angle_deg",p["plot"]["north_angle_deg"])
    location=p.get("location",{})
    if not isinstance(location,dict): raise ValueError("Invalid location")
    for key,limit in (("latitude_deg",90),("longitude_deg",180)):
        if key in location:
            v=location[key]
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or abs(v)>limit: raise ValueError("Invalid "+key)
    if "latitude_deg" in location: put("daylight","latitude_deg",location["latitude_deg"])
    if "jurisdiction" in location: put("rules","jurisdiction",location["jurisdiction"])
    return p
