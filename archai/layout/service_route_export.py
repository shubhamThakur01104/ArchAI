"""Export conceptual route projections into a separate editable DXF."""
from pathlib import Path
from math import isfinite
import ezdxf

LAYERS={
    'cold_supply':('PL_SUPPLY_ROUTE',(13,71,161)),
    'soil':('PL_SOIL_ROUTE',(106,27,154)),
    'waste':('PL_WASTE_ROUTE',(27,94,32)),
    'supply_intent':('EL_SUPPLY_ROUTE',(156,76,0)),
    'control_intent':('EL_CONTROL_ROUTE',(0,96,100)),
}


def export_service_routes(base_path, output_path, reports, *, clashes=None):
    base,output=Path(base_path),Path(output_path)
    if base.resolve()==output.resolve() or output.exists():
        raise ValueError('Route output must be a new file')
    doc=ezdxf.readfile(base)
    if doc.units!=2:
        raise ValueError('Expected DXF in feet')
    msp=doc.modelspace()
    for name,rgb in [*LAYERS.values(),('MEP_CLASH',(183,28,28)),('MEP_NOTE',(33,33,33))]:
        if name in doc.layers:
            raise ValueError('Route layer already exists')
        layer=doc.layers.new(name,dxfattribs={'color':7,'lineweight':25})
        layer.rgb=rgb
    count=0
    for report in reports:
        for route in report['routes']:
            if route['status']!='routed':
                continue
            points=[tuple(map(float,p)) for p in route['points']]
            if not points or any(len(p)!=2 or not all(map(isfinite,p)) for p in points):
                raise ValueError('Invalid route geometry')
            if any(a[0]!=b[0] and a[1]!=b[1] for a,b in zip(points,points[1:])):
                raise ValueError('Nonorthogonal route')
            if len(set(points))<2:
                continue
            name,rgb=LAYERS[route['kind']]
            entity=msp.add_lwpolyline(points,dxfattribs={'layer':name})
            entity.rgb=rgb
            count+=1
    markers=0
    for finding in (clashes or {}).get('findings',[]):
        p=tuple(map(float,finding['nearest_points_ft'][0]))
        if len(p)!=2 or not all(map(isfinite,p)):
            raise ValueError('Invalid clash point')
        entity=msp.add_circle(p,.25,dxfattribs={'layer':'MEP_CLASH'})
        entity.rgb=(183,28,28)
        markers+=1
    from ezdxf import bbox
    ext=bbox.extents(msp)
    origin=(ext.extmin.x,ext.extmin.y-1) if ext.has_data else (0,-1)
    msp.add_text('CONCEPTUAL ROUTE PROJECTIONS - NOT FOR INSTALLATION',
                 dxfattribs={'layer':'MEP_NOTE','height':.25,'insert':origin})
    if doc.audit().errors:
        raise ValueError('DXF audit failed')
    doc.saveas(output)
    return dict(path=str(output),route_count=count,clash_marker_count=markers,
                conceptual=True,requires_engineering_review=True)
