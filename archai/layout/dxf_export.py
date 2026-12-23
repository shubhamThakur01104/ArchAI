"""Editable DXF rendering of validated clear-room and wall geometry (feet)."""
from pathlib import Path
from collections import Counter
import ezdxf
from ezdxf.enums import TextEntityAlignment
from archai.layout.architectural_symbols import draw_north_arrow
from archai.layout.wall_generator import generate_walls

DIMSTYLE_NAME = 'Standard'
TEXT_STYLE_NAME = 'Standard'


def _format_feet(value):
    """Match the dimension style's decimal-foot precision without float noise."""
    return f'{value:.3f}'.rstrip('0').rstrip('.')



def configure_document():
    doc = ezdxf.new('R2010')
    doc.units = ezdxf.units.FT
    doc.header['$QTEXTMODE'] = 0
    doc.header['$LWDISPLAY'] = True
    doc.styles.get(TEXT_STYLE_NAME).dxf.font = 'txt.shx'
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
        ('FURNITURE', 8, 18), ('ANNOTATIONS', 7, 25),
    ):
        doc.layers.add(name, color=color, lineweight=weight)
    doc.layers.get('PLOT').dxf.linetype='DASHED_PLOT'
    style=doc.dimstyles.get(DIMSTYLE_NAME)
    style.dxf.dimtxsty = TEXT_STYLE_NAME
    # Coordinates are feet, not inches: decimal feet with an explicit suffix.
    for key, value in dict(dimtxt=.40, dimasz=.20, dimexo=.08,
                           dimexe=.10, dimdec=3, dimzin=8, dimtad=1,
                           dimscale=1, dimlunit=2, dimlfac=1, dimgap=.08, dimdsep=46,
                           dimpost='<>').items():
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
    override = {'dimtxt': .40 * text_scale, 'dimasz': .20 * text_scale,
                'dimgap': .08 * text_scale} if text_scale != 1.0 else {}
    dim=msp.add_linear_dim(base=base,p1=p1,p2=p2,angle=angle,dimstyle=DIMSTYLE_NAME,
                           override=override,dxfattribs={'layer':layer})
    # LibreCAD may regenerate native dimensions instead of using their block.
    # Supply a plain numeric override, avoiding CAD-specific suffix formatting.
    dim.dimension.dxf.text = '<> ft'
    dim.render()
    # Preserve native dimensions, using simple TEXT in their rendered blocks.
    block = msp.doc.blocks.get(dim.dimension.dxf.geometry)
    for label in list(block.query('MTEXT')):
        text = label.plain_text()
        if '\n' in text:
            continue
        block.add_text(text, dxfattribs={
            'height': label.dxf.char_height, 'rotation': label.get_rotation(),
            'style': TEXT_STYLE_NAME, 'layer': label.dxf.layer,
        }).set_placement(label.dxf.insert, align=TextEntityAlignment.MIDDLE_CENTER)
        block.delete_entity(label)
    return dim.dimension


