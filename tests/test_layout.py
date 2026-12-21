"""Tests for ArchAI layout solver and validators.

Covers:
- Valid placement
- Overlapping rooms detection
- Out-of-bound rooms detection
- Impossible layout rejection
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from archai.layout.solver import solve_layout
from archai.layout.validator import (
    validate_layout,
    validate_room_dimensions,
    validate_bounds,
    validate_no_overlaps,
)
from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry


# ---------- Valid placement ----------

def test_valid_placement_solves():
    """Four rooms with exact dimensions fit in a 30x40 plot."""
    rooms = [
        {'id': 'bedroom', 'type': 'bedroom', 'width': 12.0, 'length': 14.0},
        {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 16.0},
        {'id': 'kitchen', 'type': 'kitchen', 'width': 10.0, 'length': 10.0},
        {'id': 'bathroom', 'type': 'bathroom', 'width': 6.0, 'length': 8.0},
    ]
    result = solve_layout(30.0, 40.0, rooms, max_workers=1, max_time_seconds=10.0)

    assert result['status'] == 'solved', f"Solver failed: {result.get('validation')}"
    assert len(result['rooms']) == 4

    # Exact dimensions preserved
    placed = {r['id']: r for r in result['rooms']}
    for room in rooms:
        assert room['id'] in placed, f"Room {room['id']} missing from solution"
        assert abs(placed[room['id']]['width'] - room['width']) < 0.01, \
            f"{room['id']} width mismatch: {placed[room['id']]['width']} != {room['width']}"
        assert abs(placed[room['id']]['length'] - room['length']) < 0.01, \
            f"{room['id']} length mismatch: {placed[room['id']]['length']} != {room['length']}"

    # Total area verification (regression test for reporting accuracy)
    total_area = sum(r['width'] * r['length'] for r in result['rooms'])
    expected_area = 168 + 224 + 100 + 48  # 540 sq ft
    assert total_area == expected_area, \
        f"Total area mismatch: got {total_area}, expected {expected_area}"
    plot_area = 30.0 * 40.0
    pct = total_area / plot_area * 100
    assert abs(pct - 45.0) < 0.1, \
        f"Area percentage mismatch: got {pct}%, expected 45.0%"

    # No overlaps
    assert validate_no_overlaps(result['rooms'])['valid']

    # Within bounds
    assert validate_bounds(30.0, 40.0, result['rooms'])['valid']


# ---------- Overlap detection ----------

def test_overlap_detection():
    """Two rooms placed at the same location are reported as overlapping."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
        {'id': 'b', 'type': 'kitchen', 'x': 5.0, 'z': 5.0, 'width': 10.0, 'length': 10.0},
    ]
    result = validate_no_overlaps(rooms)
    assert not result['valid']
    assert any('overlap' in e.lower() for e in result['errors'])


def test_no_false_overlap_when_adjacent():
    """Rooms sharing an edge are not flagged as overlapping."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
        {'id': 'b', 'type': 'kitchen', 'x': 10.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
    ]
    result = validate_no_overlaps(rooms)
    assert result['valid'], f"False positive overlap: {result['errors']}"


# ---------- Bounds checking ----------

def test_out_of_bound_detection():
    """A room extending past the plot edge is reported."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': 25.0, 'z': 35.0, 'width': 10.0, 'length': 10.0},
    ]
    result = validate_bounds(30.0, 40.0, rooms)
    assert not result['valid']
    assert len(result['errors']) >= 1


def test_negative_coordinates_rejected():
    """A room placed with negative origin is reported."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': -1.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
    ]
    result = validate_bounds(30.0, 40.0, rooms)
    assert not result['valid']


# ---------- Impossible layout ----------

def test_impossible_layout_fails():
    """Rooms whose total area exceeds the plot cannot be solved."""
    rooms = [
        {'id': 'big1', 'type': 'bedroom', 'width': 28.0, 'length': 38.0},
        {'id': 'big2', 'type': 'living_room', 'width': 28.0, 'length': 38.0},
    ]
    result = solve_layout(30.0, 40.0, rooms, max_workers=1, max_time_seconds=10.0)
    assert result['status'] != 'solved'
    assert not result['validation']['passed']


def test_impossible_exact_dimensions_fail():
    """Exact dimensions that cannot tile the plot are rejected, not silently resized."""
    # Two 20x30 rooms cannot both fit inside a 30x40 plot without overlap
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'width': 20.0, 'length': 30.0},
        {'id': 'b', 'type': 'kitchen', 'width': 20.0, 'length': 30.0},
    ]
    result = solve_layout(30.0, 40.0, rooms, max_workers=1, max_time_seconds=10.0)
    assert result['status'] != 'solved'
    assert not result['validation']['passed']


# ---------- DXF export ----------

def test_dxf_export_and_verify(tmp_path):
    """Exported DXF reopens and contains the expected room count."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': 0.75, 'z': 0.75, 'width': 10.0, 'length': 10.0},
        {'id': 'b', 'type': 'kitchen', 'x': 11.125, 'z': 0.75, 'width': 10.0, 'length': 10.0},
    ]
    dxf_path = str(tmp_path / 'test_layout.dxf')
    assert export_layout_dxf(30.0, 40.0, rooms, dxf_path)

    result = verify_dxf_geometry(dxf_path, rooms)
    assert result['valid'], f"DXF verification failed: {result['errors']}"
    assert result['room_count'] == 2


# ---------- Validator consistency ----------

def test_validators_agree_on_valid_layout():
    """All four validators pass on a known-good manual layout."""
    rooms = [
        {'id': 'a', 'type': 'bedroom', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
        {'id': 'b', 'type': 'kitchen', 'x': 10.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
        {'id': 'c', 'type': 'bathroom', 'x': 0.0, 'z': 10.0, 'width': 6.0, 'length': 8.0},
    ]
    assert validate_layout(30.0, 40.0, rooms)['valid']
    assert validate_bounds(30.0, 40.0, rooms)['valid']
    assert validate_no_overlaps(rooms)['valid']