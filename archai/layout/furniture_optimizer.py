"""Bounded furniture optimization with independent geometry checks."""
from archai.layout.furniture_placement import place_furniture
from archai.layout.circulation_analysis import analyze_circulation
from archai.layout.door_collision import detect_collisions


def optimize_furniture(rooms, walls_data, requests, *, max_attempts=12, passage_ft=2.5, grid_ft=.25):
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
        raise ValueError('max_attempts must be between 1 and 100')
    rooms=list(rooms)
    requests=list(requests)
    openings=walls_data['openings']
    best=None
    attempts=[]
    # At most one alternate lattice: avoid multiplying the existing
    # per-room CP-SAT search budget by the full compatibility attempt limit.
    for placement_grid in (.5, .375)[:min(max_attempts,2)]:
        furniture=place_furniture(rooms, requests, openings=openings,
            grid_ft=placement_grid, passage_ft=passage_ft, circulation_grid_ft=grid_ft)
        circulation=analyze_circulation(dict(rooms=rooms, openings=openings, furniture=furniture),
            passage_ft=passage_ft, grid_ft=grid_ft)
        collisions=detect_collisions(walls_data, furniture['placed'])
        unresolved={rid for rid,status in furniture.get('room_statuses',{}).items()
                    if status=='circulation_unresolved'}
        unresolved.update(rid for rid, detail in circulation.get('rooms', {}).items() if detail.get('inaccessible_fixtures') or not detail.get('all_doorways_connected', True))
        score=(len(set(circulation['unreachable_rooms']) | unresolved),len(collisions),len(furniture['unplaced']))
        attempts.append(dict(score=score,solver='cp_sat',placement_grid_ft=placement_grid))
        if best is None or score<best['score']:
            best=dict(furniture=furniture,circulation=circulation,collisions=collisions,score=score)
        if not any(score): break
    return dict(best,attempts=attempts,improved=best['score']<attempts[0]['score'],
                requires_review=any(best['score']))
