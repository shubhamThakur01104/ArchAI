import pytest
from archai.homeai.candidate_quality import evaluate_spatial_composition


def room(x, z, width, length):
    return dict(x=x, z=z, width=width, length=length)


def test_rectangle():
    m = evaluate_spatial_composition([room(0, 0, 10, 8)])
    assert m["rooms_to_bbox_pct"] == pytest.approx(100)
    assert m["enclosed_void_sqft"] == pytest.approx(0)
    assert m["footprint_corners"] == 4


def test_l_shape():
    m = evaluate_spatial_composition([room(0, 0, 8, 4), room(0, 4, 4, 4)])
    assert m["rooms_to_bbox_pct"] == pytest.approx(75)
    assert m["enclosed_void_sqft"] == pytest.approx(0)
    assert m["footprint_corners"] == 6


def test_enclosed_void():
    m = evaluate_spatial_composition([
        room(0, 0, 10, 2), room(0, 8, 10, 2),
        room(0, 2.5, 2, 5), room(8, 2.5, 2, 5),
    ])
    assert m["rooms_to_bbox_pct"] == pytest.approx(60)
    assert m["enclosed_void_sqft"] == pytest.approx(36)
    assert m["footprint_corners"] == 4
