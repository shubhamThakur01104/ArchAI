"""Compose plumbing placement, logical connectivity and optional CAD export."""
from archai.layout.plumbing_placement import place_plumbing
from archai.layout.plumbing_network import build_plumbing_network


def build_plumbing_plan(report, plot_width, plot_length, requests, *, tank_location, drain_location, tank_level='unspecified', placement_options=None, base_path=None, output_path=None, show_associations=False):
    if (base_path is None)!=(output_path is None): raise ValueError('Provide both export paths or neither')
    placement=place_plumbing(report['rooms'],requests,openings=report['openings'],furniture=report['furniture']['placed'],**(placement_options or {}))
    network=build_plumbing_network(placement['placed'],plot_width,plot_length,tank_location=tank_location,drain_location=drain_location,tank_level=tank_level)
    result=dict(placement=placement,network=network,conceptual=True,requires_engineering_review=True,requires_review=True,issues=[f'Unplaced fixture: {fid}' for fid in placement['unplaced']],export=None)
    if output_path is not None:
        from archai.layout.plumbing_export import export_plumbing_dxf
        result['export']=export_plumbing_dxf(base_path,output_path,placement['placed'],network,show_associations=show_associations)
    return result
