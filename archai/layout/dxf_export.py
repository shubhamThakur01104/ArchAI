"""Editable DXF rendering of validated clear-room and wall geometry (feet)."""
from pathlib import Path
from collections import Counter
import ezdxf
from ezdxf.enums import TextEntityAlignment
from archai.layout.architectural_symbols import draw_north_arrow
from archai.layout.wall_generator import generate_walls

DIMSTYLE_NAME = 'ArchDims'
TEXT_STYLE_NAME = 'Standard'


def _format_feet(value):
    """Match the dimension style's decimal-foot precision without float noise."""
    return f'{value:.3f}'.rstrip('0').rstrip('.')



def configure_document():
    doc = ezdxf.new('R2010')
    doc.units = ezdxf.units.FT
    doc.header['$QTEXTMODE'] = 0
    doc.header['$LUNITS'] = 2
    doc.header['$LUPREC'] = 3
    doc.linetypes.add('DASHED_PLOT', pattern=[0.75, 0.5, -0.25])
    # ACI 7 adapts to light and dark CAD backgrounds. Avoid fixed black RGB.
    for name, color, weight in (
        ('PLOT', 1, 25), ('WALLS_EXTERIOR', 7, 50),
        ('WALLS_INTERIOR', 7, 35), ('ROOM_LABELS', 7, 25),
        ('ROOM_SIZES', 7, 18), ('ROOM_AREAS', 7, 13),
        ('DIMENSIONS', 7, 18), ('DIM_BUILDING', 7, 18),
        ('DIM_PLOT', 7, 18), ('DIM_CLEARANCES', 7, 13),
        ('DOORS', 7, 25), ('WINDOWS', 5, 25),
        ('FURNITURE', 8, 13), ('ANNOTATIONS', 7, 25),
    ):
        doc.layers.add(name, color=color, lineweight=weight)
    doc.layers.get('PLOT').dxf.linetype='DASHED_PLOT'
    style=doc.dimstyles.new(DIMSTYLE_NAME)
    # Coordinates are feet, not inches: decimal feet with an explicit suffix.
    for key, value in dict(dimtxt=.25, dimasz=.15, dimexo=.08,
                           dimexe=.10, dimdec=3, dimzin=8, dimtad=1,
                           dimscale=1, dimlunit=2, dimlfac=1, dimgap=.08,
                           dimpost='<> ft').items():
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
    # Merge contiguous collinear boundary segments on the same layer.
    # Never bridge an opening or merge across a layer transition.
    runs={}
    for (a,b),layers in edges.items():
        if len(layers)!=1: continue
        horizontal=a[1]==b[1]
        fixed=a[1] if horizontal else a[0]
        axis=0 if horizontal else 1
        runs.setdefault((layers[0],horizontal,fixed),[]).append((a[axis],b[axis]))
    for (layer,horizontal,fixed),spans in sorted(runs.items()):
        merged=[]
        for lo,hi in sorted(spans):
            if merged and lo==merged[-1][1]:
                merged[-1]=(merged[-1][0],hi)
            else:
                merged.append((lo,hi))
        for lo,hi in merged:
            a,b=((lo,fixed),(hi,fixed)) if horizontal else ((fixed,lo),(fixed,hi))
            msp.add_line(a,b,dxfattribs={'layer':layer})


def draw_dimension(msp,p1,p2,base,angle=0,*,layer="DIMENSIONS",text_scale=1.0):
    # Keep native editable DIMENSION entities; never replace measurements with text.
    override = {'dimtxt': .25 * text_scale, 'dimasz': .15 * text_scale,
                'dimgap': .08 * text_scale} if text_scale != 1.0 else {}
    dim=msp.add_linear_dim(base=base,p1=p1,p2=p2,angle=angle,dimstyle=DIMSTYLE_NAME,
                           override=override,dxfattribs={'layer':layer})
    dim.render()
    return dim.dimension


