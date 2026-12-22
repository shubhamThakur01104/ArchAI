"""Opt-in structural workflow; no implicit design inputs or production solver changes."""
from archai.layout.structural_multistorey import build_multistorey_frame, analyze_multistorey_frame
from archai.layout.structural_loads import generate_gravity_loads
from archai.layout.structural_coordination import audit_structural_coordination
from archai.layout.structural_package import export_structural_package


def review_structural_project(storeys, *, materials, sections, base_restraints,
                              location, gravity_options, combinations,
                              hazard_evidence=None, future_floors=0,
                              nodal_loads=(), output_folder=None):
    """Explicit storey geometry, member properties, gravity inputs and combinations.

    Each storey also supplies realized architectural_openings and optionally
    plot_geometry. Drawing export additionally requires base_path per storey.
    """
    if not 1<=len(storeys)<=10:
        raise ValueError('Expected 1–10 storeys')
    coordination=[]
    for s in storeys:
        audit=audit_structural_coordination(s['structure'],
            architectural_openings=s['architectural_openings'],
            plot_geometry=s.get('plot_geometry'))
        if s['structure']['issues'] or audit['issues']:
            raise ValueError('Resolve structural geometry conflicts before analysis')
        coordination.append(audit)
    frame=build_multistorey_frame(storeys,materials=materials,sections=sections,
        base_restraints=base_restraints,location=location,hazard_evidence=hazard_evidence,
        future_floors=future_floors)
    gravity=generate_gravity_loads(frame,**gravity_options)
    analysis=analyze_multistorey_frame(frame,loads=nodal_loads,
        distributed_loads=gravity['distributed_loads'],combinations=combinations)
    drawings=None
    if output_folder is not None and analysis['equilibrium']['passed']:
        drawings=export_structural_package(storeys,output_folder=output_folder,
            location=location,hazard_evidence=hazard_evidence)
    return dict(status='review_required' if analysis['equilibrium']['passed'] else 'equilibrium_review_required',
        frame=frame,gravity=gravity,analysis=analysis,coordination=coordination,
        drawings=drawings,requires_engineering_review=True,
        structural_safety_verified=False,construction_approval=False,
        limitations=['Explicit designer inputs; no automatic structural sizing',
                     'Foundation screening remains a separate explicit step',
                     'No lateral hazard analysis or independent numerical benchmark'])
