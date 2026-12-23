"""Browser preview using the same CAD primitives as ArchAI's DXF renderer."""
from pathlib import Path
from math import cos, sin, radians, isfinite
from html import escape
import xml.etree.ElementTree as ET
import ezdxf
from archai.layout.architectural_symbols import draw_door, draw_window, draw_furniture, draw_north_arrow


def render_svg(plot_width, plot_length, rooms, walls_data, *, furniture=(), north_rotation=None):
    w,h=float(plot_width),float(plot_length)
    if not all(isfinite(v) and v>0 for v in (w,h)): raise ValueError('Invalid plot dimensions')
    root=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',viewBox=f'-2 -2 {w+4:g} {h+4:g}',role='img')
    ET.SubElement(root,'title').text='ArchAI floor plan (feet)'
    def add(parent,tag,**attrs): return ET.SubElement(parent,tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})
    def group(name,**attrs): return add(root,'g',id=name,**attrs)
    def rect(g,b,**attrs):
        x,z,X,Z=b; return add(g,'rect',x=x,y=h-Z,width=X-x,height=Z-z,**attrs)
    def line(g,a,b,**attrs): return add(g,'line',x1=a[0],y1=h-a[1],x2=b[0],y2=h-b[1],**attrs)
    def label(g,x,z,value,size=.32):
        add(g,'text',x=x,y=h-z,font_size=size,text_anchor='middle',fill='#263238',font_family='Arial,sans-serif').text=str(value)
    rect(root,(0,0,w,h),fill='#fff',stroke='#b45309',stroke_width=.06,stroke_dasharray='.4 .2')
    floors=group('rooms'); labels=group('labels'); dims=group('dimensions',stroke='#76518b',stroke_width=.035)
    for r in rooms:
        x,z,a,b=(float(r[k]) for k in ('x','z','width','length'))
        if not all(map(isfinite,(x,z,a,b))) or min(a,b)<=0: raise ValueError('Invalid room')
        rect(floors,(x,z,x+a,z+b),fill='#f2f5f7')
        label(labels,x+a/2,z+b/2+.35,r['id']); label(labels,x+a/2,z+b/2-.15,f'{a:g} × {b:g} ft · {a*b:g} ft²',.26)
        line(dims,(x,z+.45),(x+a,z+.45)); line(dims,(x+.45,z),(x+.45,z+b))
        for u in (x,x+a): line(dims,(u,z+.32),(u,z+.58))
        for v in (z,z+b): line(dims,(x+.32,v),(x+.58,v))
        label(labels,x+a/2,z+.65,f'{a:g} ft',.24); label(labels,x+.85,z+b/2,f'{b:g} ft',.24)
    walls=group('walls')
    for r in walls_data['walls']: rect(walls,r['bounds'],fill='#263238' if r['kind']=='exterior' else '#52616b')
    doc=ezdxf.new(); m=doc.modelspace()
    for o in walls_data.get('openings',[]):
        args=dict(origin=o['origin'],width=o['width_ft'],wall_thickness=o['wall_thickness'],rotation=o['rotation'])
        if o['kind']=='door': draw_door(m,**args,kind=o.get('style','single'),swing=o.get('swing',1),hinge=o.get('hinge','left'))
        elif o['kind']=='window': draw_window(m,**args,kind=o.get('style','fixed'))
        else: raise ValueError('Unknown opening kind')
    for f in furniture: draw_furniture(m,**f)
    if north_rotation is not None: draw_north_arrow(m,(w-1,h-4),size=2,rotation=north_rotation)
    colors={'DOORS':'#334155','WINDOWS':'#0284c7','FURNITURE':'#64748b','ANNOTATIONS':'#334155'}
    symbols=group('symbols',fill='none',stroke_width=.055,stroke_linejoin='round')
    for e in m:
        color=colors[e.dxf.layer]; typ=e.dxftype()
        if typ=='LINE': line(symbols,e.dxf.start,e.dxf.end,stroke=color)
        elif typ=='LWPOLYLINE':
            pts=' '.join(f'{x:g},{h-y:g}' for x,y in e.get_points('xy')); add(symbols,'polygon' if e.closed else 'polyline',points=pts,stroke=color)
        elif typ=='CIRCLE': add(symbols,'circle',cx=e.dxf.center.x,cy=h-e.dxf.center.y,r=e.dxf.radius,stroke=color)
        elif typ=='ARC':
            c=e.dxf.center; r=e.dxf.radius; a,b=e.dxf.start_angle,e.dxf.end_angle
            p=lambda t:(c.x+r*cos(radians(t)),h-c.y-r*sin(radians(t)))
            x,y=p(a); X,Y=p(b); large=int((b-a)%360>180)
            add(symbols,'path',d=f'M {x:g} {y:g} A {r:g} {r:g} 0 {large} 0 {X:g} {Y:g}',stroke=color)
        elif typ=='TEXT': label(symbols,e.dxf.insert.x,e.dxf.insert.y,e.dxf.text,e.dxf.height)
        else: raise ValueError(f'Unsupported CAD entity: {typ}')
    label(root,w/2,-1,f'Plot: {w:g} × {h:g} ft',.4)
    return ET.tostring(root,encoding='unicode')


def export_layout_svg(plot_width,plot_length,rooms,walls_data,output_path,**kwargs):
    svg=render_svg(plot_width,plot_length,rooms,walls_data,**kwargs)
    path=Path(output_path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(svg,encoding='utf-8'); return path


def export_layout_html(plot_width,plot_length,rooms,walls_data,output_path,**kwargs):
    svg=render_svg(plot_width,plot_length,rooms,walls_data,**kwargs)
    html='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ArchAI preview</title><style>body{font:16px system-ui;background:#eef2f5;color:#263238;margin:24px}main{max-width:1000px;margin:auto}svg{width:100%;height:auto;background:white;border:1px solid #ccd5df}label{display:inline-block;margin:0 12px 12px 0}</style><main><h1>ArchAI floor plan</h1><p>Geometry preview · feet · not a construction drawing</p>'''
    for name in ('rooms','walls','symbols','labels','dimensions'):
        html+=f'<label><input type="checkbox" checked onchange="document.getElementById(\'{name}\').style.display=this.checked?\'\':\'none\'">{escape(name.title())}</label>'
    path=Path(output_path); path.parent.mkdir(parents=True,exist_ok=True); path.write_text(html+svg+'</main></html>',encoding='utf-8'); return path
