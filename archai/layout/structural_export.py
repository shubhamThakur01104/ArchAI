"""Separate editable structural overlay; no engineering certification."""
from pathlib import Path
import ezdxf


def export_structural_dxf(base_path,output_path,structure, *, storey_label=None, review_notes=()):
    source,target=Path(base_path),Path(output_path)
    if source.resolve()==target.resolve() or target.exists(): raise ValueError('Use a new output path')
    doc=ezdxf.readfile(source)
    if doc.units!=2: raise ValueError('Expected DXF in feet')
    msp=doc.modelspace()
    layers={'ST_COLUMN':1,'ST_BEAM':5,'ST_SLAB':4,'ST_OPENING':6,'ST_FOOTING':3,'ST_GRID':8,'ST_LABEL':7}
    rgb={'ST_COLUMN':(110,35,20),'ST_BEAM':(21,67,130),'ST_SLAB':(0,90,100),'ST_OPENING':(120,35,120),'ST_FOOTING':(25,90,40),'ST_GRID':(100,100,100),'ST_LABEL':(30,30,30)}
    for name,color in layers.items():
        if name in doc.layers: raise ValueError('Structural overlay already exists')
        doc.layers.add(name,color=color).rgb=rgb[name]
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
    notes=list(review_notes)
    if storey_label is not None: notes.insert(0,str(storey_label))
    if len(notes)>20 or any(not isinstance(n,str) or len(n)>180 or '\n' in n or '\r' in n for n in notes):
        raise ValueError('Invalid drawing review notes')
    for i,n in enumerate(notes): label((x,z-2-i*.45),n)
    if doc.audit().errors: raise ValueError('DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True); doc.saveas(target)
    return str(target)
