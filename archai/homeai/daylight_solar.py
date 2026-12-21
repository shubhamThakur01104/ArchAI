"""Conceptual solar exposure screening, not daylight lux or thermal simulation.

Coordinates: x/z horizontal feet; north angle counterclockwise from +x.
Solar samples use local apparent solar time, not civil clock time.
"""
from math import sin,cos,asin,atan2,radians,degrees,isfinite,atan

SIDES={"east":0,"north":90,"west":180,"south":270}


def _finite(v,name):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v):
        raise ValueError(f"Invalid {name}")
    return float(v)


def solar_position(latitude_deg,day_of_year,solar_hour):
    lat=_finite(latitude_deg,"latitude")
    hour=_finite(solar_hour,"solar hour")
    if not -90<lat<90 or type(day_of_year) is not int or not 1<=day_of_year<=366 or not 0<=hour<=24:
        raise ValueError("Invalid solar inputs")
    phi=radians(lat)
    dec=radians(23.44)*sin(radians(360*(284+day_of_year)/365))
    h=radians(15*(hour-12))
    east=-cos(dec)*sin(h)
    north=cos(phi)*sin(dec)-sin(phi)*cos(dec)*cos(h)
    up=sin(phi)*sin(dec)+cos(phi)*cos(dec)*cos(h)
    return dict(altitude_deg=degrees(asin(max(-1,min(1,up)))),
                azimuth_deg=degrees(atan2(east,north))%360)


def assess_daylight(rooms,windows,*,latitude_deg,north_angle_deg=90,
                    days=(80,172,355),solar_hours=(9,12,15),obstructions=None,
                    window_details=None):
    """Screen facade exposure using caller-supplied horizon obstacles.

    obstructions maps window ID to a list of angular sectors with start/end
    compass bearings, distance_ft and height_above_window_ft. An explicit
    empty list means no known obstruction; absent ID means unknown.
    """
    north=_finite(north_angle_deg,"north angle")
    days=list(days); solar_hours=list(solar_hours)
    if not days or not solar_hours: raise ValueError("Provide solar samples")
    samples=[dict(day=d,hour=h,**solar_position(latitude_deg,d,h)) for d in days for h in solar_hours]
    details=window_details or {}; obstacles=obstructions or {}
    rooms=list(rooms); windows=list(windows)
    ids={r["id"] for r in rooms}
    if len(ids)!=len(rooms) or len({w["id"] for w in windows})!=len(windows): raise ValueError("Duplicate IDs")
    output=[]
    for w in windows:
        rid=w["room_id"]; wid=w["id"]
        if rid not in ids or w["side"] not in SIDES: raise ValueError("Invalid window reference")
        bearing=(north-SIDES[w["side"]])%360
        width=_finite(w["width_ft"],"window width")
        if width<=0: raise ValueError("Invalid window width")
        sectors=[]
        for o in obstacles.get(wid,[]):
            a=_finite(o["start_azimuth_deg"],"sector start")%360
            b=_finite(o["end_azimuth_deg"],"sector end")%360
            distance=_finite(o["distance_ft"],"obstacle distance")
            height=_finite(o["height_above_window_ft"],"obstacle height")
            if distance<=0 or a==b: raise ValueError("Invalid obstacle sector")
            sectors.append((a,b,degrees(atan(max(0,height)/distance))))
        visible=0; facing=0; blocked=0
        for s in samples:
            alt,az=s["altitude_deg"],s["azimuth_deg"]
            if alt<=0 or cos(radians(az-bearing))<=1e-9: continue
            facing+=1
            shadow=any((az-a)%360<=(b-a)%360 and alt<=elevation for a,b,elevation in sectors)
            if shadow: blocked+=1
            else: visible+=1
        glazing=None
        if wid in details:
            h=_finite(details[wid]["height_ft"],"window height")
            f=_finite(details[wid]["glazed_fraction"],"glazed fraction")
            if h<=0 or not 0<=f<=1: raise ValueError("Invalid glazing")
            glazing=width*h*f
        output.append(dict(window_id=wid,room_id=rid,bearing_deg=bearing,
                           facing_sun_samples=facing,unblocked_samples=visible if wid in obstacles else None,
                           blocked_samples=blocked if wid in obstacles else None,
                           glazed_area_sqft=glazing,obstruction_known=wid in obstacles))
    room_results=[]
    for r in rooms:
        if r.get("is_outdoor"): continue
        ws=[w for w in output if w["room_id"]==r["id"]]
        area=_finite(r["width"],"room width")*_finite(r["length"],"room length")
        if area<=0 or r["width"]<=0 or r["length"]<=0: raise ValueError("Invalid room area")
        known=bool(ws) and all(w["glazed_area_sqft"] is not None for w in ws)
        room_results.append(dict(room_id=r["id"],window_count=len(ws),
            glazing_to_floor_ratio=sum(w["glazed_area_sqft"] for w in ws)/area if known else None,
            requires_review=not ws or not known or any(not w["obstruction_known"] for w in ws),
            daylight_verified=False))
    return dict(rooms=room_results,windows=output,samples=samples,
                limitations=["Approximate solar declination and sampled direct sun only.",
                             "Diffuse sky light, reflections, glazing transmission, shading devices and heat loads not simulated.",
                             "No regulatory compliance or daylight adequacy certification."])
