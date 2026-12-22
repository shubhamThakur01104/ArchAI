"""Advisory plan-view plumbing/electrical coordination, in feet."""
from math import isfinite
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points


def audit_service_clashes(supply, drainage, electrical, *, minimum_separation_ft=None):
    """Compare all cross-system route pairs, without assuming elevations.

    Separation is a designer-selected centerline screening threshold, not
    physical surface clearance or a regulatory requirement.
    Missing or unresolved routes prevent a complete projected audit.
    """
    if minimum_separation_ft is not None:
        minimum_separation_ft=float(minimum_separation_ft)
        if not isfinite(minimum_separation_ft) or minimum_separation_ft<0:
            raise ValueError("Invalid separation")
    incomplete=[]
    groups={}
    for system,report,kinds in (
            ('supply',supply,{'cold_supply'}),
            ('drainage',drainage,{'soil','waste'}),
            ('electrical',electrical,{'supply_intent','control_intent'})):
        groups[system]=[]
        if report is None:
            incomplete.append(dict(system=system,reason='missing_report'))
            continue
        routes=report['routes']
        if len(routes)>80:
            raise ValueError("Route budget exceeded")
        if not routes:
            incomplete.append(dict(system=system,reason='no_routes'))
        seen=set()
        for route in routes:
            key=(route['source'],route['target'],route['kind'])
            if key in seen or key[2] not in kinds:
                raise ValueError("Duplicate or invalid route")
            seen.add(key)
            ref=dict(system=system,source=key[0],target=key[1],kind=key[2])
            if route['status']!='routed':
                incomplete.append(dict(**ref,reason='unresolved_route'))
                continue
            points=[tuple(map(float,p)) for p in route['points']]
            if not points or len(points)>10000 or any(
                    len(p)!=2 or not all(map(isfinite,p)) for p in points):
                raise ValueError("Invalid route geometry")
            if any(a[0]!=b[0] and a[1]!=b[1] for a,b in zip(points,points[1:])):
                raise ValueError("Nonorthogonal route")
            geom=LineString(points) if len(set(points))>1 else Point(points[0])
            if geom.geom_type=='Point':
                incomplete.append(dict(**ref,reason='zero_length_projection'))
            groups[system].append((ref,geom))
    findings=[]
    compared=0
    for a,b in (('supply','drainage'),('supply','electrical'),('drainage','electrical')):
        for left,g in groups[a]:
            for right,h in groups[b]:
                compared+=1
                distance=g.distance(h)
                if g.intersects(h):
                    overlap=g.intersection(h).length
                    kind='projected_overlap' if overlap>0 else 'projected_contact'
                elif minimum_separation_ft is not None and distance<minimum_separation_ft:
                    overlap=0.0
                    kind='projected_insufficient_separation'
                else:
                    continue
                p,q=nearest_points(g,h)
                findings.append(dict(left=left,right=right,kind=kind,
                                     projected_distance_ft=distance,
                                     projected_overlap_ft=overlap,
                                     nearest_points_ft=[list(p.coords[0]),list(q.coords[0])],
                                     physical_clash_verified=False))
    return dict(status='potential_clashes' if findings else 'unknown' if incomplete
                else 'no_projected_conflicts_detected',
                findings=findings,incomplete=incomplete,pairs_checked=compared,
                minimum_separation_ft=minimum_separation_ft,
                separation_screened=minimum_separation_ft is not None,
                projected_audit_complete=not incomplete,
                requires_review=True,requires_engineering_review=True,
                conceptual=True,construction_approval=False,
                elevation_verified=False,
                limitations=['Only cross-system centerline projections compared',
                             'No pipe diameters, conduit widths, vertical profiles or wet-zone compliance',
                             'No automatic rerouting or physical clash clearance certification'])
