"""Vertical architectural datum schedule in feet; no inferred code dimensions."""
from math import isfinite


def _dimension(value, *, zero=False):
    if isinstance(value,bool):
        raise ValueError('Expected numeric dimension')
    value=float(value)
    if not isfinite(value) or value<0 or (not zero and value==0):
        raise ValueError('Invalid vertical dimension')
    return value


def build_vertical_levels(storeys, *, plinth_ft, parapet_ft=0):
    """Ordered ground-to-top storeys with explicit clear wall and slab heights.

    Ground datum is zero. Each clear wall begins at its finished floor datum;
    slab thickness is the interval from clear wall top to next floor datum.
    Finishes must be included by the caller where applicable.
    """
    if not 1<=len(storeys)<=10:
        raise ValueError('Expected 1–10 storeys')
    plinth=_dimension(plinth_ft,zero=True)
    parapet=_dimension(parapet_ft,zero=True)
    floor=plinth
    levels=[]; ids=set()
    for s in storeys:
        sid=s['id']
        if not isinstance(sid,str) or not sid.strip() or sid in ids:
            raise ValueError('Unique nonempty storey IDs required')
        ids.add(sid)
        clear=_dimension(s['wall_height_ft'])
        slab=_dimension(s['slab_thickness_ft'])
        ceiling=floor+clear
        top=ceiling+slab
        if not isfinite(top) or not floor<ceiling<top:
            raise ValueError('Invalid accumulated storey elevation')
        levels.append(dict(id=sid,floor_ft=floor,ceiling_ft=ceiling,
            slab_top_ft=top,wall_height_ft=clear,slab_thickness_ft=slab))
        floor=top
    roof=floor+parapet
    if not isfinite(roof) or (parapet and roof<=floor):
        raise ValueError('Invalid roof elevation')
    return dict(units='ft',ground_ft=0.,plinth_ft=plinth,storeys=levels,
        roof_slab_top_ft=floor,parapet_ft=parapet,total_height_ft=roof,
        conceptual=True,requires_review=True,
        limitations=['Flat roof datum only; no roof slope or terrain model',
                     'No structural sizing or building regulation verification'])


def resolve_opening_levels(schedule, storey_id, openings, opening_levels):
    """Convert explicit local sill/head levels to common ground datum."""
    matches=[s for s in schedule['storeys'] if s['id']==storey_id]
    if len(matches)!=1:
        raise ValueError('Unknown storey')
    level=matches[0]
    ids=[o['id'] for o in openings]
    if len(set(ids))!=len(ids) or set(ids)!=set(opening_levels):
        raise ValueError('Explicit opening levels required for each unique opening')
    result={}
    for o in openings:
        oid=o['id']; spec=opening_levels[oid]
        sill=_dimension(spec['sill_ft'],zero=True)
        head=_dimension(spec['head_ft'])
        if not sill<head<=level['wall_height_ft']:
            raise ValueError('Opening outside clear wall height')
        if o['kind'] not in ('door','window'):
            raise ValueError('Unsupported opening kind')
        if o['kind']=='door' and sill!=0:
            raise ValueError('Door sill must match floor datum in this model')
        bottom=level['floor_ft']+sill
        top=level['floor_ft']+head
        if not bottom<top<=level['ceiling_ft']:
            raise ValueError('Invalid absolute opening elevation')
        result[oid]=dict(sill_ft=sill,head_ft=head,
            absolute_sill_ft=bottom,absolute_head_ft=top)
    return result
