"""Stack explicit storey frames without inventing transfer structures."""
from math import isfinite
from archai.layout.structural_frame import build_frame
from archai.layout.structural_analysis import analyze_frame


def build_multistorey_frame(storeys, *, materials, sections, base_restraints,
                            location, hazard_evidence=None, future_floors=0):
    """Storeys ordered bottom-up; each supplies structure, height_ft and properties.

    Exact matching plan centers required between adjacent storeys. Upper
    columns without lower columns are rejected; no automatic offsets.
    Base restraints apply only at the lowest level.
    """
    from archai.layout.structural_site_review import review_site_hazards
    if not 1<=len(storeys)<=10 or type(future_floors) is not int or future_floors<0:
        raise ValueError('Invalid storey count')
    site=review_site_hazards(location,hazard_evidence)
    nodes={}; members={}; supports={}; source_map={}; levels=[]
    previous={}; elevation=0.
    for level,s in enumerate(storeys):
        structure=s['structure']
        restraints=base_restraints if level==0 else {
            c['id']:[False]*6 for c in structure['columns']}
        local=build_frame(structure,height_ft=s['height_ft'],materials=materials,
            sections=sections,column_properties=s['column_properties'],
            beam_properties=s['beam_properties'],base_restraints=restraints)
        mapping={}; current={}
        for c in structure['columns']:
            cid=c['id']; base=f'base:{cid}'; top=f'top:{cid}'
            x,_,z=local['nodes'][base]
            key=(x,z)
            if not all(map(isfinite,(x,z))):
                raise ValueError('Invalid column position')
            if level:
                if key not in previous:
                    raise ValueError(f'Storey {level}: unsupported column {cid}; transfer review required')
                mapping[base]=previous[key]
            else:
                mapping[base]=f'L0:{base}'
                nodes[mapping[base]]=(x,0.,z)
                supports[mapping[base]]=local['supports'][base]
            mapping[top]=f'L{level+1}:{top}'
            y=elevation+local['nodes'][top][1]
            if not isfinite(y) or y<=elevation:
                raise ValueError('Invalid storey elevation')
            nodes[mapping[top]]=(x,y,z)
            current[key]=mapping[top]
        for mid,m in local['members'].items():
            name=f'S{level}:{mid}'
            members[name]=dict(m,i=mapping[m['i']],j=mapping[m['j']])
            source_map[name]=dict(local['source_map'][mid],storey=level)
        if len(nodes)>400 or len(members)>1000:
            raise ValueError('Combined frame exceeds analysis budget')
        upper=next(iter(current.values()))
        top_elevation=nodes[upper][1]
        levels.append(dict(storey=level,base_elevation_m=elevation,
                           top_elevation_m=top_elevation,column_count=len(current)))
        elevation=top_elevation
        previous=current
    return dict(nodes=nodes,members=members,materials=materials,sections=sections,
        supports=supports,source_map=source_map,levels=levels,site_review=site,
        future_floors_unmodeled=future_floors,units='N-m-Pa',
        requires_engineering_review=True,structural_safety_verified=False,
        construction_approval=False,limitations=[
            'Exact centerline alignment only; no transfer beams or offsets',
            'Rigid joints, no slab diaphragm or foundation stiffness',
            'Unmodeled future floors are not included in loads or capacity',
            'Hazard intake does not establish site suitability or seismic resistance'])


def analyze_multistorey_frame(frame, *, loads, combinations, distributed_loads=()):
    """Analyze explicit loads on the assembled frame, not future unmodeled floors."""
    return analyze_frame(**{k:frame[k] for k in
        ('nodes','members','materials','sections','supports')},
        loads=loads,combinations=combinations,distributed_loads=distributed_loads)
