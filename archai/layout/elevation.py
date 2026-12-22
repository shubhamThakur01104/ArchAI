"""Conceptual orthographic exterior elevation from reconstructed plan geometry."""
from math import isfinite
from pathlib import Path
from archai.layout.dxf_export import configure_document, draw_rectangle, draw_dimension
from archai.layout.opening_geometry import subtract, EPS


def plan_elevation(walls, openings, side, wall_height_ft, opening_levels, *, parapet_ft=0, features=()):
    h, p = float(wall_height_ft), float(parapet_ft)
    if not all(map(isfinite, (h,p))) or h<=0 or p<0:
        raise ValueError("Invalid elevation heights")
    if side not in ("south","north","east","west"):
        raise ValueError("Unknown elevation side")
    # View from outside: horizontal coordinate increases toward viewer's right.
    axis = 0 if side in ("south","north") else 1
    reverse = side in ("north","west")
    near_min = side in ("south","west")
    def project(b):
        a,A=b[axis],b[axis+2]
        return (-A,-a) if reverse else (a,A)
    def depth(b):
        return b[1-axis] if near_min else -b[3-axis]
    records = list(walls)
    if not records:
        raise ValueError("No wall geometry")
    cuts = sorted({v for w in records for v in project(w["bounds"])})
    left,right=cuts[0],cuts[-1]
    visible=[]
    for a,b in zip(cuts,cuts[1:]):
        mid=(a+b)/2
        hits=[w for w in records if project(w["bounds"])[0]<mid<project(w["bounds"])[1]]
        if hits:
            front=min(hits,key=lambda w:depth(w["bounds"]))
            d=depth(front["bounds"])
            if visible and abs(visible[-1][1]-a)<EPS and abs(visible[-1][2]-d)<EPS:
                visible[-1]=(visible[-1][0],b,d)
            else:
                visible.append((a,b,d))
    apertures=[]
    for o in openings:
        if o.get("side")!=side:
            continue
        if o["rotation"] != (0 if axis==0 else 90):
            raise ValueError("Opening orientation disagrees with facade")
        a,b=project(o["bounds"]); d=depth(o["bounds"])
        covered=sum(max(0,min(b,B)-max(a,A)) for A,B,D in visible if abs(D-d)<EPS)
        if covered < b-a-EPS:
            continue  # hidden behind nearer wall
        levels=opening_levels[o["id"]]
        sill,head=float(levels["sill_ft"]),float(levels["head_ft"])
        if not all(map(isfinite,(sill,head))) or not 0<=sill<head<=h:
            raise ValueError("Invalid opening elevation")
        apertures.append(dict(id=o["id"],kind=o["kind"],bounds=(a-left,sill,b-left,head)))
    panels=[(a-left,0,b-left,h) for a,b,d in visible]
    for o in apertures:
        panels=[piece for panel in panels for piece in subtract(panel,o["bounds"])]
    extras=[]
    for f in features:
        kind=f["kind"]; b=tuple(map(float,f["bounds"]))
        if kind not in ("balcony","pillar","grill","band") or len(b)!=4 or not all(map(isfinite,b)):
            raise ValueError("Invalid facade feature")
        x,y,X,Y=b
        if not 0<=x<X<=right-left or not 0<=y<Y<=h+p:
            raise ValueError("Facade feature outside elevation")
        extras.append(dict(kind=kind,bounds=b))
    return dict(side=side,width_ft=right-left,wall_height_ft=h,parapet_ft=p,
                visible_spans=[(a-left,b-left,d) for a,b,d in visible],
                panels=panels,openings=apertures,features=extras,conceptual=True,
                limitations=["Single-storey orthographic projection; partially occluded openings omitted",
                             "Decorative features are explicit 2D outlines, not structural or 3D geometry",
                             "Roof, levels and opening heights are designer inputs; no code certification"])


def export_elevation(model, output_path):
    target=Path(output_path)
    if target.exists():
        raise FileExistsError(target)
    doc=configure_document(); m=doc.modelspace()
    for name,color in (("ELV_WALL",7),("ELV_DOOR",7),("ELV_WINDOW",5),
                       ("ELV_PARAPET",7),("ELV_BALCONY",4),("ELV_PILLAR",7),
                       ("ELV_GRILL",8),("ELV_BAND",8),("ELV_GROUND",7)):
        doc.layers.add(name,color=color)
    # Cancel shared panel edges using the existing wall outline routine.
    from archai.layout.dxf_export import draw_wall_outlines
    draw_wall_outlines(m,{"walls":[dict(bounds=b,kind="exterior") for b in model["panels"]]})
    for e in m:
        if e.dxf.layer=="WALLS_EXTERIOR":
            e.dxf.layer="ELV_WALL"
    for o in model["openings"]:
        x,y,X,Y=o["bounds"]; layer="ELV_"+o["kind"].upper()
        draw_rectangle(m,o["bounds"],layer)
        if o["kind"]=="window":
            m.add_line(((x+X)/2,y),((x+X)/2,Y),dxfattribs={"layer":layer})
            m.add_line((x,(y+Y)/2),(X,(y+Y)/2),dxfattribs={"layer":layer})
    h,p,w=model["wall_height_ft"],model["parapet_ft"],model["width_ft"]
    if p:
        for a,b,d in model["visible_spans"]:
            draw_rectangle(m,(a,h,b,h+p),"ELV_PARAPET")
    for f in model["features"]:
        draw_rectangle(m,f["bounds"],"ELV_"+f["kind"].upper())
    m.add_line((-1,0),(w+1,0),dxfattribs={"layer":"ELV_GROUND"})
    draw_dimension(m,(0,0),(w,0),(0,-1.5))
    draw_dimension(m,(0,0),(0,h+p),(-1.5,0),90)
    m.add_text(model["side"].upper()+" ELEVATION - CONCEPTUAL",dxfattribs={"layer":"ANNOTATIONS","height":.35,"insert":(0,-3)})
    if doc.audit().errors:
        raise ValueError("Elevation DXF audit failed")
    target.parent.mkdir(parents=True,exist_ok=True)
    doc.saveas(target)
    return str(target)
