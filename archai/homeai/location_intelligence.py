"""Location-specific evidence ingestion; no implicit hazard or legal defaults."""
from math import isfinite
from datetime import date
from copy import deepcopy

HAZARDS=("earthquake","flood","cyclone","landslide","extreme_heat","wildfire","tsunami")
DOMAINS=HAZARDS+("climate","seasonal_weather","terrain","jurisdiction","building_rules")

def assess_location(location, evidence=(), *, providers=(), as_of=None):
    """Collect location-bound records from explicit provider callbacks.

    Provider callbacks receive a copy of location and return evidence records.
    Records require domain, site_reference, source, observed_on, valid_until,
    scope (regional/site), and value. Provenance is recorded, not authenticated.
    """
    ref=location.get("site_reference")
    if not isinstance(ref,str) or not ref.strip(): raise ValueError("Missing site reference")
    for key,limit in (("latitude_deg",90),("longitude_deg",180)):
        v=location.get(key)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or abs(v)>limit:
            raise ValueError("Invalid "+key)
    today=date.fromisoformat(as_of) if as_of else date.today()
    records=list(deepcopy(list(evidence))); errors=[]
    for provider in providers:
        try: records.extend(list(provider(deepcopy(location))))
        except Exception as exc: errors.append(type(exc).__name__)
    accepted={k:[] for k in DOMAINS}; rejected=[]
    for record in records:
        try:
            domain=record["domain"]
            if domain not in accepted or record["site_reference"]!=ref: raise ValueError("Wrong domain or site")
            if not isinstance(record["source"],str) or not record["source"].strip(): raise ValueError("Missing source")
            if record["scope"] not in ("regional","site"): raise ValueError("Invalid scope")
            start=date.fromisoformat(record["observed_on"]); end=date.fromisoformat(record["valid_until"])
            if not start<=today<=end: raise ValueError("Expired or future evidence")
            if record["value"] is None: raise ValueError("Missing value")
            if domain in HAZARDS and record["value"] not in ("low","moderate","high","very_high","unknown"): raise ValueError("Invalid hazard level")
            accepted[domain].append(deepcopy(record))
        except (KeyError,TypeError,ValueError) as exc:
            rejected.append(dict(domain=record.get("domain") if isinstance(record,dict) else None,reason=str(exc)))
    domains={}; hazard_inputs={}
    for domain,items in accepted.items():
        conflict=bool(items) and any(i["value"]!=items[0]["value"] for i in items)
        status="conflict" if conflict else "recorded" if items else "unknown"
        domains[domain]=dict(status=status,records=items)
        if domain in HAZARDS and status=="recorded":
            item=items[0]
            # Regional evidence cannot clear plot-specific hazard screening.
            if all(i["scope"]=="site" for i in items):
                hazard_inputs[domain]=dict(level=item["value"],source=item["source"],site_reference=ref)
    return dict(site_reference=ref,domains=domains,hazard_inputs=hazard_inputs,
                rejected=rejected,provider_errors=errors,
                requires_review=bool(errors or rejected) or any(d["status"]!="recorded" for d in domains.values()) or len(hazard_inputs)!=len(HAZARDS) or any(v["level"]=="unknown" for v in hazard_inputs.values()),
                evidence_authenticated=False,construction_approval=False)
