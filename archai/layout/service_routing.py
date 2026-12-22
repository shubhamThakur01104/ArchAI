"""Plan-view centerline routing, only inside designer-supplied corridors.

No automatic wall penetrations, pipe sizing, elevation or installation approval.
Coordinates and clearance are in feet.
"""
from heapq import heappop, heappush
from math import isfinite
from shapely.geometry import box, Point, LineString
from shapely.ops import unary_union


def _rect(bounds):
    x,y,X,Y = map(float,bounds)
    if not all(map(isfinite,(x,y,X,Y))) or X<=x or Y<=y:
        raise ValueError("Invalid corridor or obstacle")
    return box(x,y,X,Y)


def _point(value):
    x,y = map(float,value)
    if not all(map(isfinite,(x,y))):
        raise ValueError("Invalid endpoint")
    return x,y


def route_service(start, end, *, corridors, obstacles=(), clearance_ft=0,
                  max_nodes=10000):
    """Shortest orthogonal centerline on a bounded rectilinear visibility grid.

    Corridors and obstacles are explicit rectangles for a single routing plane.
    Clearance is a designer-selected geometric allowance, not a code minimum.
    An unresolved result must not be replaced by an unchecked straight line.
    """
    start,end = _point(start),_point(end)
    clearance_ft = float(clearance_ft)
    if not isfinite(clearance_ft) or clearance_ft<0:
        raise ValueError("Invalid clearance")
    if type(max_nodes) is not int or not 1<=max_nodes<=10000:
        raise ValueError("Invalid node budget")
    corridors,obstacles = list(corridors),list(obstacles)
    if not corridors or len(corridors)+len(obstacles)>200:
        raise ValueError("Supply 1–200 corridor/obstacle rectangles")
    allowed = unary_union([_rect(b) for b in corridors])
    if clearance_ft:
        allowed = allowed.buffer(-clearance_ft,join_style=2)
    if obstacles:
        blocked = unary_union([_rect(b).buffer(clearance_ft,join_style=2)
                               for b in obstacles])
        allowed = allowed.difference(blocked)
    def result(status, reason=None, points=()):
        return dict(status=status,reason=reason,points=list(points),
                    length_ft=sum(abs(a[0]-b[0])+abs(a[1]-b[1])
                                  for a,b in zip(points,points[1:])),
                    conceptual=True,requires_engineering_review=True,
                    elevation_verified=False,construction_approval=False)
    if allowed.is_empty or not all(allowed.covers(Point(p)) for p in (start,end)):
        return result("unresolved","endpoint_outside_routing_space")
    if start==end:
        return result("routed",points=[start])
    xs={start[0],end[0]}; ys={start[1],end[1]}
    polygons = [allowed] if allowed.geom_type=="Polygon" else list(allowed.geoms)
    for polygon in polygons:
        if polygon.geom_type!="Polygon":
            continue
        for ring in [polygon.exterior,*polygon.interiors]:
            for x,y in ring.coords:
                xs.add(x); ys.add(y)
    if len(xs)*len(ys)>max_nodes:
        return result("unresolved","node_budget_exceeded")
    xs,ys=sorted(xs),sorted(ys)
    source=(xs.index(start[0]),ys.index(start[1]))
    target=(xs.index(end[0]),ys.index(end[1]))
    def coord(n):
        return xs[n[0]],ys[n[1]]
    queue=[(0.0,source)]; dist={source:0.0}; parent={}
    while queue:
        cost,node=heappop(queue)
        if cost!=dist[node]:
            continue
        if node==target:
            path=[node]
            while path[-1]!=source:
                path.append(parent[path[-1]])
            points=[coord(n) for n in reversed(path)]
            simplified=[]
            for p in points:
                if len(simplified)>=2 and (simplified[-2][0]==simplified[-1][0]==p[0]
                                           or simplified[-2][1]==simplified[-1][1]==p[1]):
                    simplified[-1]=p
                else:
                    simplified.append(p)
            if not allowed.covers(LineString(simplified)):
                return result("unresolved","final_geometry_check_failed")
            return result("routed",points=simplified)
        i,j=node
        for n in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
            if not (0<=n[0]<len(xs) and 0<=n[1]<len(ys)):
                continue
            a,b=coord(node),coord(n)
            new=cost+abs(a[0]-b[0])+abs(a[1]-b[1])
            if new>=dist.get(n,float("inf")) or not allowed.covers(LineString([a,b])):
                continue
            dist[n]=new; parent[n]=node; heappush(queue,(new,n))
    return result("unresolved","no_path_in_approved_corridors")
