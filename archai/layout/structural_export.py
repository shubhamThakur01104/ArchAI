"""Separate editable structural overlay; no engineering certification."""
from pathlib import Path
import ezdxf


def export_structural_dxf(base_path,output_path,structure):
    source,target=Path(base_path),Path(output_path)
    if source.resolve()==target.resolve() or target.exists(): raise ValueError('Use a new output path')
    doc=ezdxf.readfile(source)
    if doc.units!=2: raise ValueError('Expected DXF in feet')
    msp=doc.modelspace()
    layers={'ST_COLUMN':1,'ST_BEAM':5,'ST_SLAB':4,'ST_OPENING':6,'ST_FOOTING':3,'ST_GRID':8,'ST_LABEL':7}
    for name,color in layers.items():
        if name in doc.layers: raise ValueError('Structural overlay already exists')
        doc.layers.add(name,color=color)
    def rect(b,layer):
        x,z,X,Z=b
        msp.add_lwpolyline([(x,z),(X,z),(X,Z),(x,Z)],close=True,dxfattribs={'layer':layer})
    def label(p,s): msp.add_text(s,dxfattribs={'layer':'ST_LABEL','height':.22,'insert':p})
    slab=structure['slab']; x,z,X,Z=slab['bounds']
    rect(slab['bounds'],'ST_SLAB')
    for b in slab['openings']: rect(b,'ST_OPENING')
    for u in structure['grid']['x']: msp.add_line((u,z),(u,Z),dxfattribs={'layer':'ST_GRID'})
    for v in structure['grid']['z']: msp.add_line((x,v),(X,v),dxfattribs={'layer':'ST_GRID'})
    for key,layer in [('footings','ST_FOOTING'),('beams','ST_BEAM'),('columns','ST_COLUMN')]:
        for member in structure[key]:
            rect(member['bounds'],layer); label(member['bounds'][:2],member['id'])
    label((x,z-1),'CONCEPTUAL STRUCTURAL GEOMETRY - NOT FOR CONSTRUCTION')
    if structure['issues']: label((x,z-1.5),'UNRESOLVED GEOMETRY CONFLICTS - SEE REPORT')
    if doc.audit().errors: raise ValueError('DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True); doc.saveas(target)
    return str(target)
