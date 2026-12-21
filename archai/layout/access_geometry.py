"""Conceptual access checks in feet; no swept turning or vertical certification."""
from .opening_geometry import intersection, cut_openings
from .entrance_placement import place_entrance
from .staircase import plan_stair

def rect(room):
    x,z=room["x"],room["z"]
    return x,z,x+room["width"],z+room["length"]

def parking_access(room, rooms, walls, openings, vehicles, road_side, pw, pl):
    # Side-by-side vehicles, straight independent entry and reverse exit.
    width=sum(v["width"] for v in vehicles)
    depth=max(v["length"] for v in vehicles)
    vertical=road_side in ("east","west")
    across,along=(room["length"],room["width"]) if vertical else (room["width"],room["length"])
    report=dict(room_id=room["id"],status="review",required_gate_width_ft=width,
                required_depth_ft=depth,turning_verified=False,gate_realized=False)
    if across<width or along<depth:
        return dict(report,reason="Side-by-side straight parking arrangement does not fit")
    try:
        gate=place_entrance(rooms,walls,room["id"],road_side,pw,pl,
                            width_ft=width,existing_openings=openings)
        gate["id"]="proposed_vehicle_gate_"+room["id"]
        # place_entrance validates with main_entrance ID internally; existing
        # entrance must be renamed in the temporary diagnostic input.
    except ValueError as exc:
        return dict(report,reason=str(exc))
    cut=cut_openings(walls,list(openings)+[gate])["openings"][-1]
    x,z,X,Z=cut["bounds"]; a,b,A,B=rect(room)
    lane={"south":(x,0,X,b+depth),"north":(x,B-depth,X,pl),
          "west":(0,z,a+depth,Z),"east":(A-depth,z,pw,Z)}[road_side]
    return dict(report,status="straight_approach_screened",proposed_gate=gate,
                approach_bounds=lane,reason="Hypothetical straight access only; road turning and gate construction unverified")

def stair_access(room, stair, doors):
    geometry=plan_stair(**stair)
    x,z,X,Z=geometry["bounds"]
    w,l=X-x,Z-z
    landing=stair["landing_ft"]
    # Reserve full-width floor landing strips at both ends of the bounding
    # rectangle, conservatively including L/U stairs. No upper-floor model.
    a,b,A,B=rect(room)
    proposals=[]
    for rotation in (0,90):
        W,L=(w+2*landing,l) if rotation==0 else (l,w+2*landing)
        if W>A-a or L>B-b: continue
        for u in (a,A-W):
            for v in (b,B-L):
                footprint=(u,v,u+W,v+L)
                lower=(u,v,u+landing,v+L) if rotation==0 else (u,v,u+W,v+landing)
                for d in doors:
                    p=d["bounds"]
                    # Door must meet the reserved lower landing on room edge.
                    if rotation==0:
                        touch=abs(p[2]-u)<1e-7 and min(p[3],lower[3])-max(p[1],lower[1])>=stair["width_ft"]-1e-7
                    else:
                        touch=abs(p[3]-v)<1e-7 and min(p[2],lower[2])-max(p[0],lower[0])>=stair["width_ft"]-1e-7
                    if touch:
                        proposals.append(dict(reserved_bounds=footprint,lower_landing=lower,rotation=rotation,door_id=d["id"]))
    return dict(room_id=room["id"],status="landing_access_screened" if proposals else "review",
                proposals=proposals[:4],headroom_verified=False,upper_floor_access_verified=False,
                limitation="Conservative bounding reservation; only lower landing contact checked, not door swing or vertical clearance.")