def draw_room(msp,room):
    x,z,w,l=(room[k] for k in ('x','z','width','length'))
    layer='ROOM_'+room['type'].upper()
    doc=msp.doc
    if layer not in doc.layers:
        doc.layers.add(layer,color=8,lineweight=9).off()
    draw_rectangle(msp,(x,z,x+w,z+l),layer)
    # Individual TEXT entities are editable and widely supported in LibreCAD.
    name = ' '.join(str(room.get('name') or room['id']).replace('_', ' ').replace('-', ' ').split()).title()
    lines = (name, f'{_format_feet(w)} x {_format_feet(l)} ft',
             f'{_format_feet(w*l)} sq ft')
    heights = (.40, .30, .25)
    offsets = (.46, 0, -.40)
    layers = ('ROOM_LABELS', 'ROOM_SIZES', 'ROOM_AREAS')
    # Reserve a strip along the left and bottom for clear-room dimensions.
    # Fit labels in the remaining rectangle; scale the entire stack uniformly.
    inset_x, inset_z = min(.65, w*.18), min(.65, l*.18)
    label_left, label_bottom = x+inset_x, z+inset_z
    available_w, available_l = w-inset_x, l-inset_z
    scale = min(1.0, available_w*.85/max(len(t)*h*.85 for t,h in zip(lines,heights)),
                available_l*.70/1.19)
    cx, cz = label_left+available_w/2, label_bottom+available_l/2
    for text, height, offset, text_layer in zip(lines, heights, offsets, layers):
        _center_text(msp, text, (cx, cz+offset*scale), height*scale, text_layer)
    dim_scale = min(1.0, w/4, l/4)
    draw_dimension(msp,(x,z),(x+w,z),(x,z+inset_z*.55),text_scale=dim_scale)
    draw_dimension(msp,(x,z),(x,z+l),(x+inset_x*.55,z),90,text_scale=dim_scale)


def _center_text(msp, text, point, height, layer):
    return msp.add_text(text, dxfattribs={'layer':layer, 'height':height, 'style':TEXT_STYLE_NAME}).set_placement(
        point, align=TextEntityAlignment.MIDDLE_CENTER)


def draw_site_annotations(msp, plot_width, plot_length, walls):
    """Dimension actual wall extents and plot, without changing geometry."""
    w, h = float(plot_width), float(plot_length)
    records = walls['walls']
    if records:
        x = min(r['bounds'][0] for r in records)
        z = min(r['bounds'][1] for r in records)
        X = max(r['bounds'][2] for r in records)
        Z = max(r['bounds'][3] for r in records)
        draw_dimension(msp,(x,Z),(X,Z),(x,h+1.5),layer='DIM_BUILDING')
        draw_dimension(msp,(X,z),(X,Z),(w+1.5,z),90,layer='DIM_BUILDING')
        # These are actual clear distances to plot edges, not regulatory setbacks.
        for a,b in ((0,x),(X,w)):
            if b-a > .01:
                draw_dimension(msp,(a,z),(b,z),(a,-1.5),layer='DIM_CLEARANCES')
        for a,b in ((0,z),(Z,h)):
            if b-a > .01:
                draw_dimension(msp,(x,a),(x,b),(-1.5,a),90,layer='DIM_CLEARANCES')
    draw_dimension(msp,(0,h),(w,h),(0,h+3.5),layer='DIM_PLOT')
    draw_dimension(msp,(w,0),(w,h),(w+3.5,0),90,layer='DIM_PLOT')
    # The geometry engine uses positive Z as north, mapped to DXF positive Y.
    draw_north_arrow(msp,(-4,h-3),size=2,rotation=0)
    _center_text(msp,'FLOOR PLAN - CONCEPTUAL',(w/2,-4),.55,'ANNOTATIONS')
    _center_text(msp,'Dimensions in feet',(w/2,-4.8),.34,'ANNOTATIONS')


def export_layout_dxf(plot_width,plot_length,rooms,output_path,*,walls_data=None,allowed_bounds=None):
    walls=walls_data if walls_data is not None else generate_walls(rooms,plot_width,plot_length,allowed_bounds=allowed_bounds)
    doc=configure_document(); msp=doc.modelspace()
    draw_rectangle(msp,(0,0,plot_width,plot_length),'PLOT')
    draw_wall_outlines(msp,walls)
    for room in rooms: draw_room(msp,room)
    draw_site_annotations(msp,plot_width,plot_length,walls)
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
