"""Wall geometry generator for architectural floor plans.

Generates actual wall polygons from room boundaries, distinguishing
exterior walls (exposed to open air) from shared interior walls
with configurable thicknesses.

Key principle: each of a room's four edges is classified as either
exposed (no other room shares that edge → exterior wall) or shared
(with another room → interior wall). This is independent of plot
boundary location — exposure is what makes a wall exterior.
"""

from typing import List, Dict, Any, Tuple


WALL_THICKNESS_EXTERIOR = 0.75  # 9 inches in feet
WALL_THICKNESS_INTERIOR = 0.375  # 4.5 inches in feet


def _calculate_room_boundary(room: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """Calculate the boundary rectangle of a room: (x1, z1, x2, z2)."""
    x = room['x']
    z = room['z']
    w = room['width']
    l = room['length']
    return (x, z, x + w, z + l)


def _edges_overlap(room: Dict[str, Any], edge: str, other: Dict[str, Any]) -> bool:
    """Check if another room overlaps a specific edge of this room.

    Returns True if *other*'s boundary overlaps the given edge of *room*
    with non-zero length. Edge names: 'left', 'right', 'bottom', 'top'.
    """
    x, z, w, l = room['x'], room['z'], room['width'], room['length']
    ox, oz, ow, ol = other['x'], other['z'], other['width'], other['length']

    if edge == 'left':
        # This room's left edge at x; other shares it if other's right edge is at x
        # and z-ranges overlap
        if abs(ox + ow - x) < 0.01:
            s = max(z, oz)
            e = min(z + l, oz + ol)
            return e - s > 0.01
    elif edge == 'right':
        # This room's right edge at x+w; other shares it if other's left edge is at x+w
        if abs(ox - (x + w)) < 0.01:
            s = max(z, oz)
            e = min(z + l, oz + ol)
            return e - s > 0.01
    elif edge == 'bottom':
        # This room's bottom edge at z; other shares it if other's top edge is at z
        if abs(oz + ol - z) < 0.01:
            s = max(x, ox)
            e = min(x + w, ox + ow)
            return e - s > 0.01
    elif edge == 'top':
        # This room's top edge at z+l; other shares it if other's bottom edge is at z+l
        if abs(oz - (z + l)) < 0.01:
            s = max(x, ox)
            e = min(x + w, ox + ow)
            return e - s > 0.01
    return False


def _classify_edge(room: Dict[str, Any], edge: str, all_rooms: List[Dict[str, Any]]) -> str:
    """Classify a room edge as 'exterior' or 'interior'.

    'exterior' if no other room overlaps this edge (it is exposed to open air).
    'interior' if some other room shares this edge.
    """
    for other in all_rooms:
        if other is room:
            continue
        if _edges_overlap(room, edge, other):
            return 'interior'
    return 'exterior'


def _create_exterior_wall_polygon_for_edge(room: Dict[str, Any], edge: str) -> List[Tuple[float, float]]:
    """Create an exterior wall polygon for a given exposed room edge.

    The wall extends WALL_THICKNESS_EXTERIOR outward from the room,
    perpendicular to the edge.

    For 'left' edge: wall sits to the left of the room (x decreases).
    For 'right' edge: wall sits to the right of the room (x increases).
    For 'bottom' edge: wall sits below the room (z decreases).
    For 'top' edge: wall sits above the room (z increases).
    """
    x, z, w, l = room['x'], room['z'], room['width'], room['length']
    thickness = WALL_THICKNESS_EXTERIOR

    if edge == 'left':
        # Left edge at x; wall extends from x-thickness to x
        return [
            (x - thickness, z),
            (x - thickness, z + l),
            (x, z + l),
            (x, z),
        ]
    elif edge == 'right':
        # Right edge at x+w; wall extends from x+w to x+w+thickness
        return [
            (x + w, z),
            (x + w, z + l),
            (x + w + thickness, z + l),
            (x + w + thickness, z),
        ]
    elif edge == 'bottom':
        # Bottom edge at z; wall extends from z-thickness to z
        return [
            (x, z - thickness),
            (x + w, z - thickness),
            (x + w, z),
            (x, z),
        ]
    elif edge == 'top':
        # Top edge at z+l; wall extends from z+l to z+l+thickness
        return [
            (x, z + l),
            (x + w, z + l),
            (x + w, z + l + thickness),
            (x, z + l + thickness),
        ]
    return []


def _create_interior_wall_polygon_for_edge(room_a: Dict[str, Any], room_b: Dict[str, Any],
                                           edge: str) -> List[Tuple[float, float]]:
    """Create an interior wall polygon shared between two rooms.

    The wall sits between the two rooms with WALL_THICKNESS_INTERIOR total,
    half on each side of the shared boundary edge.

    For 'left/right' edges (vertical walls): wall is at the shared x coordinate,
    extending half-thickness on each side in x.
    For 'bottom/top' edges (horizontal walls): wall is at the shared z coordinate,
    extending half-thickness on each side in z.
    """
    x_a, z_a, w_a, l_a = room_a['x'], room_a['z'], room_a['width'], room_a['length']
    x_b, z_b, w_b, l_b = room_b['x'], room_b['z'], room_b['width'], room_b['length']
    half = WALL_THICKNESS_INTERIOR / 2  # 0.1875 ft per side

    if edge in ('left', 'right'):
        # Vertical shared wall
        if edge == 'left':
            wall_x = x_a
        else:  # 'right'
            wall_x = x_a + w_a

        # Determine shared z range
        s = max(z_a, z_b)
        e = min(z_a + l_a, z_b + l_b)

        return [
            (wall_x - half, s),
            (wall_x - half, e),
            (wall_x + half, e),
            (wall_x + half, s),
        ]
    else:  # 'bottom' or 'top'
        # Horizontal shared wall
        s = max(x_a, x_b)
        e = min(x_a + w_a, x_b + w_b)

        if edge == 'bottom':
            wall_z = z_a
        else:  # 'top'
            wall_z = z_a + l_a

        return [
            (s, wall_z - half),
            (e, wall_z - half),
            (e, wall_z + half),
            (s, wall_z + half),
        ]
    return []


def generate_walls(rooms: List[Dict[str, Any]], plot_width: float = None, plot_length: float = None) -> Dict[str, Any]:
    """Generate wall geometry from room placements.

    Creates wall polygons distinguishing exterior (exposed) from interior
    (shared between rooms) walls.

    Exterior walls have thickness WALL_THICKNESS_EXTERIOR (0.75 ft) and
    extend from the room edge into open air.

    Interior walls have thickness WALL_THICKNESS_INTERIOR (0.375 ft) total,
    with half the thickness on each side of the shared boundary.

    Shared walls between two rooms are generated exactly once, even when
    both rooms participate in the pair.

    Note: plot_width and plot_length are accepted for backward compatibility
    but are not used in the exposure classification — walls are classified
    by whether another room shares the edge, not by plot-boundary location.

    Args:
        rooms: List of room dicts with 'x', 'z', 'width', 'length', 'id', 'type' keys
        plot_width: Plot width in feet (accepted for compatibility; not used)
        plot_length: Plot length in feet (accepted for compatibility; not used)

    Returns:
        Dict with:
        - 'exterior_walls': list of wall polygons [((x1,z1), (x2,z2), (x3,z3), (x4,z4)), ...]
        - 'interior_walls': list of wall polygons with thickness info
        - 'wall_thicknesses': dict mapping wall identifiers to thickness
        - 'wall_layers': dict mapping wall types to DXF layer names
    """
    exterior_walls = []
    interior_walls = []
    wall_thicknesses = {}
    wall_layers = {}

    # Track which room-pair+edge has already had an interior wall generated,
    # to avoid duplicates when both rooms would generate the same shared wall.
    generated_interior_keys = set()

    for room in rooms:
        room_id = room['id']

        # Process each of the room's four edges independently
        edges = ['left', 'right', 'bottom', 'top']

        for edge in edges:
            edge_type = _classify_edge(room, edge, rooms)

            if edge_type == 'exterior':
                # This edge is exposed to open air → create exterior wall polygon
                poly = _create_exterior_wall_polygon_for_edge(room, edge)
                if poly:
                    exterior_walls.append(poly)
                    wall_thicknesses[f"{room_id}_{edge}_ext"] = WALL_THICKNESS_EXTERIOR
                    wall_layers[f"{room_id}_{edge}_ext"] = 'WALLS_EXTERIOR'

            else:  # interior — this edge is shared with another room
                # Find the specific other room that shares this edge
                shared_with = None
                for other in rooms:
                    if other is room:
                        continue
                    if _edges_overlap(room, edge, other):
                        shared_with = other
                        break

                if shared_with is None:
                    # Should not happen, but fallback to exterior
                    poly = _create_exterior_wall_polygon_for_edge(room, edge)
                    if poly:
                        exterior_walls.append(poly)
                    continue

                # Generate interior wall only once per shared room-pair,
                # to avoid double-generation when both rooms process the
                # same physical wall (e.g., room_a's right edge / room_b's left edge).
                # Use sorted room IDs as the canonical key (the shared edge
                # is the same physical wall regardless of which room's edge name we use).
                pair_key = tuple(sorted([room_id, shared_with['id']]))
                if pair_key in generated_interior_keys:
                    continue  # already generated for this room-pair
                generated_interior_keys.add(pair_key)

                poly = _create_interior_wall_polygon_for_edge(room, shared_with, edge)
                if poly:
                    interior_walls.append(poly)
                    wall_thicknesses[pair_key] = WALL_THICKNESS_INTERIOR
                    wall_layers[pair_key] = 'WALLS_INTERIOR'

    return {
        'exterior_walls': exterior_walls,
        'interior_walls': interior_walls,
        'wall_thicknesses': wall_thicknesses,
        'wall_layers': wall_layers,
    }


def validate_walls_against_boundary(walls_data: Dict[str, Any], plot_width: float, plot_length: float) -> List[str]:
    """Validate that wall geometry stays within the permitted building boundary.

    Returns list of error messages if any wall extends beyond the boundary.
    """
    errors = []

    # Check exterior walls don't extend beyond plot
    for wall in walls_data.get('exterior_walls', []):
        for vertex in wall:
            x, z = vertex
            if x < 0 or x > plot_width or z < 0 or z > plot_length:
                errors.append(f"Exterior wall vertex ({x:.2f}, {z:.2f}) extends beyond plot boundary")

    # Check interior walls don't extend beyond plot
    for wall in walls_data.get('interior_walls', []):
        for vertex in wall:
            x, z = vertex
            if x < 0 or x > plot_width or z < 0 or z > plot_length:
                errors.append(f"Interior wall vertex ({x:.2f}, {z:.2f}) extends beyond plot boundary")

    return errors


def walls_to_json_payload(walls_data: Dict[str, Any], room_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Convert wall generation data to JSON payload for floorplan output.

    Includes wall thickness and layer information alongside room data.
    """
    payload = {
        'wall_thicknesses': walls_data.get('wall_thicknesses', {}),
        'wall_layers': walls_data.get('wall_layers', {}),
        'exterior_wall_count': len(walls_data.get('exterior_walls', [])),
        'interior_wall_count': len(walls_data.get('interior_walls', [])),
    }

    # Add per-wall geometry info (simplified)
    if walls_data.get('exterior_walls'):
        payload['exterior_walls_summary'] = [
            {
                'key': list(walls_data.get('wall_thicknesses', {}).keys())[i] if i < len(walls_data.get('wall_thicknesses', {})) else 'unknown',
                'wall_type': 'exterior',
                'vertex_count': len(wall),
            }
            for i, wall in enumerate(walls_data['exterior_walls'][:10])
        ]

    if walls_data.get('interior_walls'):
        payload['interior_walls_summary'] = [
            {
                'key': list(walls_data.get('wall_thicknesses', {}).keys())[i] if i < len(walls_data.get('wall_thicknesses', {})) else 'unknown',
                'wall_type': 'interior',
                'vertex_count': len(wall),
            }
            for i, wall in enumerate(walls_data['interior_walls'][:10])
        ]

    return payload