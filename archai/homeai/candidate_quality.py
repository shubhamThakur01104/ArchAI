"""Evaluate realized candidate geometry without exporting or relocating openings."""
from ..layout.furniture_optimizer import optimize_furniture
from ..layout.furniture_geometry import audit_furniture
from ..layout.ventilation_analysis import assess_ventilation
from .planning_rules import validate_access_graph

def evaluate_candidate_quality(rooms, cut, intent, connections, *, blocked_sides=(), optimized=None):
    # Reuse only the optimizer result for these exact rooms and door specs.
    # Adding windows leaves the sampled door circulation unchanged, but
    # collision checks and the independent audit must use the final cut.
    if optimized is None:
        furniture = optimize_furniture(rooms, cut, intent["furniture_requests"])
    else:
        from ..layout.door_collision import detect_collisions
        furniture = dict(optimized)
        furniture["collisions"] = detect_collisions(cut, furniture["furniture"]["placed"])
        furniture["score"] = (optimized["score"][0], len(furniture["collisions"]),
                              len(furniture["furniture"]["unplaced"]))
    audit = audit_furniture(rooms, cut, furniture["furniture"]["placed"])
    privacy_errors = validate_access_graph(rooms, connections, intent["entrance_room"], intent["ensuite_owners"])
    ventilation = assess_ventilation(rooms, cut["openings"], blocked_sides=blocked_sides)
    unreachable, collisions, unplaced = furniture["score"]
    requested = len(intent["furniture_requests"])
    checks = {
        "privacy": "fail" if privacy_errors else "pass",
        "furniture_fit": "fail" if unplaced or collisions or audit["issues"] else "pass" if audit["status"] == "pass" or not requested else "unknown",
        "usable_circulation": "fail" if unreachable or furniture["circulation"]["requires_review"] or any(not d["all_doorways_connected"] for d in furniture["circulation"]["rooms"].values()) else "pass",
    }
    metrics = {
        "furniture": (requested-unplaced)/requested if requested else None,
        "privacy": 0.0 if privacy_errors else 1.0,
        "circulation_efficiency": None,
        "daylight": None,
    }
    return dict(checks=checks, metrics=metrics, privacy_errors=privacy_errors,
                furniture=furniture["furniture"], circulation=furniture["circulation"],
                collisions=furniture["collisions"], furniture_audit=audit,
                ventilation=ventilation, requires_review=any(v!="pass" for v in checks.values()) or ventilation["requires_review"],
                construction_approval=False)


def evaluate_spatial_composition(rooms):
    """Shared lightweight architectural ranking, before furniture optimization.

    Partition-centreline geometry is a proxy, not a certified wall footprint.
    Open exterior space is not treated as an enclosed void.
    """
    from shapely.geometry import box, Polygon
    from shapely.ops import unary_union
    from .candidate_contract import INTERIOR_PARTITION_FT
    half = INTERIOR_PARTITION_FT / 2
    shape = unary_union([box(r["x"]-half, r["z"]-half,
                             r["x"]+r["width"]+half,
                             r["z"]+r["length"]+half) for r in rooms])
    polygons = [shape] if shape.geom_type == "Polygon" else list(shape.geoms)
    void = sum(Polygon(ring).area for p in polygons
               if p.geom_type == "Polygon" for ring in p.interiors)
    perimeter = sum(p.exterior.length for p in polygons if p.geom_type == "Polygon")
    x,z,X,Z = shape.bounds
    span = (X-x)*(Z-z)
    # Measurement only: close gaps up to 9 inches using square buffers,
    # then restore the clear-room exterior extent. Keep ranking proxies intact.
    clear = unary_union([box(r["x"], r["z"], r["x"]+r["width"],
                             r["z"]+r["length"]) for r in rooms])
    closed = clear.buffer(0.375, join_style=2).buffer(-0.375, join_style=2)
    parts = [closed] if closed.geom_type == "Polygon" else list(closed.geoms)
    parts = [p for p in parts if p.geom_type == "Polygon"]
    clear_x, clear_z, clear_X, clear_Z = clear.bounds
    bbox_area = (clear_X-clear_x)*(clear_Z-clear_z)
    room_area = sum(r["width"]*r["length"] for r in rooms)
    corners = sum(len(p.simplify(1e-8, preserve_topology=True).exterior.coords)-1
                  for p in parts)
    return dict(rooms_to_bbox_pct=100*room_area/bbox_area if bbox_area else 0.0,
                enclosed_void_sqft=sum(Polygon(ring).area for p in parts for ring in p.interiors),
                footprint_corners=corners,
                enclosed_void_proxy_ft2=void, exterior_perimeter_proxy_ft=perimeter,
                footprint_fill=shape.area/span if span else 0.0,
                perimeter_efficiency=min(1.0, 4*shape.area**0.5/perimeter) if perimeter else 0.0)


