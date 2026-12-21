"""Climate-sensitive conceptual planning, not energy or engineering certification.

Climate classification and seasonal weather inputs must be supplied by the caller.
Recommendations are editable advisory data, not mandatory building regulations.
"""
from copy import deepcopy
from math import isfinite, cos, radians

DEFAULT_PROFILES = {
    "hot_dry": ["external_shading", "insulated_roof", "controlled_daytime_openings", "night_purge_review"],
    "warm_humid": ["cross_ventilation", "external_shading", "rain_protected_openings", "moisture_control"],
    "composite": ["seasonal_shading", "insulated_roof", "summer_ventilation", "winter_solar_access"],
    "cold": ["insulated_envelope", "winter_solar_access", "controlled_ventilation", "draft_control"],
    "temperate": ["seasonal_shading", "controlled_ventilation"],
}
SIDE_ANGLES = {"east":0, "north":90, "west":180, "south":270}


def _number(value, name):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value):
        raise ValueError(f"Invalid {name}")
    return float(value)


def assess_climate(climate_zone, *, seasons=(), windows=(), north_angle_deg=90,
                   profiles=None, blocked_sides=()):
    """Return recommendations and seasonal wind-facing opening indicators.

    Wind bearing is compass direction FROM which wind blows.
    Seasonal inputs are optional measured/design data, not inferred weather.
    No wind speed, airflow, temperature or energy prediction is performed.
    """
    profiles=deepcopy(DEFAULT_PROFILES if profiles is None else profiles)
    if climate_zone not in profiles: raise ValueError("Supply a recognized climate zone")
    if any(not isinstance(v,(list,tuple)) or any(not isinstance(x,str) or not x.strip() for x in v) for v in profiles.values()):
        raise ValueError("Invalid climate recommendation profile")
    north=_number(north_angle_deg,"north angle")
    blocked=set(blocked_sides)
    if blocked-set(SIDE_ANGLES): raise ValueError("Invalid blocked side")
    windows=list(windows)
    if len({w["id"] for w in windows})!=len(windows): raise ValueError("Duplicate window ID")
    for w in windows:
        if w["side"] not in SIDE_ANGLES: raise ValueError("Invalid window side")
    recommendations=list(dict.fromkeys(profiles[climate_zone]))
    results=[]; seen=set()
    for s in seasons:
        name=s["name"]
        if not isinstance(name,str) or not name.strip() or name in seen: raise ValueError("Invalid or duplicate season")
        seen.add(name)
        wind=s.get("wind_from_deg")
        wind=None if wind is None else _number(wind,"wind bearing")%360
        humidity=s.get("relative_humidity_pct")
        humidity=None if humidity is None else _number(humidity,"humidity")
        if humidity is not None and not 0<=humidity<=100: raise ValueError("Humidity outside 0-100")
        rain=s.get("rainfall_mm")
        rain=None if rain is None else _number(rain,"rainfall")
        if rain is not None and rain<0: raise ValueError("Negative rainfall")
        temp=s.get("outdoor_temperature_c")
        temp=None if temp is None else _number(temp,"temperature")
        indicators=[]
        for w in windows:
            bearing=(north-SIDE_ANGLES[w["side"]])%360
            exposure=None if wind is None or w["side"] in blocked else cos(radians(wind-bearing))
            indicators.append(dict(window_id=w["id"],room_id=w["room_id"],bearing_deg=bearing,
                blocked=w["side"] in blocked,wind_alignment=exposure,
                wind_facing=None if exposure is None else exposure>0.5))
        results.append(dict(season=name,wind_from_deg=wind,relative_humidity_pct=humidity,
            rainfall_mm=rain,outdoor_temperature_c=temp,windows=indicators,
            missing_inputs=[k for k,v in (("wind",wind),("humidity",humidity),("rainfall",rain),("temperature",temp)) if v is None]))
    return dict(climate_zone=climate_zone,recommendations=recommendations,seasons=results,
        requires_review=not results or any(s["missing_inputs"] for s in results),
        thermal_comfort_verified=False,airflow_verified=False,
        limitations=["Climate zone and seasonal data are caller supplied.",
                     "Wind alignment is geometric only; obstructions, pressure and openable area affect airflow.",
                     "Recommendations require project-specific material, rain, energy and safety review."])
