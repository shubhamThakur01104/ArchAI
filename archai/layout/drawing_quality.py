"""Transparent drawing diagnostics, not a building-code or ventilation assessment."""
from math import isfinite


def evaluate_drawing(report, plot_width, plot_length, *, window_required=()):
    if not all(isfinite(v) and v > 0 for v in (plot_width, plot_length)):
        raise ValueError('Invalid plot dimensions')
    rooms = report['rooms']
    areas = {r['id']: r['width'] * r['length'] for r in rooms}
    if len(areas) != len(rooms) or not areas or any(not isfinite(a) or a <= 0 for a in areas.values()):
        raise ValueError('Invalid room areas')
    required = set(window_required)
    if not required <= areas.keys():
        raise ValueError('Unknown window-required room')
    windows = {rid: 0.0 for rid in areas}
    furniture = {rid: 0.0 for rid in areas}
    for o in report['openings']:
        if o['kind'] == 'window':
            windows[o['room_id']] += o['width_ft']
    for f in report['furniture']['placed']:
        x,z,X,Z = f['bounds']
        furniture[f['room_id']] += (X-x)*(Z-z)
    missing = sorted(r for r in required if windows[r] <= 0)
    issues = []
    if missing: issues.append('Required windows missing')
    if report['collisions']: issues.append('Potential door collisions')
    if report['furniture']['unplaced']: issues.append('Requested furniture unplaced')
    if not report['dxf_check']['valid']: issues.append('DXF verification failed')
    if not any(o['kind']=='door' and o['id']=='main_entrance' for o in report['openings']):
        issues.append('Main entrance missing')
    return dict(clear_room_area_ft2=sum(areas.values()), clear_room_plot_ratio=sum(areas.values())/(plot_width*plot_length), rooms={r:dict(area_ft2=a, furniture_area_ft2=furniture[r], unoccupied_area_ft2=a-furniture[r], window_width_ft=windows[r]) for r,a in areas.items()}, missing_required_windows=missing, issues=issues, requires_review=bool(issues), limitations=['Unoccupied area is not continuous walking space','Window width is not glazing area or ventilation performance','No building-code certification'])
