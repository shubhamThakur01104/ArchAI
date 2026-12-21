"""Survey polygon geometry in feet (x, z). No regulatory defaults.

The buildable envelope is represented implicitly by containment and distance
constraints, including concave boundaries. No bounding-box approximation is
treated as buildable land.
"""
from dataclasses import dataclass
from math import atan2, cos, degrees, hypot, isfinite, radians, sin

EPS = 1e-8


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def _distance(p, a, b):
    dx, dz = b[0]-a[0], b[1]-a[1]
    t = max(0., min(1., ((p[0]-a[0])*dx+(p[1]-a[1])*dz)/(dx*dx+dz*dz)))
    return hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dz)


def _edges(points):
    return tuple(zip(points, points[1:]+points[:1]))


def _intersects(a, b, c, d):
    if min(_distance(a,c,d), _distance(b,c,d),
           _distance(c,a,b), _distance(d,a,b)) <= EPS:
        return True
    return (_cross(a,b,c)*_cross(a,b,d)<0 and
            _cross(c,d,a)*_cross(c,d,b)<0)


def _segment_distance(a,b,c,d):
    if _intersects(a,b,c,d):
        return 0.
    return min(_distance(a,c,d), _distance(b,c,d),
               _distance(c,a,b), _distance(d,a,b))


def _area(points):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in _edges(points))/2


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
    if abs(_area(pts))<=EPS:
        raise ValueError("Degenerate boundary")
    return pts


def _inside(p, points):
    inside=False
    for a,b in _edges(points):
        if _distance(p,a,b)<=EPS:
            return True
        if (a[1]>p[1]) != (b[1]>p[1]):
            if p[0] < a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1]):
                inside=not inside
    return inside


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

    @property
    def area_sqft(self):
        return abs(_area(self.vertices))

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
        return _inside(p,self.vertices) and (not apply_setbacks or all(
            _distance(p,a,b)+EPS>=s for (a,b),s in zip(_edges(self.vertices),self.setbacks_ft)))

    def contains_footprint(self,vertices,*,apply_setbacks=True):
        """Conservative full polygon check; boundary contact rejected.

        Rejecting contact also avoids accepting concave notches crossed by
        footprint edges. Setbacks use finite survey-edge Euclidean distance,
        not jurisdiction-specific offset conventions.
        """
        pts=_polygon(vertices)
        if not all(_inside(p,self.vertices) for p in pts):
            return False
        for a,b in _edges(pts):
            for (c,d),s in zip(_edges(self.vertices),self.setbacks_ft):
                distance=_segment_distance(a,b,c,d)
                if distance<=EPS or (apply_setbacks and distance+EPS<s):
                    return False
        return True

    def contains_rectangle(self,bounds,*,apply_setbacks=True):
        x,z,X,Z=map(float,bounds)
        if not x<X or not z<Z:
            raise ValueError("Invalid rectangle bounds")
        return self.contains_footprint(((x,z),(X,z),(X,Z),(x,Z)),apply_setbacks=apply_setbacks)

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