def rank_production_candidate(placed_rooms, inputs, walls, doors, entrance, objectives, *,
                              require_window_hosts=False, window_specs=(), blocked_window_sides=(), reuse=None):
    """Rank a hard-validated candidate and return its diagnostic evidence."""
    diagnostics = {}
    # Compare realized, validated layouts rather than accepting the
    # first feasible topology regardless of its unused footprint.
    x0 = min(r['x'] for r in placed_rooms)
    z0 = min(r['z'] for r in placed_rooms)
    x1 = max(r['x'] + r['width'] for r in placed_rooms)
    z1 = max(r['z'] + r['length'] for r in placed_rooms)
    area = sum(r['width'] * r['length'] for r in placed_rooms)
    composition = evaluate_spatial_composition(placed_rooms)
    enclosed_void = composition['enclosed_void_proxy_ft2']
    exterior_perimeter = composition['exterior_perimeter_proxy_ft']
    bounding_unused = (x1-x0)*(z1-z0)-area
    # Prefer layouts without trapped residual space, then compact
    # footprints and simpler external boundaries. All hard checks
    # have already passed; no geometry is changed by this ranking.
    # NEU-008: assess realized access, not merely shared walls
    # or the proposed topology. Prefer direct kitchen/pantry access
    # among candidates that have passed all mandatory checks.
    from .topology_grammar import canonical
    dining_ids = {r['id'] for r in placed_rooms
                  if canonical(r['type']) in {'dining', 'dining_room', 'dining_area'}}
    service_ids = {r['id'] for r in placed_rooms
                   if canonical(r['type']) in {'kitchen', 'open_kitchen', 'pantry'}}
    # Use the topology score only as a preference until the final
    # opening report can independently verify the realized access.
    dining_preference = objectives.get('NEU-008_dining_access', 0.0)
    diagnostics['knowledge_preferences'] = {
        'NEU-008_proposed_direct_access_count': dining_preference,
        'NEU-008_applicable': bool(dining_ids and service_ids),
    }
    privacy_exposure = objectives.get('CHI-009_bedroom_exposure', 0.0)
    diagnostics['knowledge_preferences']['CHI-009_bedroom_exposure'] = privacy_exposure
    # CIR-001 / CHI-007: compare circulation provision and
    # graph route complexity after mandatory access validation.
    # These are proxies, not measured walking paths or clear widths.
    circulation_area = sum(r['width'] * r['length'] for r in placed_rooms
        if canonical(r['type']) in {'circulation', 'corridor', 'hallway',
                                    'passage', 'lobby', 'entrance_lobby'})
    circulation_fraction = circulation_area / area if area else 0.0
    circulation_cost = objectives.get('circulation_cost', 0.0)
    diagnostics['knowledge_preferences'].update({
        'CIR-001_circulation_area_ft2': circulation_area,
        'CIR-001_circulation_area_fraction': circulation_fraction,
        'CHI-007_topology_route_cost': circulation_cost,
    })
    # DIM-001: screen the actual requested furniture schedule
    # against clear room dimensions before selecting a layout.
    # Use the existing packing margin, not a new regulatory rule.
    # Necessary conditions only: no second furniture solver run.
    room_by_id = {r['id']: r for r in placed_rooms}
    furniture_area = {}
    furniture_fit_issues = []
    for item in inputs['furniture_requests']:
        rid = item['room_id']
        room = room_by_id[rid]
        w, l = item['width'], item['length']
        rw, rl = room['width'] - 1.0, room['length'] - 1.0
        if not ((w <= rw and l <= rl) or (l <= rw and w <= rl)):
            furniture_fit_issues.append(item['id'])
        furniture_area[rid] = furniture_area.get(rid, 0.0) + w*l
    crowded_rooms = sorted(rid for rid, occupied in furniture_area.items()
        if occupied > max(0.0, room_by_id[rid]['width']-1.0)
                      * max(0.0, room_by_id[rid]['length']-1.0))
    furniture_cost = len(furniture_fit_issues) + len(crowded_rooms)
    diagnostics['knowledge_preferences'].update({
        'DIM-001_oversize_furniture_ids': furniture_fit_issues,
        'DIM-001_insufficient_footprint_rooms': crowded_rooms,
        'DIM-001_preflight_cost': furniture_cost,
    })
    # Evaluate actual door/furniture reservations using the existing
    # bounded optimizer, without joint door refinement or export.
    # Only the production drawing path requests this extra check.
    functional_score = (0, 0, 0, 0)
    if require_window_hosts:
        from ..layout.opening_geometry import cut_openings
        from ..layout.furniture_optimizer import optimize_furniture
        from ..layout.furniture_geometry import audit_furniture
        cut = cut_openings(walls, doors + [entrance] + list(window_specs))
        fit = optimize_furniture(placed_rooms, cut, inputs['furniture_requests'],
                                 max_attempts=1)
        audit = audit_furniture(placed_rooms, cut, fit['furniture']['placed'])
        if reuse is not None and not any(fit['score']) and not audit['issues']:
            from copy import deepcopy
            reuse.update(deepcopy(dict(rooms=placed_rooms, walls=walls,
                specs=doors + [entrance], requests=inputs['furniture_requests'],
                passage_ft=2.5, grid_ft=.25, optimized=fit)))
        functional_score = (*fit['score'], len(audit['issues']))
        diagnostics['functional_clearance'] = {
            'score': list(functional_score),
            'audit_status': audit['status'],
            'issues': audit['issues'],
            'unplaced': fit['furniture']['unplaced'],
            'passage_ft': 2.5,
            'stage': 'initial_door_geometry',
        }
    # NEU-009: rank actual exterior opening exposure, not merely
    # room adjacency. Unknown climate and opening heights remain
    # unverified; do not activate conditional NBC area thresholds.
    ventilation_cost = (0, 0)
    if require_window_hosts:
        from ..layout.ventilation_analysis import assess_ventilation
        opening_geometry = cut
        ventilation = assess_ventilation(
            placed_rooms, opening_geometry['openings'],
            blocked_sides=blocked_window_sides)
        required = set(inputs['window_requests'])
        screened = [v for v in ventilation['rooms'] if v['room_id'] in required]
        missing = sorted(required - {v['room_id'] for v in screened
                                      if v['available_window_sides']})
        habitable = {r['id'] for r in placed_rooms
                     if any(t in canonical(r['type']) for t in ('bed', 'living', 'dining'))}
        cross = sorted(v['room_id'] for v in screened
                       if v['room_id'] in habitable and v['cross_ventilation_potential'])
        ventilation_cost = (len(missing), -len(cross))
        diagnostics['ventilation_screening'] = {
            'NEU-009_missing_exposed_window_rooms': missing,
            'NEU-009_cross_ventilation_potential_rooms': cross,
            'assessment': ventilation,
        }
    rank = (functional_score, furniture_cost, ventilation_cost, round(enclosed_void, 6), privacy_exposure, -dining_preference,
            circulation_cost, round(circulation_fraction, 6), round(bounding_unused, 6),
            round(exterior_perimeter, 6), (x1-x0)+(z1-z0))
    diagnostics['enclosed_void_proxy_ft2'] = enclosed_void
    diagnostics['exterior_perimeter_proxy_ft'] = exterior_perimeter
    diagnostics['bounding_unused_area_ft2'] = bounding_unused
    diagnostics['bounding_area_ft2'] = (x1-x0)*(z1-z0)
    diagnostics['spatial_composition'] = composition
    return rank, diagnostics
