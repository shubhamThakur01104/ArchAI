"""Advisory climate and hazard review; never infer site conditions from city names."""
from datetime import date

REVIEW_RULES = {
    'heavy_rain': ('Review roof drainage, flashing, rainwater outlets and window protection.',),
    'heavy_snow': ('Review snow loads, drifting, roof drainage and falling snow exposure.',),
    'high_heat': ('Review solar exposure, shading, glazing and thermal performance.',),
    'cold_climate': ('Review insulation, thermal bridges, condensation and solar access.',),
    'coastal_exposure': ('Review corrosion resistance, fixings and salt exposure.',),
    'high_wind': ('Review wind loads, roof uplift and facade attachment.',),
    'earthquake': ('Review nonstructural facade anchorage and movement compatibility.',),
    'landslide': ('Obtain slope stability and geotechnical review before site design.',),
    'flood': ('Review verified flood levels, plinth and drainage strategy.',),
    'cyclone': ('Review wind-driven rain, glazing, roof uplift and component fixings.',),
}


def review_elevation_climate(location, *, evidence=None, roof=None, components=()):
    """Evidence records: status identified/not_identified/unknown, source, assessment_date.

    Evidence is supplied by the caller, not independently verified. No automatic
    pitch, material, member size or structural safety decisions.
    """
    if not isinstance(location,str) or not location.strip():
        raise ValueError('Project location required')
    evidence={} if evidence is None else evidence
    if set(evidence)-set(REVIEW_RULES):
        raise ValueError('Unknown climate or hazard category')
    if len(components)>50:
        raise ValueError('Component review budget exceeded')
    if roof is not None and roof['kind'] not in ('flat','shed','gable','hip'):
        raise ValueError('Unsupported roof kind')
    kinds=sorted({c['kind'] for c in components})
    findings=[]; missing=[]; identified=[]
    for key,rules in REVIEW_RULES.items():
        record=evidence.get(key,{})
        status=record.get('status','unknown')
        if status not in ('identified','not_identified','unknown'):
            raise ValueError('Invalid evidence status')
        source=record.get('source')
        assessed=record.get('assessment_date')
        if status!='unknown':
            if not isinstance(source,str) or not source.strip():
                raise ValueError('Evidence source required')
            if not isinstance(assessed,str):
                raise ValueError('Evidence assessment date required')
            parsed=date.fromisoformat(assessed)
            if parsed.isoformat()!=assessed:
                raise ValueError('Expected ISO assessment date')
        actions=[]
        if status=='unknown':
            missing.append(key)
            actions.append('Obtain site-specific evidence before design decisions.')
        elif status=='identified':
            identified.append(key)
            actions.extend(rules)
            if roof is not None and key in ('heavy_rain','heavy_snow','high_wind','cyclone'):
                actions.append('Review proposed '+roof['kind']+' roof with qualified designer.')
            if kinds and key in ('high_wind','cyclone','earthquake','coastal_exposure'):
                actions.append('Review attachment and durability of proposed facade components.')
        findings.append(dict(category=key,status=status,source=source,
                             assessment_date=assessed,actions=actions))
    return dict(location=location.strip(),findings=findings,missing_evidence=missing,
                identified_conditions=identified,component_kinds=kinds,
                roof_kind=roof['kind'] if roof is not None else None,
                status='evidence_required' if missing else 'designer_review_required',
                evidence_independently_verified=False,climate_suitability_verified=False,
                construction_approval=False,requires_review=True,
                limitations=['No live weather, hazard map or building code lookup',
                             'Assessment date format checked, not freshness or accuracy',
                             'No solar simulation, thermal analysis or engineering sizing'])
