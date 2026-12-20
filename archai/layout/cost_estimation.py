"""Rate-based preliminary costing; rates must match quantity keys and units."""
from math import isfinite

def estimate_cost(quantities, rates, *, contingency_fraction=0, currency="INR"):
    def nonnegative(v):
        v=float(v)
        if not isfinite(v) or v<0: raise ValueError("Invalid quantity or rate")
        return v
    lines=[]
    for key,rate in rates.items():
        if key not in quantities: raise ValueError(f"Unknown quantity: {key}")
        q=nonnegative(quantities[key])
        material=nonnegative(rate.get("material",0))
        labour=nonnegative(rate.get("labour",0))
        lines.append(dict(item=key,quantity=q,material_rate=material,labour_rate=labour,amount=q*(material+labour)))
    subtotal=sum(x["amount"] for x in lines)
    contingency=subtotal*nonnegative(contingency_fraction)
    return dict(currency=currency,lines=lines,subtotal=subtotal,contingency=contingency,total=subtotal+contingency,unpriced_items=sorted(set(quantities)-set(rates)),limitations=["Only supplied rates included; avoid pricing both assembly and component quantities","Not a complete construction quotation"])
