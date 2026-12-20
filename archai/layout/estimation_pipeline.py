"""Combine preliminary quantities and user-supplied rates without drawing files."""
from archai.layout.quantity_estimation import estimate_quantities
from archai.layout.cost_estimation import estimate_cost

def build_estimate(rooms,walls_data,*,rates,wall_height_ft,opening_heights,contingency_fraction=0,currency="INR",**quantity_options):
    report=estimate_quantities(rooms,walls_data,wall_height_ft=wall_height_ft,opening_heights=opening_heights,**quantity_options)
    report["cost"]=estimate_cost(report["quantities"],rates,contingency_fraction=contingency_fraction,currency=currency)
    report["conceptual"]=True
    return report
