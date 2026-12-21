"""Pre-design space reservations; no automatic placement or structural approval."""
from math import isfinite


def assess_site_program(*,plot_area_sqft,buildable_area_sqft,gross_area_sqft,reservations=()):
    def number(v):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<0:
            raise ValueError("Areas must be finite nonnegative numbers")
        return float(v)
    plot,buildable,gross=map(number,(plot_area_sqft,buildable_area_sqft,gross_area_sqft))
    if buildable>plot: raise ValueError("Buildable area exceeds plot")
    errors=[]; warnings=[]; outdoor=0; indoor=0; ids=set()
    for item in reservations:
        rid=item["id"]
        if rid in ids: raise ValueError("Duplicate reservation")
        ids.add(rid)
        kind=item["kind"]
        if kind not in ("parking","garden","courtyard","future_stair","utility"):
            raise ValueError("Unknown reservation kind")
        area=number(item["area_sqft"])
        if kind=="future_stair":
            indoor+=area
            warnings.append("Future floor and stair require structural and access review")
        else:
            outdoor+=area
    if gross+indoor>buildable: errors.append("Building and additional stair reserve exceed buildable area")
    if gross+indoor+outdoor>plot: errors.append("Building and outdoor reservations exceed plot area")
    return dict(errors=errors,warnings=warnings,remaining_plot_sqft=plot-gross-indoor-outdoor,
                outdoor_reserved_sqft=outdoor,additional_indoor_reserved_sqft=indoor,
                limitations=["Area checks only; parking maneuvering, legal setbacks, courtyard dimensions and actual placement are unverified.",
                             "Reservations must be nonoverlapping and additional to gross area."])
