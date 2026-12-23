"""Traditional directional preferences, not scientific or statutory criteria."""
from math import atan2,degrees,isfinite

DEFAULTS={"master_bedroom":("SW",),"kitchen":("SE","NW"),"puja":("NE",),
          "puja_room":("NE",),"living_room":("N","E","NE"),"guest_bedroom":("NW",),
          "bathroom":("W","NW"),"toilet":("W","NW")}
ALIASES={"pooja":"puja","pooja_room":"puja_room","living":"living_room",
         "kids_bedroom":"children_bedroom","child_bedroom":"children_bedroom",
         "childrens_bedroom":"children_bedroom","stair":"staircase"}
SECTORS=("N","NE","E","SE","S","SW","W","NW")


def assess_vastu(rooms,bounds,*,mode="off",north_angle_deg=90,rules=None):
    if mode not in ("off","preferred","strict"): raise ValueError("Invalid Vastu mode")
    if mode=="off": return dict(mode=mode,score=None,violations=[],checks=[],accepted=True,assessment_performed=False,unassessed_room_ids=[r["id"] for r in rooms])
    north=float(north_angle_deg)
    if not isfinite(north): raise ValueError("Invalid north angle")
    x,z,X,Z=map(float,bounds)
    if not all(map(isfinite,(x,z,X,Z))) or x>=X or z>=Z: raise ValueError("Invalid site bounds")
    rules=DEFAULTS if rules is None else rules
    if not isinstance(rules,dict) or any(not isinstance(v,(tuple,list)) or not v or set(v)-set(SECTORS) for v in rules.values()):
        raise ValueError("Invalid directional rules")
    checks=[]
    for r in rooms:
        if not isinstance(r.get("type"),str) or not r["type"].strip():
            raise ValueError("Room type required for Vastu assessment")
        if any(isinstance(r.get(k),bool) or not isinstance(r.get(k),(int,float)) or not isfinite(r[k]) for k in ("x","z","width","length")) or min(r["width"],r["length"])<=0:
            raise ValueError("Placed room geometry required for Vastu assessment")
        t=r["type"].lower().replace(" ","_")
        canonical=ALIASES.get(t,t)
        preferred=rules.get(t,rules.get(canonical))
        if preferred is None: continue
        dx=float(r["x"])+float(r["width"])/2-(x+X)/2
        dz=float(r["z"])+float(r["length"])/2-(z+Z)/2
        sector="CENTER" if abs(dx)+abs(dz)<1e-8 else SECTORS[int(((north-degrees(atan2(dz,dx)))%360+22.5)//45)%8]
        checks.append(dict(room_id=r["id"],sector=sector,preferred=list(preferred),matched=sector in preferred))
    violations=[c["room_id"] for c in checks if not c["matched"]]
    return dict(mode=mode,assessment_performed=bool(checks),score=(len(checks)-len(violations))/len(checks) if checks else None,
                violations=violations,checks=checks,unassessed_room_ids=[r["id"] for r in rooms if r["id"] not in {c["room_id"] for c in checks}],accepted=mode!="strict" or not violations,
                basis="Traditional preferences; room centers relative to site bounding-box center")
