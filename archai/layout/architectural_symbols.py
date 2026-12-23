"""Editable 2D CAD symbols. Coordinates and sizes in feet, angles in degrees.
Placement, clearances, wall cutting and engineering design are upstream tasks.
"""
from math import cos, sin, radians, isfinite

LAYERS = {'DOORS':(7,25),'WINDOWS':(4,18),'FURNITURE':(8,18),'ELECTRICAL':(3,18),'PLUMBING':(5,18),'ANNOTATIONS':(7,18)}

class Symbol:
    def __init__(self, msp, origin, rotation, layer):
        self.msp=msp; self.origin=tuple(map(float,origin)); self.rotation=float(rotation); self.layer=layer
        if len(self.origin)!=2 or not all(map(isfinite,(*self.origin,self.rotation))): raise ValueError('Invalid transform')
        if layer not in msp.doc.layers:
            color,weight=LAYERS[layer]; msp.doc.layers.add(layer,color=color,lineweight=weight)
        self.entities=[]
    def point(self,p):
        x,y=p; a=radians(self.rotation); X,Y=self.origin
        return X+x*cos(a)-y*sin(a),Y+x*sin(a)+y*cos(a)
    def add(self,e):
        self.entities.append(e); return e
    def line(self,a,b): return self.add(self.msp.add_line(self.point(a),self.point(b),dxfattribs={'layer':self.layer}))
    def poly(self,points,close=False): return self.add(self.msp.add_lwpolyline([self.point(p) for p in points],close=close,dxfattribs={'layer':self.layer}))
    def rect(self,x,y,w,h): return self.poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h)],True)
    def circle(self,p,r): return self.add(self.msp.add_circle(self.point(p),r,dxfattribs={'layer':self.layer}))
    def arc(self,p,r,start,end): return self.add(self.msp.add_arc(self.point(p),r,(start+self.rotation)%360,(end+self.rotation)%360,dxfattribs={'layer':self.layer}))
    def text(self,p,value,height=.22): return self.add(self.msp.add_text(value,dxfattribs={'layer':self.layer,'height':height,'rotation':self.rotation,'insert':self.point(p)}))

def positive(*values):
    if not all(isfinite(v) and v>0 for v in values): raise ValueError('Dimensions must be positive and finite')

def draw_door(msp,origin,width=3,wall_thickness=.375,rotation=0,kind='single',swing=1,hinge='left'):
    """Origin is left jamb at wall face; swing +/-1 selects side. Opening must already exist."""
    positive(width,wall_thickness)
    if kind not in ('single','double','sliding') or swing not in (-1,1) or hinge not in ('left','right'): raise ValueError('Invalid door option')
    s=Symbol(msp,origin,rotation,'DOORS'); j=min(.08,width/10)
    s.rect(0,0,j,wall_thickness); s.rect(width-j,0,j,wall_thickness)
    if kind=='sliding':
        s.line((j,wall_thickness/3),(width*.6,wall_thickness/3)); s.line((width*.4,wall_thickness*2/3),(width-j,wall_thickness*2/3))
    else:
        y=wall_thickness if swing==1 else 0; r=(width-2*j)/(2 if kind=='double' else 1)
        if kind=='single' and hinge=='right':
            s.line((width-j,y),(width-j,y+swing*r)); s.arc((width-j,y),r,90 if swing==1 else 180,180 if swing==1 else 270)
        else:
            s.line((j,y),(j,y+swing*r)); s.arc((j,y),r,0 if swing==1 else 270,90 if swing==1 else 360)
        if kind=='double':
            s.line((width-j,y),(width-j,y+swing*r)); s.arc((width-j,y),r,90 if swing==1 else 180,180 if swing==1 else 270)
    return s.entities

def draw_window(msp,origin,width=4,wall_thickness=.75,rotation=0,kind='fixed'):
    positive(width,wall_thickness)
    if kind not in ('fixed','sliding'): raise ValueError('Invalid window option')
    s=Symbol(msp,origin,rotation,'WINDOWS'); s.rect(0,0,width,wall_thickness)
    for f in (1/3,2/3): s.line((0,wall_thickness*f),(width,wall_thickness*f))
    if kind=='sliding': s.line((width/2,0),(width/2,wall_thickness))
    return s.entities