def draw_room(msp,room,*,obstacles=()):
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
    heights = (.60, .45, .40)
    offsets = (.72, 0, -.62)
    layers = ('ROOM_LABELS', 'ROOM_SIZES', 'ROOM_AREAS')
    # Search clear annotation space without moving any physical geometry.
    def clear(box, blocked):
        a,b,A,B=box
        return (x+.12<=a and z+.12<=b and A<=x+w-.12 and B<=z+l-.12
                and not any(a<q[2] and A>q[0] and b<q[3] and B>q[1] for q in blocked))
    blocked=list(obstacles)
    # Prefer a complete clear dimension strip; omit redundant native room
    # dimensions if no strip fits (the exact size remains in the label).
    dim_scale=min(1.0,w/4,l/4)
    for vertical in (False,True):
        # A horizontal and a vertical dimension may cross at their ends;
        # keep furniture obstacles separate from annotation strips.
        physical_obstacles = list(obstacles)
        for offset in (.65,1.0,1.5):
            for far in (False,True):
                pos=(x+w-offset if far else x+offset) if vertical else (z+l-offset if far else z+offset)
                band=(pos-.18,z+.12,pos+.65*dim_scale,z+l-.12) if vertical else (x+.12,pos-.18,x+w-.12,pos+.65*dim_scale)
                if not clear(band,physical_obstacles): continue
                if vertical:
                    edge=x+w if far else x
                    draw_dimension(msp,(edge,z),(edge,z+l),(pos,z),90,text_scale=dim_scale)
                else:
                    edge=z+l if far else z
                    draw_dimension(msp,(x,edge),(x+w,edge),(x,pos),text_scale=dim_scale)
                blocked.append(band)
                break
            else: continue
            break
        else:
            # Preserve both measurements even when furniture fills the strip.
            if vertical:
                draw_dimension(msp,(x,z),(x,z+l),(x+.35,z),90,text_scale=dim_scale)
                blocked.append((x,z,x+.9,z+l))
            else:
                draw_dimension(msp,(x,z+l),(x+w,z+l),(x,z+l-.35),text_scale=dim_scale)
                blocked.append((x,z+l-.9,x+w,z+l))
    # Use conservative text envelopes and a bounded fractional grid.
    for scale in (1.0,.85,.70,.55,.45,.35):
        half_w=max(len(t)*h*.85 for t,h in zip(lines,heights))*scale/2+.12
        half_h=1.08*scale+.12
        candidates=[]
        for i in range(1,20):
            for j in range(1,20):
                cx,cz=x+w*i/20,z+l*j/20
                if clear((cx-half_w,cz-half_h,cx+half_w,cz+half_h),blocked):
                    candidates.append(((cx-x-w/2)**2+(cz-z-l/2)**2,cx,cz))
        if candidates:
            _,cx,cz=min(candidates)
            break
    else:
        # Keep room identity inside its own room; a crowded annotation
        # is preferable to a misleading label in another space.
        scale=min(.35,w/12,l/6)
        cx,cz=x+w/2,z+l/2
    for text,height,offset,text_layer in zip(lines,heights,offsets,layers):
        _center_text(msp,text,(cx,cz+offset*scale),height*scale,text_layer)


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
        # Keep building dimensions local to the measured wall faces.
        draw_dimension(msp,(x,Z),(X,Z),(x,Z+1.0),layer='DIM_BUILDING')
        draw_dimension(msp,(X,z),(X,Z),(X+1.0,z),90,layer='DIM_BUILDING')
        # Clearance measurements are optional diagnostics, not default annotations.
    draw_dimension(msp,(0,h),(w,h),(0,h+2.5),layer='DIM_PLOT')
    draw_dimension(msp,(w,0),(w,h),(w+2.5,0),90,layer='DIM_PLOT')
    # The geometry engine uses positive Z as north, mapped to DXF positive Y.
    draw_north_arrow(msp,(-4,h-3),size=2,rotation=0)
    _center_text(msp,'FLOOR PLAN - CONCEPTUAL',(w/2,-4),.55,'ANNOTATIONS')
    _center_text(msp,'Dimensions in feet',(w/2,-4.8),.34,'ANNOTATIONS')


def export_layout_dxf(plot_width,plot_length,rooms,output_path,*,walls_data=None,allowed_bounds=None,annotation_obstacles=(),site_polygon=None):
    walls=walls_data if walls_data is not None else generate_walls(rooms,plot_width,plot_length,allowed_bounds=allowed_bounds)
    doc=configure_document(); msp=doc.modelspace()
    if site_polygon is None:
        draw_rectangle(msp,(0,0,plot_width,plot_length),'PLOT')
    else:
        msp.add_lwpolyline(site_polygon.vertices,close=True,dxfattribs={'layer':'PLOT'})
    draw_wall_outlines(msp,walls)
    for room in rooms: draw_room(msp,room,obstacles=annotation_obstacles)
    if site_polygon is None:
        draw_site_annotations(msp,plot_width,plot_length,walls)
    else:
        _center_text(msp,'SURVEY PLOT - CONCEPTUAL',(plot_width/2,-4),.55,'ANNOTATIONS')
        _center_text(msp,f'Plot area: {site_polygon.area_sqft:.2f} sq ft',(plot_width/2,-4.8),.34,'ANNOTATIONS')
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
    for dim in msp.query('DIMENSION'):
        if dim.dxf.dimstyle not in doc.dimstyles:
            errors.append('Missing dimension style: '+dim.dxf.dimstyle)
        if not dim.dxf.geometry or dim.dxf.geometry not in doc.blocks:
            errors.append('Missing dimension geometry block')
    for label in msp.query('TEXT MTEXT'):
        if label.dxf.style not in doc.styles:
            errors.append('Missing text style: '+label.dxf.style)
    if doc.audit().errors: errors.append('DXF audit errors')
    return dict(valid=not errors,errors=errors,room_count=len(actual),plot_found=plot_found)
