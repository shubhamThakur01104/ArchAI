"""Logical plumbing connectivity in feet; no hydraulic or structural design."""
from math import isfinite


def build_plumbing_network(placed, plot_width, plot_length, *, tank_location, drain_location, tank_level='unspecified'):
    """Require designer-selected endpoints; validate plan coordinates only."""
    if not all(isfinite(v) and v > 0 for v in (plot_width, plot_length)):
        raise ValueError('Invalid plot')
    def point(p):
        x,z=map(float,p)
        if not all(map(isfinite,(x,z))) or not (0<=x<=plot_width and 0<=z<=plot_length):
            raise ValueError('Endpoint outside plot')
        return (x,z)
    if tank_level not in ('roof','ground','underground','unspecified'):
        raise ValueError('Unknown tank level')
    nodes=[dict(id='system:tank',kind='tank',origin=point(tank_location),level=tank_level),dict(id='system:drain',kind='drain_endpoint',origin=point(drain_location))]
    edges=[]; ids={n['id'] for n in nodes}
    for f in placed:
        fid=f['id']; kind=f['kind']
        if fid in ids or kind not in ('toilet','sink','shower','kitchen_sink'):
            raise ValueError('Duplicate ID or unknown fixture')
        ids.add(fid); x,z,X,Z=f['bounds']
        if not all(map(isfinite,(x,z,X,Z))) or X<=x or Z<=z: raise ValueError('Invalid fixture bounds')
        nodes.append(dict(id=fid,kind=kind,room_id=f['room_id'],origin=point(((x+X)/2,(z+Z)/2))))
        edges.append(dict(source='system:tank',target=fid,kind='cold_supply_intent'))
        edges.append(dict(source=fid,target='system:drain',kind='soil_intent' if kind=='toilet' else 'waste_intent'))
    return dict(nodes=nodes,associations=edges,conceptual=True,requires_engineering_review=True,limitations=['Endpoints are designer-selected, not approved tank or sewer locations','Associations are not pipe routes; no slopes, vents, traps, sizing, pressure or backflow design','Tank support, capacity and access require professional assessment'])
