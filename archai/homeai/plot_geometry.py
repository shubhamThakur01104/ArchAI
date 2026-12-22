"""Survey polygon geometry in feet (x, z). No regulatory defaults.

The buildable envelope is represented implicitly by containment and distance
constraints, including concave boundaries. No bounding-box approximation is
treated as buildable land.
"""
from dataclasses import dataclass
from functools import cached_property
from math import atan2, cos, degrees, hypot, isfinite, radians, sin

from shapely.geometry import LineString, Point, Polygon, box
from shapely import prepare

EPS = 1e-8


def _distance(p, a, b):
    return Point(p).distance(LineString((a, b)))


def _edges(points):
    return tuple(zip(points, points[1:]+points[:1]))


def _intersects(a, b, c, d):
    return _segment_distance(a, b, c, d) <= EPS


def _segment_distance(a, b, c, d):
    return LineString((a, b)).distance(LineString((c, d)))


def _area(points):
    return Polygon(points).area


def _polygon(vertices):
    pts = tuple((float(x),float(z)) for x,z in vertices)
    if len(pts)>1 and pts[0]==pts[-1]:
        pts=pts[:-1]
    if len(pts)<3 or any(not isfinite(v) for p in pts for v in p):
        raise ValueError("A finite polygon with at least three vertices is required")
    edges=_edges(pts)
    for i,(a,b) in enumerate(edges):
        if hypot(a[0]-b[0],a[1]-b[1])<=EPS:
            raise ValueError("Zero-length boundary edge")
        c=pts[(i+2)%len(pts)]
        if hypot(b[0]-c[0],b[1]-c[1])<=EPS:
            raise ValueError("Zero-length boundary edge")
        if _distance(c,a,b)<=EPS or _distance(a,b,c)<=EPS:
            raise ValueError("Overlapping adjacent boundary edges")
    for i,(a,b) in enumerate(edges):
        for j in range(i+1,len(edges)):
            if j==i+1 or (i==0 and j==len(edges)-1):
                continue
            if _intersects(a,b,*edges[j]):
                raise ValueError("Self-intersecting boundary")
    if not Polygon(pts).is_valid:
        raise ValueError("Invalid survey polygon")
    if abs(_area(pts))<=EPS:
        raise ValueError("Degenerate boundary")
    return pts


def _inside(p, points):
    polygon = Polygon(points)
    point = Point(p)
    return polygon.covers(point) or polygon.boundary.distance(point) <= EPS


