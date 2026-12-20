"""Editable conceptual plumbing overlay; never overwrite architectural source."""
from pathlib import Path
import ezdxf
from ezdxf import bbox
from archai.layout.architectural_symbols import draw_plumbing


def export_plumbing_dxf(base_path, output_path, placed, network, *, show_associations=False):
    source,target=Path(base_path),Path(output_path)
    if source.resolve()==target.resolve() or target.exists(): raise ValueError('Choose a new output path')
    doc=ezdxf.readfile(source)
    if doc.units!=2: raise ValueError('Expected feet')
    m=doc.modelspace(); placed=list(placed)
    layers={'PL_FIXTURE':7,'PL_TANK':5,'PL_DRAIN':3,'PL_SUPPLY_INTENT':5,'PL_SOIL_INTENT':6,'PL_WASTE_INTENT':3,'PL_LABEL':7}
    for name,color in layers.items():
        if name in doc.layers: raise ValueError('Plumbing overlay already exists')
        doc.layers.add(name,color=color)
    if 'PL_INTENT_DASH' not in doc.linetypes: doc.linetypes.add('PL_INTENT_DASH',pattern=[.6,.4,-.2])
    nodes={n['id']:n for n in network['nodes']}
    if len(nodes)!=len(network['nodes']): raise ValueError('Duplicate network node')
    def label(p,s): m.add_text(str(s),dxfattribs={'layer':'PL_LABEL','height':.2,'insert':p})
    for f in placed:
        if f['id'] not in nodes: raise ValueError('Missing fixture node')
        before={e.dxf.handle for e in m}
        draw_plumbing(m,**f['symbol'])
        for e in m:
            if e.dxf.handle not in before: e.dxf.layer='PL_FIXTURE'
        label(nodes[f['id']]['origin'],f['id'])
    for n in nodes.values():
        if n['kind'] in ('tank','drain_endpoint'):
            x,z=n['origin']; layer='PL_TANK' if n['kind']=='tank' else 'PL_DRAIN'
            m.add_circle((x,z),.4,dxfattribs={'layer':layer})
            label((x+.5,z),n['kind']+' (concept)')
    if show_associations:
        for a in network['associations']:
            layer={'cold_supply_intent':'PL_SUPPLY_INTENT','soil_intent':'PL_SOIL_INTENT','waste_intent':'PL_WASTE_INTENT'}[a['kind']]
            m.add_line(nodes[a['source']]['origin'],nodes[a['target']]['origin'],dxfattribs={'layer':layer,'linetype':'PL_INTENT_DASH'})
    ext=bbox.extents(m); p=(ext.extmin.x,ext.extmin.y-1) if ext.has_data else (0,-1)
    label(p,'CONCEPTUAL PLUMBING - NOT FOR INSTALLATION; DASHES ARE NOT PIPE ROUTES')
    if doc.audit().errors: raise ValueError('DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True); doc.saveas(target)
    return dict(path=str(target),conceptual=True,requires_engineering_review=True)
