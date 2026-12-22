"""Location-specific hazard evidence intake; never a hazard map or safety certificate."""
HAZARDS={
    'earthquake':'Seismic parameters, soil class, lateral system and ductility review',
    'landslide':'Geotechnical slope stability, drainage and site suitability review',
    'flood':'Design flood elevation, scour, drainage and access review',
    'cyclone':'Design wind parameters, uplift, anchorage and lateral system review',
    'snow':'Site snow loading, roof geometry and accumulation review',
    'subsidence':'Geotechnical settlement and foundation suitability review',
}


def review_site_hazards(location, evidence=None):
    """Accept externally supplied hazard records; never infer hazard from city name.

    Each record requires status (identified/not_identified/unknown), source,
    and assessment_date. Source metadata is not independently authenticated.
    """
    if not isinstance(location,str) or not location.strip():
        raise ValueError('Project location required')
    evidence={} if evidence is None else evidence
    if set(evidence)-set(HAZARDS):
        raise ValueError('Unknown hazard category')
    findings=[]
    for hazard,action in HAZARDS.items():
        record=evidence.get(hazard,{})
        status=record.get('status','unknown')
        if status not in ('identified','not_identified','unknown'):
            raise ValueError('Invalid hazard status')
        if status!='unknown' and any(not isinstance(record.get(k),str) or not record[k].strip() for k in ('source','assessment_date')):
            raise ValueError('Hazard evidence source and date required')
        findings.append(dict(hazard=hazard,status=status,source=record.get('source'),
                             assessment_date=record.get('assessment_date'),
                             required_review=action))
    return dict(location=location,findings=findings,
                missing_evidence=[f['hazard'] for f in findings if f['status']=='unknown'],
                identified_hazards=[f['hazard'] for f in findings if f['status']=='identified'],
                evidence_independently_verified=False,site_suitability_verified=False,
                requires_engineering_review=True,structural_safety_verified=False,
                construction_approval=False)
