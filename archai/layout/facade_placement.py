"""Conservative facade placement against explicit wall spans and keepouts."""
from math import isfinite
from shapely.geometry import box
from archai.layout.facade_components import build_component, place_component

EPS=1e-7


def _rect(values,n):
    b=tuple(map(float,values))
    if len(b)!=2*n or not all(map(isfinite,b)) or any(b[i]>=b[i+n] for i in range(n)):
        raise ValueError('Invalid bounds')
    return b


def _overlap(a,b):
    return all(min(a[i+3],b[i+3])-max(a[i],b[i])>EPS for i in range(3))


def propose_facade_components(requests, *, facade_spans, opening_keepouts,
                              allowed_bounds, structural_keepouts=(),
                              plot_geometry=None):
    """Greedy bounded placement in global feet.

    Each span: side, u_min/u_max (signed view coordinate), floor_ft,
    ceiling_ft, plane_ft (global z for north/south, x otherwise).
    Requests: id, side, component (build_component kwargs including kind),
    preferred_u_ft, bottom_ft; optional span_index restricts storey/face.
    Keepouts are explicit global (x,y,z,X,Y,Z) boxes including exterior
    opening access/swing volumes, not merely wall aperture rectangles.
    """
    if len(requests)>50 or not 1<=len(facade_spans)<=200:
        raise ValueError('Facade placement budget exceeded')
    if len(opening_keepouts)+len(structural_keepouts)>500:
        raise ValueError('Keepout budget exceeded')
    bounds=_rect(allowed_bounds,2)
    envelope=box(*bounds)
    keepouts=[_rect(b,3) for b in opening_keepouts]
    structural=[_rect(b,3) for b in structural_keepouts]
    spans=[]
    for i,s in enumerate(facade_spans):
        side=s['side']
        if side not in ('south','north','east','west'):
            raise ValueError('Invalid facade side')
        a,y,A,Y=_rect((s['u_min'],s['floor_ft'],s['u_max'],s['ceiling_ft']),2)
        plane=float(s['plane_ft'])
        if not isfinite(plane) or y<0:
            raise ValueError('Invalid facade plane')
        spans.append((i,side,a,y,A,Y,plane))
    ids=[r['id'] for r in requests]
    if any(not isinstance(i,str) or not i.strip() for i in ids) or len(set(ids))!=len(ids):
        raise ValueError('Unique component IDs required')
    placed=[]; unresolved=[]; occupied=[]
    for r in requests:
        component=build_component(**r['component'])
        side=r['side']; preferred=float(r['preferred_u_ft']); bottom=float(r['bottom_ft'])
        if side not in ('south','north','east','west') or not all(map(isfinite,(preferred,bottom))):
            raise ValueError('Invalid placement preference')
        if 'span_index' in r and (type(r['span_index']) is not int or not 0<=r['span_index']<len(spans)):
            raise ValueError('Invalid span index')
        w=component['width_ft']; h=component['height_ft']
        candidates=[]
        for i,s,a,y,A,Y,plane in spans:
            if s!=side or ('span_index' in r and r['span_index']!=i):
                continue
            if bottom<y or bottom+h>Y or A-a<w:
                continue
            for u in {a,A-w,min(max(preferred,a),A-w),(a+A-w)/2}:
                candidates.append((abs(u-preferred),i,u,plane))
        reasons=set()
        for _,i,u,plane in sorted(candidates):
            anchor={'south':(u,bottom,plane),'north':(-u,bottom,plane),
                    'east':(plane,bottom,u),'west':(plane,bottom,-u)}[side]
            candidate=place_component(component,component_id=r['id'],side=side,anchor_ft=anchor)
            solids=candidate['solids']
            if any(not envelope.covers(box(b[0],b[2],b[3],b[5])) for b in solids):
                reasons.add('outside_allowed_bounds'); continue
            if plot_geometry is not None and any(not plot_geometry.contains_rectangle(
                    b[0],b[2],b[3]-b[0],b[5]-b[2]) for b in solids):
                reasons.add('outside_survey_envelope'); continue
            if any(_overlap(b,k) for b in solids for k in keepouts):
                reasons.add('opening_keepout_conflict'); continue
            if any(_overlap(b,k) for b in solids for k in structural):
                reasons.add('structural_keepout_conflict'); continue
            if any(_overlap(b,k) for b in solids for k in occupied):
                reasons.add('component_conflict'); continue
            # Balcony access requires separate explicit coordination; do not
            # silently accept a decorative balcony as a usable platform.
            if component['kind']=='balcony':
                reasons.add('balcony_access_and_support_review_required'); continue
            candidate.update(span_index=i,preferred_u_ft=preferred,placed_u_ft=u)
            placed.append(candidate); occupied.extend(solids)
            break
        else:
            unresolved.append(dict(id=r['id'],reasons=sorted(reasons or {'no_matching_span'})))
    return dict(placed=placed,unresolved=unresolved,
                status='unresolved' if unresolved else 'proposed',
                survey_checked=plot_geometry is not None,
                conceptual=True,requires_review=True,
                limitations=['Explicit spans and keepouts must be verified by caller',
                             'Four candidate anchors per span; not exhaustive',
                             'No balcony access, attachment, structural safety or code approval',
                             'Contact allowed; no minimum clearance beyond supplied keepouts'])
