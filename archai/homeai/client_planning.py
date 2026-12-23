"""Pre-design client programme checks; no market rates or automatic room deletion."""
from math import isfinite


def _number(value, name, minimum=0):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not isfinite(value) or value<minimum:
        raise ValueError(f"Invalid {name}")
    return float(value)


def assess_client_program(rooms, context, *, enable_budget=False):
    """Return questions, conflicts and advisory alternatives without mutating inputs.

    Structured context is optional for legacy interviews. Budget amounts are INR,
    rate is INR per gross built-up square foot, and extras exclude base construction.
    """
    questions, conflicts, alternatives = [], [], []
    family=context.get("family")
    if family is not None:
        if not isinstance(family,dict):
            raise ValueError("family must be an object")
        for key in ("adults","children","elderly"):
            if key not in family:
                questions.append(f"Confirm family {key} count")
            elif type(family[key]) is not int or family[key]<0:
                raise ValueError(f"Invalid family {key} count")
        children=family.get("children",0)
        if children>=2 and family.get("child_room_plan") not in ("shared","separate","shared_now_separate_later"):
            questions.append("Should children share a room, have separate rooms, or separate rooms later?")
        if family.get("child_room_plan")=="shared_now_separate_later":
            alternatives.append("Reserve a convertible room or professionally planned future floor; confirm separately.")
        if family.get("elderly",0)>0 and "accessibility" not in context:
            questions.append("Confirm elderly mobility and ground-floor accessibility needs")
    priorities=context.get("room_priorities",{})
    if not isinstance(priorities,dict):
        raise ValueError("room_priorities must be an object")
    ids={r.get("id") for r in rooms}
    for rid,priority in priorities.items():
        if priority not in ("required","preferred","flexible","future"):
            raise ValueError(f"Invalid priority for {rid}")
        if rid not in ids and priority=="required":
            conflicts.append(f"Required room {rid} missing from schedule")
    # Cost estimation is deferred; retain explicit opt-in for future standalone use.
    budget=context.get("budget") if enable_budget else None
    estimate=None
    if isinstance(budget,dict):
        keys=("limit_inr","rate_per_sqft_inr","extras_inr","contingency_fraction","gross_area_sqft")
        for key in keys:
            if key not in budget:
                questions.append(f"Confirm budget {key}")
        if all(k in budget for k in keys):
            limit,rate,extras,reserve,gross=(_number(budget[k],k) for k in keys)
            if rate<=0 or limit<=0 or gross<=0 or reserve>1:
                raise ValueError("Budget, rate and gross area must be positive; contingency fraction 0–1")
            clear=sum(_number(r["width"],"width")*_number(r["length"],"length") for r in rooms if not r.get("is_outdoor") and r.get("width") is not None and r.get("length") is not None)
            if gross<clear:
                conflicts.append("Gross built-up area cannot be smaller than scheduled indoor clear area")
            total=(gross*rate+extras)*(1+reserve)
            estimate=dict(total_inr=total,remaining_inr=limit-total,
                          affordable_gross_sqft=max(0,(limit/(1+reserve)-extras)/rate),
                          clear_area_sqft=clear,conceptual=True)
            if total>limit:
                conflicts.append("Preliminary construction estimate exceeds budget")
                alternatives.extend(["Review flexible room sizes or combined spaces with client approval.",
                                     "Consider phased construction subject to structural and regulatory review."])
    site=None
    if 'site_program' in context:
        from .site_program import assess_site_program
        site=assess_site_program(**context['site_program'])
        conflicts.extend(site['errors'])
        alternatives.extend(site['warnings'])
    return dict(site_program=site,questions=questions,conflicts=conflicts,alternatives=alternatives,estimate=estimate)
