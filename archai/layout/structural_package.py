"""Explicit floor-wise structural drawing package; never construction approval."""
from pathlib import Path
from archai.layout.structural_coordination import audit_structural_coordination
from archai.layout.structural_site_review import review_site_hazards
from archai.layout.structural_export import export_structural_dxf


def export_structural_package(storeys, *, output_folder, location,
                              hazard_evidence=None, allow_conflicts=False):
    """Each storey supplies structure, base_path, architectural_openings.

    Optional plot_geometry is the existing survey object. Caller is responsible
    for matching architectural DXF and structural geometry to the same floor.
    All geometry screens run before any output is written.
    """
    if not 1<=len(storeys)<=10:
        raise ValueError('Expected 1–10 storeys')
    site=review_site_hazards(location,hazard_evidence)
    folder=Path(output_folder)
    if folder.exists():
        raise ValueError('Use a fresh structural package folder')
    prepared=[]
    for level,s in enumerate(storeys):
        structure=s['structure']
        source=Path(s['base_path'])
        if not source.is_file():
            raise ValueError('Missing architectural DXF')
        audit=audit_structural_coordination(structure,
            architectural_openings=s['architectural_openings'],
            plot_geometry=s.get('plot_geometry'))
        if (structure['issues'] or audit['issues']) and not allow_conflicts:
            raise ValueError(f'Storey {level}: resolve geometry conflicts before export')
        prepared.append((level,source,structure,audit))
    reports=[]
    for level,source,structure,audit in prepared:
        notes=['SITE HAZARD EVIDENCE REQUIRES ENGINEERING REVIEW',
               'STRUCTURAL CAPACITY AND FOUNDATION SAFETY NOT VERIFIED']
        if site['missing_evidence']:
            notes.append('UNKNOWN HAZARDS: '+', '.join(site['missing_evidence']))
        if site['identified_hazards']:
            notes.append('IDENTIFIED HAZARDS: '+', '.join(site['identified_hazards']))
        if audit['issues']:
            notes.append('UNRESOLVED ARCHITECTURAL COORDINATION CONFLICTS')
        if not audit['survey_checked']:
            notes.append('SURVEY CONTAINMENT NOT CHECKED')
        target=folder/f'storey_{level:02d}_structural.dxf'
        path=export_structural_dxf(source,target,structure,
            storey_label=f'STOREY {level} - CONCEPTUAL STRUCTURAL OVERLAY',
            review_notes=notes)
        reports.append(dict(storey=level,dxf_path=path,coordination=audit,
            geometry_issues=structure['issues']))
    return dict(storeys=reports,site_review=site,requires_engineering_review=True,
        structural_safety_verified=False,construction_approval=False,
        limitations=['Caller-supplied floor/DXF correspondence not independently verified',
                     'No analytical results or reinforcement details drawn',
                     'No atomic rollback if later floor export fails'])
