"""Bounded search over furniture packing orders, preserving solved geometry."""
from itertools import islice, permutations
from archai.layout.furniture_placement import place_furniture
from archai.layout.circulation_analysis import analyze_circulation
from archai.layout.door_collision import detect_collisions


def optimize_furniture(rooms, walls_data, requests, *, max_attempts=12, passage_ft=2.5, grid_ft=.25):
    """Prioritize reachable rooms, then fewer collisions, then placed items."""
    if not isinstance(max_attempts, int) or not 1 <= max_attempts <= 100:
        raise ValueError('max_attempts must be between 1 and 100')
    rooms, requests = list(rooms), list(requests)
    openings = walls_data['openings']
    orders = [requests, sorted(requests, key=lambda f: -f['width']*f['length']), list(reversed(requests))]
    orders.extend(islice(permutations(requests), max_attempts))
    seen = set(); best = None; history = []
    # Try different spatial preferences before spending the budget on permutations.
    variants = [(requests, bias) for bias in range(8)] + [(order, 0) for order in orders]
    for order, bias in variants:
        key = (tuple(f['id'] for f in order), bias)
        if key in seen: continue
        if len(history) >= max_attempts: break
        seen.add(key)
        furniture = place_furniture(rooms, order, openings=openings, placement_bias=bias)
        circulation = analyze_circulation(dict(rooms=rooms, openings=openings, furniture=furniture), passage_ft=passage_ft, grid_ft=grid_ft)
        collisions = detect_collisions(walls_data, furniture['placed'])
        score = (len(circulation['unreachable_rooms']), len(collisions), len(furniture['unplaced']))
        history.append(dict(order=key[0], placement_bias=bias, score=score))
        if best is None or score < best['score']:
            best = dict(furniture=furniture, circulation=circulation, collisions=collisions, score=score)
        if score == (0,0,0): break
    return dict(**best, attempts=history, improved=best['score'] < history[0]['score'], requires_review=any(best['score']))
