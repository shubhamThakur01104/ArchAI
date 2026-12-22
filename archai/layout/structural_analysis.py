"""Optional PyNite adapter for engineer-supplied elastic frame models.

Use consistent SI units: metres, newtons, pascals, kg/m3. Density is
metadata only; self-weight is NOT automatically applied. No design approval.
"""
from math import isfinite, dist
from importlib.metadata import version


def _finite(value, positive=False):
    value=float(value)
    if not isfinite(value) or (positive and value<=0):
        raise ValueError('Invalid numerical input')
    return value


def analyze_frame(nodes, members, materials, sections, supports, loads, combinations, *, distributed_loads=()):
    """Explicit 3D frame input; global Y is vertical, no inferred loads/supports.

    Nodes map IDs to XYZ metres; members map IDs to i/j/material/section.
    Supports map node IDs to six boolean restraints. Loads are nodal global
    force/moment records (node, direction, value, case). Optional full-length global distributed loads in N/m.
    No member releases, slab elements or implicit gravity.
    """
    if not 2<=len(nodes)<=400 or not 1<=len(members)<=1000:
        raise ValueError('Frame size outside adapter budget')
    if not supports or not (loads or distributed_loads) or not combinations or len(combinations)>20 or len(loads)+len(distributed_loads)>4000:
        raise ValueError('Explicit supports, loads and bounded combinations required')
    from Pynite import FEModel3D
    model=FEModel3D()
    positions={}
    for name,xyz in nodes.items():
        p=tuple(_finite(v) for v in xyz)
        if len(p)!=3 or p in positions.values():
            raise ValueError('Invalid or coincident node')
        positions[name]=p
        model.add_node(name,*p)
    for name,m in materials.items():
        E,G,nu,rho=(_finite(m[k]) for k in ('E','G','nu','rho'))
        if min(E,G)<=0 or not -1<nu<.5 or rho<0:
            raise ValueError('Invalid material properties')
        model.add_material(name,E,G,nu,rho)
    for name,s in sections.items():
        model.add_section(name,*(_finite(s[k],True) for k in ('A','Iy','Iz','J')))
    edges=set()
    connected=set()
    for name,m in members.items():
        i,j=m['i'],m['j']
        edge=frozenset((i,j))
        if i==j or i not in nodes or j not in nodes or edge in edges:
            raise ValueError('Invalid or duplicate member')
        edges.add(edge)
        connected.update((i,j))
        if m['material'] not in materials or m['section'] not in sections:
            raise ValueError('Unknown material or section')
        model.add_member(name,i,j,m['material'],m['section'],
                         rotation=_finite(m.get('rotation',0)))
    if connected!=set(nodes):
        raise ValueError('Isolated frame nodes')
    for name,restraints in supports.items():
        if name not in nodes or len(restraints)!=6 or any(type(v) is not bool for v in restraints):
            raise ValueError('Invalid support')
        model.def_support(name,*restraints)
    cases=set()
    for load in loads:
        if load['node'] not in nodes or load['direction'] not in ('FX','FY','FZ','MX','MY','MZ'):
            raise ValueError('Invalid nodal load')
        cases.add(load['case'])
        model.add_node_load(load['node'],load['direction'],_finite(load['value']),case=load['case'])
    for load in distributed_loads:
        if load['member'] not in members or load['direction'] not in ('FX','FY','FZ'):
            raise ValueError('Invalid distributed load')
        cases.add(load['case'])
        model.add_member_dist_load(load['member'],load['direction'],
                                   _finite(load['w1']),_finite(load['w2']),case=load['case'])
    used=set()
    for name,factors in combinations.items():
        if not factors or set(factors)-cases:
            raise ValueError('Invalid load combination')
        used.update(factors)
        model.add_load_combo(name,{k:_finite(v) for k,v in factors.items()})
    if used!=cases:
        raise ValueError('Uncombined load cases')
    model.analyze_linear(log=False,check_stability=True,sparse=True)
    results={}
    for combo in combinations:
        results[combo]={name:{key:_finite(getattr(node,key)[combo])
                              for key in ('DX','DY','DZ','RX','RY','RZ',
                                          'RxnFX','RxnFY','RxnFZ','RxnMX','RxnMY','RxnMZ')}
                        for name,node in model.nodes.items()}
    from archai.layout.structural_equilibrium import audit_equilibrium
    equilibrium=audit_equilibrium(positions,members,loads,distributed_loads,combinations,results)
    # Sample local member responses at bounded, equally spaced stations.
    # Sampled extrema are not guaranteed continuous extrema.
    member_results={}
    for combo in combinations:
        member_results[combo]={}
        for name,member in model.members.items():
            spec=members[name]
            length=_finite(dist(positions[spec['i']],positions[spec['j']]),True)
            stations=[]
            for index in range(11):
                x=length*index/10 if index<10 else length
                values=dict(
                    axial_N=_finite(member.axial(x,combo)),
                    shear_y_N=_finite(member.shear('Fy',x,combo)),
                    shear_z_N=_finite(member.shear('Fz',x,combo)),
                    moment_y_Nm=_finite(member.moment('My',x,combo)),
                    moment_z_Nm=_finite(member.moment('Mz',x,combo)),
                    torsion_Nm=_finite(member.torque(x,combo)),
                    displacement_x_m=_finite(member.deflection('dx',x,combo)),
                    displacement_y_m=_finite(member.deflection('dy',x,combo)),
                    displacement_z_m=_finite(member.deflection('dz',x,combo)))
                stations.append(dict(distance_m=x,**values))
            extrema={}
            for key in values:
                lo=min(stations,key=lambda s:s[key])
                hi=max(stations,key=lambda s:s[key])
                extrema[key]=dict(minimum=lo[key],minimum_at_m=lo['distance_m'],
                                  maximum=hi[key],maximum_at_m=hi['distance_m'])
            member_results[combo][name]=dict(length_m=length,stations=stations,
                sampled_extrema=extrema,coordinate_system='member_local',
                extrema_exact=False)
    return dict(status='analysis_completed' if equilibrium['passed'] else 'equilibrium_review_required',engine='PyNiteFEA',
                engine_version=version('PyNiteFEA'),units='N-m-Pa',
                nodal_results=results,member_results=member_results,equilibrium=equilibrium,requires_engineering_review=True,
                structural_safety_verified=False,construction_approval=False,
                limitations=['Linear elastic frame with explicit nodal and full-length distributed loads',
                             'No automatic self-weight, member capacity, reinforcement, soil or seismic design',
                             'Member extrema are sampled, not continuous design envelopes',
                             'Local displacements are not relative span deflections',
                             'Global equilibrium screening is not independent numerical benchmark verification'])
