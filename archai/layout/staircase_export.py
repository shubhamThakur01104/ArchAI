"""Draw editable stair plan symbols on a supplied DXF modelspace."""
from math import cos,sin,radians

def draw_stair(msp, stair, *, layer='STAIRS'):
    doc=msp.doc
    if layer not in doc.layers: doc.layers.add(layer,color=7)
    attrs={'layer':layer}; entities=[]
    for f in stair['flights']:
        x,z=f['origin']; a=radians(f['rotation']); c,s=cos(a),sin(a)
        def p(u,v): return (x+c*u-s*v,z+s*u+c*v)
        r,w=f['run_ft'],f['width_ft']
        entities.append(msp.add_lwpolyline([p(0,0),p(r,0),p(r,w),p(0,w)],close=True,dxfattribs=attrs))
        for i in range(1,f['risers']-1):
            u=i*stair['tread_ft']; entities.append(msp.add_line(p(u,0),p(u,w),dxfattribs=attrs))
        entities.append(msp.add_line(p(0,w/2),p(r,w/2),dxfattribs=attrs))
        for v in (w*.35,w*.65): entities.append(msp.add_line(p(r,w/2),p(max(0,r-.4),v),dxfattribs=attrs))
        entities.append(msp.add_text('UP',dxfattribs={**attrs,'height':.2,'insert':p(r/2,w*.65)}))
    for x,z,X,Z in stair['landings']:
        entities.append(msp.add_lwpolyline([(x,z),(X,z),(X,Z),(x,Z)],close=True,dxfattribs=attrs))
    return entities

def export_floor_stairs(base_path, output_path, building, floor_id):
    from pathlib import Path
    import ezdxf
    source,target=Path(base_path),Path(output_path)
    if source.resolve()==target.resolve() or target.exists(): raise ValueError('Output must be a new file')
    if floor_id not in building['reservations']: raise ValueError('Unknown floor')
    doc=ezdxf.readfile(source)
    if doc.units!=2: raise ValueError('Expected feet')
    msp=doc.modelspace()
    for s in building['stairs']:
        if s['lower']==floor_id: draw_stair(msp,s['geometry'])
        if s['upper']==floor_id:
            layer='STAIR_OPENINGS'
            if layer not in doc.layers: doc.layers.add(layer,color=7)
            x,z,X,Z=s['geometry']['bounds']; msp.add_lwpolyline([(x,z),(X,z),(X,Z),(x,Z)],close=True,dxfattribs={'layer':layer})
    if doc.audit().errors: raise ValueError('DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True); doc.saveas(target)
    return str(target)
