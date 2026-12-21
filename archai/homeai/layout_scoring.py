"""Rank valid layouts only; no score can waive a hard constraint."""
from math import isfinite
from .vastu import assess_vastu


def score_layout(rooms,report,bounds,*,vastu_mode="off",north_angle_deg=90,weights=None):
    weights=dict(weights or {"compactness":2,"ventilation":2,"furniture":1,"vastu":1})
    if set(weights)-{"compactness","ventilation","furniture","vastu"} or any(not isfinite(v) or v<0 for v in weights.values()):
        raise ValueError("Invalid scoring weights")
    indoor=[r for r in rooms if not r.get("is_outdoor")]
    if not indoor: raise ValueError("No indoor rooms")
    if any(any(isinstance(r.get(k),bool) or not isinstance(r.get(k),(int,float)) or not isfinite(r[k]) for k in ("x","z","width","length")) or min(r["width"],r["length"])<=0 for r in indoor):
        raise ValueError("Scoring requires finite placed room geometry")
    x=min(r["x"] for r in indoor); z=min(r["z"] for r in indoor)
    X=max(r["x"]+r["width"] for r in indoor); Z=max(r["z"]+r["length"] for r in indoor)
    area=sum(r["width"]*r["length"] for r in indoor)
    ventilation=report.get("ventilation",{}).get("rooms",[])
    furniture=report.get("furniture",{})
    placed=len(furniture.get("placed",[])); missing=len(furniture.get("unplaced",[]))
    vastu=assess_vastu(indoor,bounds,mode=vastu_mode,north_angle_deg=north_angle_deg)
    metrics={"compactness":min(1,area/((X-x)*(Z-z))),
             "ventilation":sum(bool(r.get("available_window_sides")) for r in ventilation)/len(ventilation) if ventilation else None,
             "furniture":placed/(placed+missing) if placed+missing else None,
             "vastu":vastu["score"]}
    active={k:v for k,v in weights.items() if metrics[k] is not None and v>0}
    score=sum(metrics[k]*v for k,v in active.items())/sum(active.values()) if active else None
    return dict(score=score,metrics=metrics,weights=active,vastu=vastu,
                accepted=vastu.get("accepted",True),requires_review=bool(report.get("requires_review")),
                limitations=["Compactness uses room bounding rectangle, not wall union.",
                             "Ventilation metric measures window-side availability, not airflow."])
