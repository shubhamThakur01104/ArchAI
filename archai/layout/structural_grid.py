"""Conceptual grid proposals; dimensions and review spans are designer inputs."""
from math import isfinite
from itertools import product
from archai.layout.structural_geometry import build_structure, rectangle, positive


def propose_structural_grids(*, allowed_bounds, rooms, column_size, beam_size,
                             slab_bounds, slab_thickness, review_span_ft,
                             openings=(), footing_size=None, max_candidates=8):
    """Compare bounded grids aligned to room boundaries and partition midlines.

    No room relocation, automatic member sizing or structural approval.
    A candidate with drafting conflicts is never labeled geometrically clear.
    """
    envelope=rectangle(allowed_bounds)
    cw,cl=map(positive,column_size)
    span=positive(review_span_ft)
    if type(max_candidates) is not int or not 1<=max_candidates<=8:
        raise ValueError('Invalid candidate budget')
    rooms=list(rooms)
    openings=list(openings)
    if not rooms or len(rooms)>40:
        raise ValueError('Expected 1–40 rooms')
    boxes=[rectangle((r['x'],r['z'],r['x']+r['width'],r['z']+r['length'])) for r in rooms]
    if len({r['id'] for r in rooms})!=len(rooms):
        raise ValueError('Duplicate room ID')
    if any(b[0]<envelope[0] or b[1]<envelope[1] or b[2]>envelope[2] or b[3]>envelope[3] for b in boxes):
        raise ValueError('Room outside permitted envelope')
    def axes(axis,size):
        low,high=envelope[axis]+size/2,envelope[axis+2]-size/2
        if high<=low:
            raise ValueError('Column does not fit envelope')
        edges=sorted({b[k] for b in boxes for k in (axis,axis+2)})
        values={low,high}
        for a,b in zip(edges,edges[1:]):
            if b-a>=size:
                mid=(a+b)/2
                if low<=mid<=high and not any(r[axis]<mid+size/2 and r[axis+2]>mid-size/2 for r in boxes):
                    values.add(mid)
        dense=sorted(values)
        sparse=[dense[0]]
        for v in dense[1:-1]:
            if v-sparse[-1]>=span/2:
                sparse.append(v)
        sparse.append(dense[-1])
        return [dense,sparse] if dense!=sparse else [dense]
    candidates=[]
    for xs,zs in product(axes(0,cw),axes(1,cl)):
        if len(candidates)>=max_candidates:
            break
        if len(xs)*len(zs)>400:
            continue
        structure=build_structure(xs,zs,allowed_bounds=envelope,rooms=rooms,
                                  column_size=column_size,beam_size=beam_size,
                                  slab_bounds=slab_bounds,slab_thickness=slab_thickness,
                                  openings=openings,footing_size=footing_size)
        spans=[b-a for grid in (xs,zs) for a,b in zip(grid,grid[1:])]
        excess=[v for v in spans if v>span]
        candidates.append(dict(structure=structure,
                               geometric_conflict_count=len(structure['issues']),
                               spans_above_review_threshold_ft=excess,
                               maximum_grid_span_ft=max(spans),
                               column_count=len(structure['columns']),
                               conceptual=True,construction_approval=False))
    candidates.sort(key=lambda c:(c['geometric_conflict_count'],
                                  len(c['spans_above_review_threshold_ft']),
                                  c['maximum_grid_span_ft'],c['column_count']))
    return dict(candidates=candidates,status='proposed' if candidates else 'unresolved',
                review_span_ft=span,requires_engineering_review=True,
                structural_safety_verified=False,construction_approval=False,
                limitations=['Conservative full-axis wall alignment; staggered rooms may need custom grids',
                             'Only rectangular envelope and slab opening checks; no door/window coordination yet',
                             'Ranking is geometric, not load capacity or cost optimization'])
