"""Advisory isolated footing screening, not foundation design."""
from math import isfinite
from archai.layout.structural_geometry import rectangle, overlaps, positive
from archai.layout.structural_site_review import review_site_hazards


def screen_foundations(structure, *, frame, analysis, service_combinations,
                       column_support_nodes, location, hazard_evidence=None,
                       allowable_gross_pressure_pa=None, geotechnical_source=None,
                       additional_vertical_loads_n=None, allowed_bounds=None,
                       plot_geometry=None):
    """Screen gross average bearing only, with explicit service combinations.

    Additional downward loads must include footing/backfill weight and other
    applicable loads absent from frame reactions. No eccentric bearing or sizing.
    """
    site=review_site_hazards(location,hazard_evidence)
    columns={c['id']:c for c in structure['columns']}
    feet=list(structure['footings'])
    if len(columns)!=len(structure['columns']) or len(feet)>200 or len(columns)>200:
        raise ValueError('Invalid foundation geometry budget')
    if set(column_support_nodes)!=set(columns) or len(set(column_support_nodes.values()))!=len(columns):
        raise ValueError('Explicit unique support mapping required')
    if set(column_support_nodes.values())!=set(frame['supports']):
        raise ValueError('Support mapping must cover frame supports')
    combos=list(service_combinations)
    if not combos or len(combos)>20 or len(set(combos))!=len(combos):
        raise ValueError('Explicit service combinations required')
    results=analysis['nodal_results']
    if any(c not in results for c in combos):
        raise ValueError('Unknown service combination')
    limit=None if allowable_gross_pressure_pa is None else positive(allowable_gross_pressure_pa)
    if limit is not None and (not isinstance(geotechnical_source,str) or not geotechnical_source.strip()):
        raise ValueError('Geotechnical source required for bearing limit')
    extra=additional_vertical_loads_n or {}
    if set(extra)-set(columns):
        raise ValueError('Unknown additional load column')
    for v in extra.values():
        if not isfinite(float(v)) or float(v)<0:
            raise ValueError('Invalid additional downward load')
    issues=[]; records=[]; seen=set(); bounds=[]
    envelope=None if allowed_bounds is None else rectangle(allowed_bounds)
    for f in feet:
        cid=f['column_id']
        if cid not in columns or cid in seen:
            raise ValueError('Invalid or duplicate footing assignment')
        seen.add(cid)
        b=rectangle(f['bounds']); x,z,X,Z=b
        positive(f['depth_ft'])
        if any(overlaps(b,p) for p in bounds):
            issues.append(dict(kind='footing_overlap',footing_id=f['id']))
        bounds.append(b)
        if envelope and not (envelope[0]<=x and envelope[1]<=z and X<=envelope[2] and Z<=envelope[3]):
            issues.append(dict(kind='outside_foundation_envelope',footing_id=f['id']))
        if plot_geometry is not None and not plot_geometry.contains_rectangle(x,z,X-x,Z-z):
            issues.append(dict(kind='outside_survey_envelope',footing_id=f['id']))
        cx,cz=columns[cid]['origin']
        node=column_support_nodes[cid]
        nx,ny,nz=frame['nodes'][node]
        if abs(nx-cx*.3048)>1e-7 or abs(nz-cz*.3048)>1e-7 or abs(ny)>1e-7:
            raise ValueError('Support coordinates do not match foundation column')
        if abs(cx-(x+X)/2)>1e-7 or abs(cz-(z+Z)/2)>1e-7:
            issues.append(dict(kind='eccentric_footing_geometry',footing_id=f['id']))
        area=positive((X-x)*(Z-z)*.3048**2)
        for combo in combos:
            r=results[combo][node]
            vals={k:float(r[k]) for k in ('RxnFX','RxnFY','RxnFZ','RxnMX','RxnMY','RxnMZ')}
            if not all(map(isfinite,vals.values())):
                raise ValueError('Nonfinite reaction')
            total=None if cid not in extra else vals['RxnFY']+float(extra[cid])
            pressure=None if total is None else total/area
            if pressure is not None and not isfinite(pressure):
                raise ValueError('Nonfinite pressure')
            status='unknown'
            if total is not None and total<=0:
                status='uplift_or_no_compression_review'
            elif pressure is not None and limit is not None:
                status='exceeds_average_limit' if pressure>limit else 'average_only_below_limit'
            records.append(dict(footing_id=f['id'],column_id=cid,combination=combo,
                area_m2=area,reactions=vals,gross_vertical_load_N=total,
                average_gross_pressure_Pa=pressure,status=status))
    for cid in sorted(set(columns)-seen):
        issues.append(dict(kind='missing_footing',column_id=cid))
    return dict(records=records,issues=issues,site_review=site,
        allowable_gross_pressure_Pa=limit,geotechnical_source=geotechnical_source,
        source_geometry_issues=structure['issues'],survey_checked=plot_geometry is not None,
        service_combinations_independently_verified=False,
        requires_engineering_review=True,structural_safety_verified=False,
        construction_approval=False,limitations=[
            'Average gross pressure only; no eccentric contact pressure or bearing capacity design',
            'No sliding, overturning, punching, settlement, reinforcement or slope stability checks',
            'Caller must verify service combinations, additional loads and geotechnical applicability',
            'No automatic footing sizing or future floor capacity inference'])
