"""Convert a single-storey conceptual structural grid into analytical members.

No inferred material, section stiffness, support conditions or loads.
CAD x/z feet become global X/Z metres; global Y is vertical.
"""
from archai.layout.structural_geometry import rectangle, positive
from archai.layout.structural_analysis import analyze_frame

FT_TO_M=0.3048


def build_frame(structure, *, height_ft, materials, sections, column_properties,
                beam_properties, base_restraints):
    """Return frame inputs and stable source IDs, with explicit member properties.

    Property maps keyed by source column/beam ID contain material, section
    and optional local-axis rotation in degrees. Section properties are
    supplied in SI, not inferred from drafting rectangles.
    """
    if structure.get('issues') != []:
        raise ValueError('Resolve structural drafting issues before conversion')
    height=positive(height_ft)*FT_TO_M
    columns=structure['columns']
    beams=structure['beams']
    if not 1<=len(columns)<=200 or len(columns)+len(beams)>1000:
        raise ValueError('Frame outside conversion budget')
    cids={c['id'] for c in columns}
    bids={b['id'] for b in beams}
    if len(cids)!=len(columns) or len(bids)!=len(beams):
        raise ValueError('Duplicate structural IDs')
    if set(column_properties)!=cids or set(beam_properties)!=bids or set(base_restraints)!=cids:
        raise ValueError('Explicit properties and restraints required for every source member')
    nodes={}; members={}; supports={}; source_map={}; positions=set()
    def props(p):
        if p['material'] not in materials or p['section'] not in sections:
            raise ValueError('Unknown material or section')
        return dict(material=p['material'],section=p['section'],rotation=p.get('rotation',0))
    for c in columns:
        cid=c['id']
        x,z=map(float,c['origin'])
        a,b,A,B=rectangle(c['bounds'])
        if abs(x-(a+A)/2)>1e-7 or abs(z-(b+B)/2)>1e-7 or (x,z) in positions:
            raise ValueError('Invalid or duplicate column center')
        positions.add((x,z))
        base,top=f'base:{cid}',f'top:{cid}'
        nodes[base]=(x*FT_TO_M,0.,z*FT_TO_M)
        nodes[top]=(x*FT_TO_M,height,z*FT_TO_M)
        restraint=base_restraints[cid]
        if len(restraint)!=6 or any(type(v) is not bool for v in restraint):
            raise ValueError('Expected six explicit boolean restraints')
        supports[base]=list(restraint)
        mid=f'column:{cid}'
        members[mid]=dict(i=base,j=top,**props(column_properties[cid]))
        source_map[mid]=dict(kind='column',source_id=cid)
    edges=set()
    for b in beams:
        bid=b['id']; i=b['start']; j=b['end']
        edge=frozenset((i,j))
        if i==j or i not in cids or j not in cids or edge in edges:
            raise ValueError('Invalid beam connectivity')
        edges.add(edge)
        mid=f'beam:{bid}'
        members[mid]=dict(i=f'top:{i}',j=f'top:{j}',**props(beam_properties[bid]))
        source_map[mid]=dict(kind='beam',source_id=bid)
    return dict(nodes=nodes,members=members,materials=materials,sections=sections,
                supports=supports,source_map=source_map,units='N-m-Pa',
                requires_engineering_review=True,construction_approval=False,
                limitations=['Single storey, rigid centerline joints, no offsets or releases',
                             'Section properties and orientation must be independently checked against CAD',
                             'No slab, footing stiffness, gravity or load transfer inferred'])


def analyze_structure_frame(structure, *, loads, combinations, distributed_loads=(), **frame_options):
    """Analyze an explicitly configured frame; loads reference returned node IDs."""
    frame=build_frame(structure,**frame_options)
    result=analyze_frame(**{k:frame[k] for k in ('nodes','members','materials','sections','supports')},
                         loads=loads,combinations=combinations,distributed_loads=distributed_loads)
    return dict(frame=frame,analysis=result,requires_engineering_review=True,
                structural_safety_verified=False,construction_approval=False)
