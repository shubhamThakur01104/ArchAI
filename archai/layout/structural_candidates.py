"""Geometric structural alternatives, not engineering optimization."""
from itertools import product
from math import dist
from shapely.geometry import box
from archai.layout.structural_geometry import build_structure, rectangle, positive
from archai.layout.structural_coordination import audit_structural_coordination
from archai.layout.structural_site_review import review_site_hazards


def propose_local_grids(*, allowed_bounds, rooms, column_size, beam_size,
                        slab_bounds, slab_thickness, review_span_ft,
                        architectural_openings, location, hazard_evidence=None,
                        slab_openings=(), plot_geometry=None, footing_size=None):
    """Filter individual grid intersections rather than reject whole axes.

    Retains consecutive-grid beam connectivity; never bridges omitted nodes.
    Returns alternatives for human review, not an automatically selected design.
    """
    envelope=rectangle(allowed_bounds)
    cw,cl=map(positive,column_size)
    span=positive(review_span_ft)
    rooms=list(rooms); openings=list(architectural_openings)
    holes=[rectangle(b) for b in slab_openings]
    if not 1<=len(rooms)<=40 or len(openings)>500 or len(holes)>100:
        raise ValueError('Candidate input budget exceeded')
    if len({r['id'] for r in rooms})!=len(rooms):
        raise ValueError('Duplicate room ID')
    rb=[rectangle((r['x'],r['z'],r['x']+r['width'],r['z']+r['length'])) for r in rooms]
    boundary=box(*envelope)
    if any(not boundary.covers(box(*b)) for b in rb):
        raise ValueError('Room outside envelope')
    obstacles=[box(*b) for b in rb+holes]
    for o in openings:
        if o['kind'] not in ('door','window'):
            raise ValueError('Expected realized architectural opening')
        obstacles.append(box(*rectangle(o['bounds'])))
    hazard=review_site_hazards(location,hazard_evidence)
    def axes(axis,size):
        lo,hi=envelope[axis]+size/2,envelope[axis+2]-size/2
        if hi<=lo:
            raise ValueError('Column does not fit envelope')
        edges=sorted({b[k] for b in rb for k in (axis,axis+2)})
        dense=sorted({lo,hi}|{(a+b)/2 for a,b in zip(edges,edges[1:])
                              if b-a>=size and lo<=(a+b)/2<=hi})
        sparse=[lo]
        for v in dense[1:-1]:
            if v-sparse[-1]>=span/2 and hi-v>=span/2:
                sparse.append(v)
        sparse.append(hi)
        return [dense,sparse] if dense!=sparse else [dense]
    candidates=[]; skipped=[]
    for xs,zs in product(axes(0,cw),axes(1,cl)):
        if len(xs)*len(zs)>400:
            skipped.append('grid_budget_exceeded')
            continue
        omitted=[]
        for i,x in enumerate(xs):
            for j,z in enumerate(zs):
                b=(x-cw/2,z-cl/2,x+cw/2,z+cl/2)
                shape=box(*b)
                if (not boundary.covers(shape) or
                    any(shape.intersection(o).area>1e-9 for o in obstacles) or
                    (plot_geometry is not None and not plot_geometry.contains_rectangle(b[0],b[1],cw,cl))):
                    omitted.append(f'C{i+1}_{j+1}')
        structure=build_structure(xs,zs,allowed_bounds=envelope,rooms=rooms,
            column_size=(cw,cl),beam_size=beam_size,slab_bounds=slab_bounds,
            slab_thickness=slab_thickness,openings=holes,footing_size=footing_size,
            omit_columns=omitted)
        positions={c['id']:c['origin'] for c in structure['columns']}
        adjacency={k:set() for k in positions}
        spans=[]
        for b in structure['beams']:
            i,j=b['start'],b['end']
            adjacency[i].add(j); adjacency[j].add(i)
            spans.append(dist(positions[i],positions[j]))
        remaining=set(positions); components=0
        while remaining:
            components+=1; stack=[remaining.pop()]
            while stack:
                for n in adjacency[stack.pop()] & remaining:
                    remaining.remove(n); stack.append(n)
        coordination=audit_structural_coordination(structure,
            architectural_openings=openings,plot_geometry=plot_geometry)
        isolated=sorted(k for k,v in adjacency.items() if not v)
        excess=[s for s in spans if s>span]
        conflicts=len(structure['issues'])+len(coordination['issues'])
        candidates.append(dict(structure=structure,coordination=coordination,
            omitted_column_ids=omitted,connected_components=components,
            isolated_column_ids=isolated,spans_above_review_threshold_ft=excess,
            maximum_beam_span_ft=max(spans,default=0),geometric_conflict_count=conflicts,
            column_count=len(positions),geometric_screen_clear=bool(spans) and
                components==1 and not isolated and not conflicts and not excess,
            construction_approval=False))
    candidates.sort(key=lambda c:(not c['geometric_screen_clear'],
        c['geometric_conflict_count'],not bool(c['structure']['beams']),
        abs(c['connected_components']-1),len(c['isolated_column_ids']),
        len(c['spans_above_review_threshold_ft']),c['maximum_beam_span_ft'],
        c['column_count']))
    return dict(candidates=candidates,skipped=skipped,site_review=hazard,
        status='proposed' if any(c['geometric_screen_clear'] for c in candidates) else 'unresolved',
        requires_engineering_review=True,structural_safety_verified=False,
        construction_approval=False,limitations=[
            'Bounded grid intersection heuristic, not global optimization',
            'No beam bridging across omitted nodes or automatic slab support coverage',
            'No door swing, beam elevation, geotechnical or seismic verification',
            'Hazard evidence recorded but not used to infer member sizes'])