@dataclass(frozen=True)
class PlotGeometry:
    vertices: tuple
    road_edges: tuple = ()
    north_angle_deg: float = 90.0
    setbacks_ft: tuple = ()

    def __post_init__(self):
        pts=_polygon(self.vertices)
        roads=tuple(self.road_edges)
        if any(type(i) is not int or not 0<=i<len(pts) for i in roads):
            raise ValueError("Road edge index out of range")
        if len(set(roads))!=len(roads):
            raise ValueError("Duplicate road edge")
        north=float(self.north_angle_deg)
        if not isfinite(north):
            raise ValueError("Invalid north angle")
        setbacks=tuple(float(s) for s in self.setbacks_ft) if self.setbacks_ft else (0.,)*len(pts)
        if len(setbacks)!=len(pts) or any(not isfinite(s) or s<0 for s in setbacks):
            raise ValueError("Provide one nonnegative setback per edge")
        object.__setattr__(self,"vertices",pts)
        object.__setattr__(self,"road_edges",roads)
        object.__setattr__(self,"north_angle_deg",north%360)
        object.__setattr__(self,"setbacks_ft",setbacks)

    @classmethod
    def rectangle(cls,width,length,**kwargs):
        w,l=float(width),float(length)
        if not isfinite(w) or not isfinite(l) or min(w,l)<=0:
            raise ValueError("Positive finite dimensions required")
        return cls(((0,0),(w,0),(w,l),(0,l)),**kwargs)

    @cached_property
    def _shape(self):
        polygon = Polygon(self.vertices)
        prepare(polygon)
        return polygon

    @cached_property
    def _boundary(self):
        return self._shape.boundary

    @cached_property
    def _survey_edges(self):
        return tuple((LineString((a, b)), setback)
                     for (a, b), setback in zip(_edges(self.vertices), self.setbacks_ft))

    @property
    def area_sqft(self):
        return self._shape.area

    @property
    def bounds(self):
        xs,zs=zip(*self.vertices)
        return min(xs),min(zs),max(xs),max(zs)

    def bearing_deg(self,dx,dz):
        """Clockwise bearing from survey north."""
        if not all(isfinite(v) for v in (dx,dz)) or hypot(dx,dz)<=EPS:
            raise ValueError("Nonzero finite direction required")
        return (self.north_angle_deg-degrees(atan2(dz,dx)))%360

    def contains_point(self,point,*,apply_setbacks=True):
        p=tuple(map(float,point))
        if len(p)!=2 or not all(isfinite(v) for v in p):
            raise ValueError("Invalid point")
        point = Point(p)
        return (self._shape.covers(point) or self._boundary.distance(point) <= EPS) and (
            not apply_setbacks or all(point.distance(edge) + EPS >= setback
                                      for edge, setback in self._survey_edges))

    def contains_footprint(self,vertices,*,apply_setbacks=True):
        """Conservative full polygon check; boundary contact rejected.

        Rejecting contact also avoids accepting concave notches crossed by
        footprint edges. Setbacks use finite survey-edge Euclidean distance,
        not jurisdiction-specific offset conventions.
        """
        return self._contains_shape(Polygon(_polygon(vertices)), apply_setbacks)

    def _contains_shape(self, footprint, apply_setbacks):
        if not self._shape.covers(footprint):
            return False
        boundary = footprint.boundary
        for edge, setback in self._survey_edges:
            distance = boundary.distance(edge)
            if distance <= EPS or (apply_setbacks and distance + EPS < setback):
                return False
        return True

    def contains_rectangle(self,bounds,*,apply_setbacks=True):
        x,z,X,Z=map(float,bounds)
        if not x<X or not z<Z:
            raise ValueError("Invalid rectangle bounds")
        # Ordinary rectangles are valid by construction; preserve the generic
        # validator for nonfinite or near-degenerate inputs.
        if (not all(isfinite(v) for v in (x,z,X,Z))
                or min(X-x,Z-z) <= EPS or (X-x)*(Z-z) <= EPS):
            return self.contains_footprint(((x,z),(X,z),(X,Z),(x,Z)),apply_setbacks=apply_setbacks)
        return self._contains_shape(box(x,z,X,Z), apply_setbacks)

    def describe(self):
        return {"vertices_ft":self.vertices,"area_sqft":self.area_sqft,
                "bounds_ft":self.bounds,"road_edges":self.road_edges,
                "north_angle_deg":self.north_angle_deg,"setbacks_ft":self.setbacks_ft,
                "envelope_representation":"implicit finite-edge distance constraints",
                "regulatory_compliance":"unverified"}

    def buildable_grid(self, step_ft=0.5, max_cells=20000):
        """Bounded conservative inner grid and largest aligned rectangle."""
        from math import floor
        step=float(step_ft)
        if not isfinite(step) or step<=0 or type(max_cells) is not int or max_cells<1:
            raise ValueError("Invalid grid resolution or budget")
        x,z,X,Z=self.bounds
        nx,nz=floor((X-x)/step),floor((Z-z)/step)
        if max(nx,nz,nx*nz)>max_cells:
            raise ValueError("Grid budget exceeded; choose a coarser resolution")
        heights=[0]*nx
        best=None
        best_count=count=0
        for j in range(nz):
            for i in range(nx):
                valid=self.contains_rectangle((x+i*step,z+j*step,x+(i+1)*step,z+(j+1)*step))
                count+=int(valid)
                heights[i]=heights[i]+1 if valid else 0
            stack=[]
            for i in range(nx+1):
                h=heights[i] if i<nx else 0
                start=i
                while stack and stack[-1][1]>h:
                    left,height=stack.pop()
                    start=left
                    size=(i-left)*height
                    if size>best_count:
                        candidate=(x+left*step,z+(j+1-height)*step,x+i*step,z+(j+1)*step)
                        if self.contains_rectangle(candidate):
                            best_count,best=size,candidate
                if h and (not stack or stack[-1][1]<h):
                    stack.append((start,h))
        return {"grid_step_ft":step,"buildable_area_lower_bound_sqft":count*step**2,
                "rectangle_bounds_ft":best,"rectangle_area_sqft":best_count*step**2,
                "exact":False}
