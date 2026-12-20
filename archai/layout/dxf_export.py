"""Editable DXF rendering of validated clear-room and wall geometry (feet)."""
from pathlib import Path
from collections import Counter
import ezdxf
from archai.layout.wall_generator import generate_walls

DIMSTYLE_NAME = 'ArchDims'


def configure_document():
    doc = ezdxf.new('R2010')
    doc.units = ezdxf.units.FT
    doc.linetypes.add('DASHED_PLOT', pattern=[0.75, 0.5, -0.25])
    for name, aci, rgb, weight in [('PLOT',1,(198,40,40),35), ('WALLS_EXTERIOR',7,(0,0,0),50), ('WALLS_INTERIOR',8,(51,51,51),35), ('ROOM_LABELS',7,(0,0,0),18), ('DIMENSIONS',6,(106,27,154),35), ('DOORS',7,(0,0,0),25), ('WINDOWS',5,(40,80,150),25)]:
        layer=doc.layers.add(name,color=aci,lineweight=weight)
        layer.rgb=rgb
    doc.layers.get('PLOT').dxf.linetype='DASHED_PLOT'
    style=doc.dimstyles.new(DIMSTYLE_NAME)
    for key,value in dict(dimtxt=.25,dimasz=.15,dimexo=.1,dimexe=.1,dimdec=3,dimtad=1,dimscale=1,dimlunit=2,dimgap=.08).items():
        setattr(style.dxf,key,value)
        doc.header['$'+key.upper()]=value
    doc.header['$DIMSTYLE']=DIMSTYLE_NAME
    return doc


def draw_rectangle(msp,bounds,layer):
    x,z,X,Z=bounds
    return msp.add_lwpolyline([(x,z),(X,z),(X,Z),(x,Z)],close=True,dxfattribs={'layer':layer})


def draw_wall_outlines(msp,walls):
    # Split edges at every cell boundary, then cancel shared edges. This
    # renders the union boundary without internal rectangular-cell seams.
    records=walls['walls']
    xs=sorted({v for r in records for v in (r['bounds'][0],r['bounds'][2])})
    zs=sorted({v for r in records for v in (r['bounds'][1],r['bounds'][3])})
    edges={}
    for r in records:
        x,z,X,Z=r['bounds']; layer='WALLS_'+r['kind'].upper()
        for a,b in zip(xs,xs[1:]):
            if x<=a<b<=X:
                for y in (z,Z): edges.setdefault(((a,y),(b,y)),[]).append(layer)
        for a,b in zip(zs,zs[1:]):
            if z<=a<b<=Z:
                for y in (x,X): edges.setdefault(((y,a),(y,b)),[]).append(layer)
    for (a,b),layers in edges.items():
        if len(layers)==1: msp.add_line(a,b,dxfattribs={'layer':layers[0]})


def draw_dimension(msp,p1,p2,base,angle=0):
    dim=msp.add_linear_dim(base=base,p1=p1,p2=p2,angle=angle,dimstyle=DIMSTYLE_NAME,dxfattribs={'layer':'DIMENSIONS'})
    dim.render()
    return dim.dimension


def draw_room(msp,room):
    x,z,w,l=(room[k] for k in ('x','z','width','length'))
    layer='ROOM_'+room['type'].upper()
    doc=msp.doc
    if layer not in doc.layers:
        doc.layers.add(layer,color=8,lineweight=9).off()
    draw_rectangle(msp,(x,z,x+w,z+l),layer)
    msp.add_mtext(str(room['id']).replace('\\','/').replace('{','(').replace('}',')')+f'\\P{w:g} x {l:g} ft\\P{w*l:g} sq ft',dxfattribs={'layer':'ROOM_LABELS','char_height':.25,'insert':(x+w/2,z+l/2),'attachment_point':5})
    draw_dimension(msp,(x,z),(x+w,z),(x,z+.45))
    draw_dimension(msp,(x,z),(x,z+l),(x+.45,z),90)


def export_layout_dxf(plot_width,plot_length,rooms,output_path,*,walls_data=None,allowed_bounds=None):
    walls=walls_data if walls_data is not None else generate_walls(rooms,plot_width,plot_length,allowed_bounds=allowed_bounds)
    doc=configure_document(); msp=doc.modelspace()
    draw_rectangle(msp,(0,0,plot_width,plot_length),'PLOT')
    draw_wall_outlines(msp,walls)
    for room in rooms: draw_room(msp,room)
    Path(output_path).parent.mkdir(parents=True,exist_ok=True)
    doc.saveas(output_path)
    return True


def verify_dxf_geometry(dxf_path,expected_rooms):
    doc=ezdxf.readfile(dxf_path); msp=doc.modelspace()
    def bounds(poly):
        pts=list(poly.get_points('xy')); xs=[p[0] for p in pts]; zs=[p[1] for p in pts]
        return tuple(round(v,7) for v in (min(xs),min(zs),max(xs),max(zs)))
    actual=[p for p in msp.query('LWPOLYLINE') if p.dxf.layer.startswith('ROOM_')]
    expected=Counter(tuple(round(v,7) for v in (r['x'],r['z'],r['x']+r['width'],r['z']+r['length'])) for r in expected_rooms)
    errors=[]
    if Counter(bounds(p) for p in actual)!=expected: errors.append('Room bounds mismatch')
    plot_found=any(p.dxf.layer=='PLOT' and p.closed for p in msp.query('LWPOLYLINE'))
    if not plot_found: errors.append('Missing plot boundary')
    if doc.units!=ezdxf.units.FT: errors.append('Incorrect drawing units')
    if doc.audit().errors: errors.append('DXF audit errors')
    return dict(valid=not errors,errors=errors,room_count=len(actual),plot_found=plot_found)
