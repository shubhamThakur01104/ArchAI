"""Build conceptual structural geometry and optionally export a separate DXF."""
from archai.layout.structural_geometry import build_structure


def plan_structure(x_grid,z_grid,*,base_path=None,output_path=None,allow_conflicts=False,**geometry_options):
    if (base_path is None)!=(output_path is None): raise ValueError('Supply both DXF paths or neither')
    report=build_structure(x_grid,z_grid,**geometry_options)
    report['dxf_path']=None
    if output_path is not None:
        if report['issues'] and not allow_conflicts: raise ValueError('Resolve structural geometry conflicts before export')
        from archai.layout.structural_export import export_structural_dxf
        report['dxf_path']=export_structural_dxf(base_path,output_path,report)
    return report
