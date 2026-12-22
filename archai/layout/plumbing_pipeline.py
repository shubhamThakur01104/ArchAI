"""Compose plumbing placement, logical connectivity and optional CAD export."""
from archai.layout.plumbing_placement import place_plumbing
from archai.layout.plumbing_network import build_plumbing_network


def build_plumbing_plan(report, plot_width, plot_length, requests, *, tank_location, drain_location, tank_level='unspecified', placement_options=None, base_path=None, output_path=None, show_associations=False, plot_geometry=None, fixture_ports=None, supply_routing=None, drainage_routing=None):
    if (base_path is None)!=(output_path is None): raise ValueError('Provide both export paths or neither')
    furniture=list(report['furniture']['placed'])
    requests=list(requests)
    if len({q['id'] for q in requests}) != len(requests):
        raise ValueError('Duplicate fixture IDs')
    reused=[]; remaining=[]; used=set()
    for q in requests:
        kind=q['kind']
        match_kind={'sink':'basin','kitchen_sink':'kitchen_counter'}.get(kind,kind)
        candidates=[f for f in furniture if f['room_id']==q['room_id']
                    and f['symbol']['kind']==match_kind and f['id'] not in used]
        if not candidates:
            remaining.append(q); continue
        f=candidates[0]; used.add(f['id'])
        symbol=dict(f['symbol']); bounds=tuple(f['bounds'])
        if kind=='kitchen_sink':
            # Match the sink drawn inside the existing procedural counter.
            from math import cos,sin,radians
            w,l=symbol['width'],symbol['length']
            a=radians(symbol['rotation']); x,y=symbol['origin']
            corners=[(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a))
                     for u in (.08*w,.40*w) for v in (.15*l,.85*l)]
            bounds=(min(p[0] for p in corners),min(p[1] for p in corners),
                    max(p[0] for p in corners),max(p[1] for p in corners))
        symbol['kind']='sink' if kind in ('sink','kitchen_sink') else kind
        reused.append(dict(id=q['id'],room_id=q['room_id'],kind=kind,
                           bounds=bounds,symbol=symbol,
                           reused_architectural_fixture=True,source_fixture_id=f['id']))
    placement=place_plumbing(report['rooms'],remaining,openings=report['openings'],furniture=furniture,**(placement_options or {}))
    placement['placed']=reused+placement['placed']
    placement['limitations'].append('Reused architectural fixtures retain existing geometry; approach and requested size require review')
    placement['reused_count']=len(reused)
    network=build_plumbing_network(placement['placed'],plot_width,plot_length,tank_location=tank_location,drain_location=drain_location,tank_level=tank_level,plot_geometry=plot_geometry,fixture_ports=fixture_ports)
    result=dict(placement=placement,network=network,conceptual=True,requires_engineering_review=True,requires_review=True,issues=[f'Unplaced fixture: {fid}' for fid in placement['unplaced']],export=None)
    if supply_routing is not None:
        from archai.layout.plumbing_network import plan_supply_routes
        result['supply_routing']=plan_supply_routes(network,**supply_routing)
    if drainage_routing is not None:
        from archai.layout.plumbing_network import plan_drainage_routes
        result['drainage_routing']=plan_drainage_routes(network,**drainage_routing)
    if output_path is not None:
        from archai.layout.plumbing_export import export_plumbing_dxf
        result['export']=export_plumbing_dxf(base_path,output_path,placement['placed'],network,show_associations=show_associations)
    return result
