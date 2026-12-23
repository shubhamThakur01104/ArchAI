"""Compatibility entry point for CP-SAT furniture optimization."""
from archai.layout.furniture_placement import place_furniture
from archai.layout.circulation_analysis import analyze_circulation
from archai.layout.door_collision import detect_collisions


def optimize_furniture(rooms, walls_data, requests, *, max_attempts=12, passage_ft=2.5, grid_ft=.25):
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
        raise ValueError('max_attempts must be between 1 and 100')
    rooms=list(rooms)
    openings=walls_data['openings']
    furniture=place_furniture(rooms, requests, openings=openings,
        passage_ft=passage_ft, circulation_grid_ft=grid_ft)
    circulation=analyze_circulation(dict(rooms=rooms, openings=openings, furniture=furniture),
        passage_ft=passage_ft, grid_ft=grid_ft)
    collisions=detect_collisions(walls_data, furniture['placed'])
    unresolved={rid for rid,status in furniture.get('room_statuses',{}).items()
                if status=='circulation_unresolved'}
    unresolved.update(rid for rid, detail in circulation.get('rooms', {}).items() if detail.get('inaccessible_fixtures') or not detail.get('all_doorways_connected', True))
    score=(len(set(circulation['unreachable_rooms']) | unresolved),len(collisions),len(furniture['unplaced']))
    return dict(furniture=furniture,circulation=circulation,collisions=collisions,
        score=score,attempts=[dict(score=score,solver='cp_sat')],improved=False,
        requires_review=any(score))
