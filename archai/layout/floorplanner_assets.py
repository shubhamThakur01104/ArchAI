"""Restricted SVG outline adapter for vendored CC0 FloorPlanner symbols."""
import json
from pathlib import Path
from functools import lru_cache
from math import isfinite, sin, cos, pi
from xml.etree import ElementTree as ET
from ezdxf.lldxf.const import DXFError

CATALOG = Path(__file__).resolve().parents[2] / "assets/floorplanner/furnishings.json"


@lru_cache(maxsize=1)
def _entries():
    return json.loads(CATALOG.read_text(encoding="utf-8"))["entries"]


def _outlines(entry):
    root = ET.fromstring(entry["svg"])
    w, h = entry["width_in"], entry["depth_in"]
    if list(map(float, root.attrib["viewBox"].split())) != [0, 0, w, h]:
        raise ValueError("Unexpected SVG footprint")
    result = []
    for node in root:
        tag = node.tag.rsplit("}", 1)[-1]
        if "transform" in node.attrib or len(node):
            raise ValueError("Unsupported SVG transform or group")
        def n(k, default=0):
            return float(node.get(k, default))
        closed = tag != "line"
        if tag == "rect":
            x,y,a,b = n("x"),n("y"),n("width"),n("height")
            rx = min(n("rx", n("ry")), a/2)
            ry = min(n("ry", rx), b/2)
            if rx > 0 and ry > 0:
                points = [(cx+rx*cos((start+i*15)*pi/180),
                           cy+ry*sin((start+i*15)*pi/180))
                          for cx,cy,start in ((x+a-rx,y+ry,-90),
                              (x+a-rx,y+b-ry,0),(x+rx,y+b-ry,90),
                              (x+rx,y+ry,180)) for i in range(7)]
            else:
                points = [(x,y),(x+a,y),(x+a,y+b),(x,y+b)]
        elif tag == "line":
            points = [(n("x1"),n("y1")),(n("x2"),n("y2"))]
        elif tag in ("circle","ellipse"):
            rx,ry = (n("r"),n("r")) if tag == "circle" else (n("rx"),n("ry"))
            points = [(n("cx")+rx*cos(i*pi/24),n("cy")+ry*sin(i*pi/24))
                      for i in range(48)]
        else:
            raise ValueError("Unsupported SVG element")
        if not all(isfinite(x) and isfinite(y) and 0 <= x <= w and 0 <= y <= h
                   for x,y in points):
            raise ValueError("SVG outline outside native footprint")
        result.append(([(x/12,(h-y)/12) for x,y in points],closed))
    if not result:
        raise ValueError("Empty symbol")
    return result


def render_native_symbol(model, symbol, bounds):
    """Return asset ID or None; never resize the reserved footprint."""
    try:
        candidates = [e for e in _entries() if e["kind"] == symbol["kind"]
            and .90*symbol["width"] <= e["width_in"]/12 <= symbol["width"]+1e-6
            and .90*symbol["length"] <= e["depth_in"]/12 <= symbol["length"]+1e-6]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    candidates.sort(key=lambda e: (abs(symbol["width"]-e["width_in"]/12)
                                   + abs(symbol["length"]-e["depth_in"]/12), e["id"]))
    for e in candidates:
        entities = []
        try:
            rot = symbol["rotation"]
            if rot not in (0,90,180,270):
                continue
            ox,oy = symbol["origin"]
            x,y,X,Y = bounds
            outlines = []
            for points,closed in _outlines(e):
                pts = [(ox+u,oy+v) for a,b in points for u,v in [( (a,b),( -b,a),(-a,-b),(b,-a) )[rot//90]]]
                if not all(x-1e-6 <= a <= X+1e-6 and y-1e-6 <= b <= Y+1e-6
                           for a,b in pts):
                    raise ValueError("Asset exceeds reserved footprint")
                outlines.append((pts,closed))
            for pts,closed in outlines:
                entities.append(model.add_lwpolyline(pts,close=closed,
                    dxfattribs={"layer":"FURNITURE","color":7}))
            return e["id"]
        except (ValueError, KeyError, TypeError, RuntimeError, ET.ParseError, DXFError):
            for entity in entities:
                model.delete_entity(entity)
    return None
