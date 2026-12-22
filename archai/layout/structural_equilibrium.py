"""Global static equilibrium screening for explicit linear frame loads."""
from math import dist, fsum, isfinite


def audit_equilibrium(nodes, members, loads, distributed_loads, combinations,
                      nodal_results, *, relative_tolerance=1e-6,
                      force_tolerance_n=1e-5, moment_tolerance_nm=1e-5):
    """Balance forces and moments about global origin; not a capacity check."""
    tolerances=(relative_tolerance,force_tolerance_n,moment_tolerance_nm)
    if any(not isfinite(t) or t<0 for t in tolerances):
        raise ValueError('Invalid equilibrium tolerance')
    axes=('FX','FY','FZ','MX','MY','MZ')
    reports={}
    for combo,factors in combinations.items():
        terms=[[] for _ in axes]
        def add(position, force, moment):
            x,y,z=position; a,b,c=force
            values=(a,b,c,moment[0]+y*c-z*b,
                    moment[1]+z*a-x*c,moment[2]+x*b-y*a)
            for bucket,value in zip(terms,values):
                if not isfinite(value):
                    raise ValueError('Nonfinite equilibrium term')
                bucket.append(value)
        for load in loads:
            v=[0.]*6
            v[axes.index(load['direction'])]=float(load['value'])*float(factors.get(load['case'],0))
            add(nodes[load['node']],v[:3],v[3:])
        for load in distributed_loads:
            m=members[load['member']]
            a,b=nodes[m['i']],nodes[m['j']]
            length=dist(a,b)
            w1=float(load['w1']); w2=float(load['w2'])
            factor=float(factors.get(load['case'],0))
            # Exact integrated force and first moment of linear line load.
            for p,w in ((a,length*(2*w1+w2)/6),(b,length*(w1+2*w2)/6)):
                v=[0.]*3
                v[axes.index(load['direction'])]=w*factor
                add(p,v,(0.,0.,0.))
        for name,p in nodes.items():
            r=nodal_results[combo][name]
            add(p,[r['Rxn'+k] for k in axes[:3]],[r['Rxn'+k] for k in axes[3:]])
        checks={}
        for i,(axis,bucket) in enumerate(zip(axes,terms)):
            residual=fsum(bucket)
            scale=fsum(abs(v) for v in bucket)
            threshold=(force_tolerance_n if i<3 else moment_tolerance_nm)+relative_tolerance*scale
            if not all(map(isfinite,(residual,scale,threshold))):
                raise ValueError('Nonfinite equilibrium result')
            checks[axis]=dict(residual=residual,tolerance=threshold,passed=abs(residual)<=threshold)
        reports[combo]=dict(components=checks,passed=all(c['passed'] for c in checks.values()))
    return dict(combinations=reports,passed=bool(reports) and all(r['passed'] for r in reports.values()),
                units='N and N-m',structural_safety_verified=False)
