"""Export a separate editable conceptual electrical overlay on an architectural DXF."""
from pathlib import Path
from math import isfinite
import ezdxf
from archai.layout.service_assets import ServiceAssetRenderer


def export_electrical_dxf(base_path, output_path, fixtures, network, *, show_associations=False):
    """Preserve the source drawing. Dashed associations are logical, never cable routes."""
    source, target = Path(base_path), Path(output_path)
    if source.resolve() == target.resolve():
        raise ValueError('Electrical output must differ from architectural source')
    if target.exists():
        raise FileExistsError(target)
    doc = ezdxf.readfile(source)
    if doc.units != 2:
        raise ValueError('Expected architectural DXF in feet')
    msp = doc.modelspace()
    fixtures = list(fixtures)
    board = network['board']
    points = {board['id']: tuple(board['origin'])}
    for f in fixtures:
        if f['id'] in points or f['kind'] not in ('light','fan','switch','socket'):
            raise ValueError('Duplicate ID or unsupported fixture')
        points[f['id']] = tuple(f['origin'])
    if any(len(p)!=2 or not all(map(isfinite,p)) for p in points.values()):
        raise ValueError('Invalid fixture coordinates')
    for a in network['associations']:
        if a['source'] not in points or a['target'] not in points or a['kind'] not in ('control_intent','supply_intent'):
            raise ValueError('Invalid logical association')
    layers = {'EL_LIGHT':2,'EL_FAN':4,'EL_SWITCH':3,'EL_SOCKET':5,'EL_BOARD':6,'EL_LABEL':7,'EL_CONTROL_INTENT':3,'EL_SUPPLY_INTENT':8}
    for name,color in layers.items():
        if name in doc.layers: raise ValueError(f'Electrical overlay already present: {name}')
        doc.layers.add(name,color=color,lineweight=18)
    if 'EL_INTENT_DASH' not in doc.linetypes:
        doc.linetypes.add('EL_INTENT_DASH',pattern=[.6,.4,-.2],description='Logical association only')
    renderer = ServiceAssetRenderer(doc)
    for f in fixtures:
        p=points[f['id']]; size=float(f.get('size',.6))
        renderer.electrical(f, size, 'EL_'+f['kind'].upper())
        msp.add_text(str(f['id']),dxfattribs={'layer':'EL_LABEL','height':.18,'insert':(p[0]+size/2+.08,p[1]+.1)})
    x,z=points[board['id']]
    msp.add_lwpolyline([(x-.4,z-.25),(x+.4,z-.25),(x+.4,z+.25),(x-.4,z+.25)],close=True,dxfattribs={'layer':'EL_BOARD'})
    msp.add_text('DB (concept)',dxfattribs={'layer':'EL_LABEL','height':.2,'insert':(x+.5,z)})
    if show_associations:
        for a in network['associations']:
            layer='EL_CONTROL_INTENT' if a['kind']=='control_intent' else 'EL_SUPPLY_INTENT'
            msp.add_line(points[a['source']],points[a['target']],dxfattribs={'layer':layer,'linetype':'EL_INTENT_DASH'})
    # Put the warning outside the architectural drawing extent.
    from ezdxf import bbox
    ext=bbox.extents(msp)
    anchor=(ext.extmin.x,ext.extmin.y-1) if ext.has_data else (0,-1)
    msp.add_text('CONCEPTUAL ELECTRICAL PLAN - NOT FOR INSTALLATION',dxfattribs={'layer':'EL_LABEL','height':.3,'insert':anchor})
    if show_associations:
        msp.add_text('DASHED LINES = LOGICAL ASSOCIATIONS, NOT WIRING',dxfattribs={'layer':'EL_LABEL','height':.25,'insert':(anchor[0],anchor[1]-.5)})
    if doc.audit().errors: raise ValueError('DXF audit failed')
    target.parent.mkdir(parents=True,exist_ok=True)
    doc.saveas(target)
    return dict(asset_rendering=renderer.report(),path=str(target),fixture_count=len(fixtures),association_count=len(network['associations']) if show_associations else 0,conceptual=True,requires_engineering_review=True)
