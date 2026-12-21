"""Editable conceptual plumbing overlay; never overwrite architectural source."""
from pathlib import Path
import ezdxf
from ezdxf import bbox
from archai.layout.service_assets import ServiceAssetRenderer


def export_plumbing_dxf(base_path, output_path, placed, network, *, show_associations=False):
    source,target=Path(base_path),Path(output_path)
    if source.resolve()==target.resolve() or target.exists(): raise ValueError('Choose a new output path')
    doc=ezdxf.readfile(source)
    if doc.units!=2: raise ValueError('Expected feet')
    m=doc.modelspace(); placed=list(placed)
    layers={'PL_FIXTURE':7,'PL_TANK':174,'PL_DRAIN':214,'PL_SUPPLY_INTENT':174,'PL_SOIL_INTENT':214,'PL_WASTE_INTENT':94,'PL_LABEL':7}
    for name,color in layers.items():
        if name in doc.layers: raise ValueError('Plumbing overlay already exists')
        layer = doc.layers.add(name,color=color,lineweight=25)
        rgb = {'PL_TANK':(13,71,161),'PL_DRAIN':(106,27,154),'PL_SUPPLY_INTENT':(13,71,161),'PL_SOIL_INTENT':(106,27,154),'PL_WASTE_INTENT':(27,94,32)}.get(name)
        if rgb: layer.rgb = rgb
    if 'PL_INTENT_DASH' not in doc.linetypes: doc.linetypes.add('PL_INTENT_DASH',pattern=[.6,.4,-.2])
    nodes={n['id']:n for n in network['nodes']}
    if len(nodes)!=len(network['nodes']): raise ValueError('Duplicate network node')
    def label(p,s): m.add_text(str(s),dxfattribs={'layer':'PL_LABEL','height':.2,'insert':p})
    renderer = ServiceAssetRenderer(doc)
    for f in placed:
        if f['id'] not in nodes: raise ValueError('Missing fixture node')
        if not f.get('reused_architectural_fixture'):
            renderer.plumbing(f, 'PL_FIXTURE')
        # Existing fixture geometry is retained; avoid labels over its center.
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
    return dict(asset_rendering=renderer.report(),path=str(target),conceptual=True,requires_engineering_review=True)
