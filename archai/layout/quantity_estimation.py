"""Preliminary quantities in feet, square feet and cubic feet."""
from math import isfinite, ceil

def positive(v):
    v=float(v)
    if not isfinite(v) or v<=0: raise ValueError("Expected positive finite dimension")
    return v

def estimate_quantities(rooms, walls_data, *, wall_height_ft, opening_heights, brick_module_ft=None, tile_size_ft=None, waste_fraction=0.05, concrete=()):
    """Use cut wall cells and explicit opening heights; no structural design."""
    h=positive(wall_height_ft)
    waste=float(waste_fraction)
    if not isfinite(waste) or waste<0: raise ValueError("Invalid waste")
    def area(b):
        x,z,X,Z=map(float,b)
        return positive(X-x)*positive(Z-z)
    rooms=list(rooms)
    floor=sum(positive(r["width"])*positive(r["length"]) for r in rooms)
    plaster=sum(2*(float(r["width"])+float(r["length"]))*h for r in rooms)
    masonry={k:0.0 for k in ("interior","exterior")}
    for w in walls_data["walls"]:
        masonry[w["kind"]]+=area(w["bounds"])*h
    schedule=[]
    for o in walls_data.get("openings",[]):
        oh=positive(opening_heights[o["id"]])
        if oh>h: raise ValueError("Opening exceeds wall height")
        width=positive(o["width_ft"])
        x,z,X,Z=o["bounds"]
        faces=0
        for r in rooms:
            a,b=r["x"],r["z"]; A=a+r["width"]; B=b+r["length"]
            if ((abs(A-x)<1e-6 or abs(a-X)<1e-6) and min(B,Z)>max(b,z)) or ((abs(B-z)<1e-6 or abs(b-Z)<1e-6) and min(A,X)>max(a,x)):
                faces+=1
        if faces not in (1,2): raise ValueError("Cannot classify opening faces")
        masonry["interior" if faces==2 else "exterior"]+=area(o["bounds"])*(h-oh)
        plaster-=faces*width*oh
        schedule.append(dict(id=o["id"],kind=o["kind"],width_ft=width,height_ft=oh))
    if plaster<0: raise ValueError("Invalid opening deductions")
    q={"exterior_masonry_ft3":masonry["exterior"],"interior_masonry_ft3":masonry["interior"],"flooring_ft2":floor,"interior_plaster_ft2":plaster,"interior_paint_ft2":plaster,"doors_each":sum(o["kind"]=="door" for o in schedule),"windows_each":sum(o["kind"]=="window" for o in schedule),"concrete_ft3":sum(positive(c["width"])*positive(c["length"])*positive(c["height"])*positive(c.get("count",1)) for c in concrete)}
    if brick_module_ft is not None:
        a,b,c=map(positive,brick_module_ft)
        q["bricks_each"]=ceil(sum(masonry.values())/(a*b*c)*(1+waste))
    if tile_size_ft is not None:
        a,b=map(positive,tile_size_ft)
        q["tiles_each"]=ceil(floor/(a*b)*(1+waste))
    return dict(quantities=q,opening_schedule=schedule,limitations=["Preliminary quantities; assumes uniform wall height and cut wall cells","No structural deductions, lintel quantities, mortar mix or certified takeoff"])