def draw_furniture(msp,origin,width,length,rotation=0,kind='bed'):
    positive(width,length)
    if kind not in ('bed','sofa','table','wardrobe','counter','toilet','basin','shower','kitchen_counter','fridge'): raise ValueError('Invalid furniture type')
    s=Symbol(msp,origin,rotation,'FURNITURE'); s.rect(0,0,width,length)
    if kind=='toilet':
        s.rect(0,length*.72,width,length*.28)
        s.circle((width/2,length*.35),min(width*.38,length*.29))
    elif kind=='basin':
        s.rect(width*.12,length*.12,width*.76,length*.65)
        s.circle((width/2,length*.44),min(width,length)*.06)
    elif kind=='shower':
        s.line((0,0),(width,length)); s.line((0,length),(width,0))
        s.circle((width/2,length/2),min(width,length)*.06)
    elif kind=='kitchen_counter':
        s.rect(width*.08,length*.15,width*.32,length*.7)
        s.circle((width*.24,length*.5),min(width,length)*.05)
        for x in (.65,.85):
            for y in (.3,.7): s.circle((width*x,length*y),min(width*.07,length*.13))
    elif kind=='fridge':
        s.line((0,length*.25),(width,length*.25))
        s.line((width*.85,length*.35),(width*.85,length*.65))
    elif kind=='bed':
        for x in (.08,.54): s.rect(width*x,length*.72,width*.38,length*.22)
        s.rect(width*.05,length*.05,width*.9,length*.6)
    elif kind=='sofa':
        s.rect(width*.08,length*.15,width*.84,length*.65); s.line((width/2,length*.15),(width/2,length*.8))
    elif kind in ('wardrobe','counter'): s.line((width/2,0),(width/2,length))
    else:
        for x in (.1,.8):
            for y in (.1,.8): s.circle((width*x,length*y),min(width,length)*.035)
    return s.entities

def draw_electrical(msp,origin,kind='light',size=.6,rotation=0):
    positive(size)
    if kind not in ('light','fan','socket','switch'): raise ValueError('Invalid electrical symbol')
    s=Symbol(msp,origin,rotation,'ELECTRICAL'); r=size/2; s.circle((0,0),r)
    if kind=='light':
        q=r/2**.5; s.line((-q,-q),(q,q)); s.line((-q,q),(q,-q))
    elif kind=='fan':
        for a in (0,120,240): s.line((0,0),(r*cos(radians(a)),r*sin(radians(a))))
    elif kind=='socket':
        for x in (-r/3,r/3): s.line((x,-r/3),(x,r/3))
    else: s.line((0,0),(r,r))
    return s.entities

def draw_route(msp,points,kind='electrical'):
    if kind not in ('electrical','plumbing') or len(points)<2: raise ValueError('Invalid route')
    if any(len(p)!=2 or not all(map(isfinite,p)) for p in points): raise ValueError('Invalid route point')
    s=Symbol(msp,(0,0),0,kind.upper()); s.poly(points); return s.entities

def draw_plumbing(msp,origin,width,length,kind='sink',rotation=0):
    positive(width,length)
    if kind not in ('sink','toilet','shower'): raise ValueError('Invalid fixture')
    s=Symbol(msp,origin,rotation,'PLUMBING'); s.rect(0,0,width,length)
    if kind=='toilet': s.rect(0,length*.72,width,length*.28); s.circle((width/2,length*.35),min(width*.4,length*.3))
    elif kind=='sink': s.rect(width*.1,length*.1,width*.8,length*.7); s.circle((width/2,length*.45),min(width,length)*.05)
    else: s.line((0,0),(width,length)); s.line((0,length),(width,0)); s.circle((width/2,length/2),min(width,length)*.06)
    return s.entities

def draw_north_arrow(msp,origin,size=2,rotation=0):
    positive(size); s=Symbol(msp,origin,rotation,'ANNOTATIONS'); s.line((0,0),(0,size)); s.poly([(-size*.18,size*.65),(0,size),(size*.18,size*.65)]); s.text((-.1,size*1.1),'N'); return s.entities
