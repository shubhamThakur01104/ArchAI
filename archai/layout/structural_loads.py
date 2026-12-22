"""Conceptual gravity loads in SI; no inferred code pressures or tributary areas."""
from math import dist, isfinite


def _nonnegative(value):
    value=float(value)
    if not isfinite(value) or value<0:
        raise ValueError('Expected finite nonnegative load input')
    return value


def generate_gravity_loads(frame, *, gravity_m_s2, dead_case, live_case,
                           beam_tributary_widths_m, slab_dead_pressure_pa,
                           live_pressure_pa, wall_line_loads_n_m):
    """Use explicit full-length tributary widths and wall line loads per beam.

    Slab dead pressure must include all intended slab/finish loads. Member
    density is mass density kg/m3. Do not also apply member self-weight.
    No automatic slab load transfer, opening deductions or load combinations.
    """
    g=_nonnegative(gravity_m_s2)
    if not g or not isinstance(dead_case,str) or not isinstance(live_case,str) or not dead_case.strip() or not live_case.strip() or dead_case==live_case:
        raise ValueError('Explicit gravity and distinct load cases required')
    dead=_nonnegative(slab_dead_pressure_pa)
    live=_nonnegative(live_pressure_pa)
    members=frame['members']; nodes=frame['nodes']; sources=frame['source_map']
    if not members or len(members)>1000 or set(sources)!=set(members):
        raise ValueError('Invalid frame member mapping')
    if any(s['kind'] not in ('beam','column') for s in sources.values()):
        raise ValueError('Unknown member kind')
    beams={k for k,s in sources.items() if s['kind']=='beam'}
    if set(beam_tributary_widths_m)!=beams or set(wall_line_loads_n_m)!=beams:
        raise ValueError('Explicit tributary width and wall load required for every beam')
    loads=[]; ledger=[]
    totals={dead_case:0.,live_case:0.}
    def add(mid,case,kind,w,length):
        w=_nonnegative(w)
        total=_nonnegative(w*length)
        ledger.append(dict(member=mid,case=case,source=kind,line_load_N_m=w,total_downward_N=total))
        totals[case]=_nonnegative(totals[case]+total)
        if w:
            loads.append(dict(member=mid,direction='FY',w1=-w,w2=-w,case=case))
    for mid,m in members.items():
        length=_nonnegative(dist(nodes[m['i']],nodes[m['j']]))
        area=_nonnegative(frame['sections'][m['section']]['A'])
        rho=_nonnegative(frame['materials'][m['material']]['rho'])
        if not length or not area:
            raise ValueError('Invalid member length or section area')
        add(mid,dead_case,'member_self_weight',rho*g*area,length)
        if mid in beams:
            if nodes[m['i']][1]!=nodes[m['j']][1]:
                raise ValueError('Tributary width method requires horizontal beams')
            width=_nonnegative(beam_tributary_widths_m[mid])
            add(mid,dead_case,'slab_and_finishes',dead*width,length)
            add(mid,dead_case,'wall',wall_line_loads_n_m[mid],length)
            add(mid,live_case,'live',live*width,length)
    return dict(distributed_loads=loads,ledger=ledger,total_downward_N_by_case=totals,
                requires_engineering_review=True,construction_approval=False,
                limitations=['Designer-assigned tributary widths; coverage and overlap not verified',
                             'Uniform full-length loads only; no automatic wall or slab opening deductions',
                             'Gross member self-weight may double count joint volumes',
                             'No code load combinations, seismic, wind or capacity checks'])
