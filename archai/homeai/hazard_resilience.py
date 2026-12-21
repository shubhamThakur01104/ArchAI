"""Multi-hazard pre-design screening. Never certifies structural safety.

Hazard levels must come from verified site-specific assessments; no inferred
hazard zones, structural member sizing or universal engineering thresholds.
"""
from copy import deepcopy

DEFAULT_HAZARDS={
    "earthquake": ["seismic_hazard_assessment","geotechnical_review","structural_seismic_design","nonstructural_restraint_review"],
    "flood": ["site_flood_level_assessment","drainage_review","safe_access_review","utilities_and_floor_level_review"],
    "cyclone": ["design_wind_assessment","structural_wind_design","roof_and_opening_connection_review"],
    "landslide": ["slope_stability_assessment","geotechnical_review","site_drainage_review"],
    "extreme_heat": ["thermal_risk_review","passive_cooling_review","safe_ventilation_review"],
    "wildfire": ["site_fire_exposure_review","material_and_access_review"],
    "tsunami": ["coastal_inundation_assessment","evacuation_review","site_suitability_review"],
}
LEVELS={"low","moderate","high","very_high","unknown"}


def assess_hazards(site_assessments, *, review_evidence=None, additional_hazards=None):
    """Screen every baseline hazard and optional additional hazard categories.

    Site assessments map hazard to level, source and site_reference.
    Review evidence maps hazard to review name to status/source.
    Missing or unverified evidence cannot clear a hazard review gate.
    """
    profiles=deepcopy(DEFAULT_HAZARDS)
    for key,items in (additional_hazards or {}).items():
        if not isinstance(items,(list,tuple)) or not items or any(not isinstance(i,str) or not i.strip() for i in items):
            raise ValueError("Invalid hazard review list")
        profiles[key]=list(dict.fromkeys(profiles.get(key,[])+list(items)))
    if set(site_assessments)-set(profiles): raise ValueError("Unregistered hazard")
    evidence=review_evidence or {}; results=[]
    for hazard,required in profiles.items():
        assessment=site_assessments.get(hazard,{})
        level=assessment.get("level","unknown")
        if level not in LEVELS: raise ValueError("Invalid hazard level")
        known=level!="unknown" and bool(assessment.get("source")) and bool(assessment.get("site_reference"))
        reviews=[]
        if known and level!="low":
            for name in required:
                item=evidence.get(hazard,{}).get(name,{})
                complete=item.get("status")=="reviewed" and bool(item.get("source"))
                reviews.append(dict(review=name,evidence_recorded=complete))
        results.append(dict(hazard=hazard,level=level if known else "unknown",
            assessment_recorded=known,reviews=reviews,
            requires_review=not known or any(not r["evidence_recorded"] for r in reviews)))
    return dict(hazards=results,requires_review=any(r["requires_review"] for r in results),
        structural_safety_verified=False,construction_approval=False,
        limitations=["Evidence presence is not verification of its correctness.",
                     "Low hazard does not waive applicable engineering or legal requirements.",
                     "No structural analysis, flood modelling or site hazard lookup."])
