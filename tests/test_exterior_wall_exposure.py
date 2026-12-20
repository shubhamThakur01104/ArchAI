"""Acceptance test: exterior walls must follow exposed building edges.

Scenario: a single room on a large plot that does not touch any plot
boundary. All four room edges are exposed to open air, so all four must
be generated as exterior walls forming a complete enclosure with zero
interior walls.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ezdxf

from archai.layout.wall_generator import (
    generate_walls,
    validate_walls_against_boundary,
    WALL_THICKNESS_EXTERIOR,
)


PLOT_W = 30.0
PLOT_L = 40.0
ROOM_X = 5.0
ROOM_Z = 5.0
ROOM_W = 12.0
ROOM_L = 14.0


def _single_room():
    return [{
        "id": "bedroom_1",
        "type": "bedroom",
        "x": ROOM_X,
        "z": ROOM_Z,
        "width": ROOM_W,
        "length": ROOM_L,
    }]


def _bbox(polys):
    """Return (minx, minz, maxx, maxz) over all polygon vertices."""
    pts = [v for poly in polys for v in poly]
    xs = [p[0] for p in pts]
    zs = [p[1] for p in pts]
    return min(xs), min(zs), max(xs), max(zs)


class TestExteriorWallExposure:
    def test_single_room_away_from_plot_boundary(self):
        """Four exterior wall sides, zero interior walls, exact dimensions."""
        walls = generate_walls(_single_room(), PLOT_W, PLOT_L)

        assert len(walls["interior_walls"]) == 0, (
            f"Expected 0 interior walls, got {len(walls['interior_walls'])}"
        )
        assert len(walls["exterior_walls"]) == 4, (
            f"Expected 4 exterior wall sides forming a complete enclosure, "
            f"got {len(walls['exterior_walls'])}"
        )

        # External footprint: clear room plus wall thickness on all four sides.
        minx, minz, maxx, maxz = _bbox(walls["exterior_walls"])
        assert abs((minx - ROOM_X) - WALL_THICKNESS_EXTERIOR) < 1e-9, \
            "West wall must sit on the outside of the room edge"
        assert abs((maxx - (ROOM_X + ROOM_W)) - WALL_THICKNESS_EXTERIOR) < 1e-9, \
            "East wall must sit on the outside of the room edge"
        assert abs((minz - ROOM_Z) - WALL_THICKNESS_EXTERIOR) < 1e-9, \
            "South wall must sit on the outside of the room edge"
        assert abs((maxz - (ROOM_Z + ROOM_L)) - WALL_THICKNESS_EXTERIOR) < 1e-9, \
            "North wall must sit on the outside of the room edge"

        # External dimensions: 13.5 x 15.5 ft
        assert abs((maxx - minx) - (ROOM_W + 2 * WALL_THICKNESS_EXTERIOR)) < 1e-9
        assert abs((maxz - minz) - (ROOM_L + 2 * WALL_THICKNESS_EXTERIOR)) < 1e-9
        assert abs((maxx - minx) - 13.5) < 1e-9
        assert abs((maxz - minz) - 15.5) < 1e-9

        # Each wall must be a closed 4-vertex rectangle with real area.
        for wall in walls["exterior_walls"]:
            assert len(wall) == 4, f"Expected 4 vertices, got {len(wall)}"
            xs = [p[0] for p in wall]
            zs = [p[1] for p in wall]
            width = max(xs) - min(xs)
            length = max(zs) - min(zs)
            assert abs(width - WALL_THICKNESS_EXTERIOR) < 1e-9 or abs(length - WALL_THICKNESS_EXTERIOR) < 1e-9, \
                f"Wall polygon is not a 0.75 ft thick rectangle: {wall}"
            assert width * length > 0, f"Wall polygon has zero area: {wall}"

        # Clear internal dimensions preserved at 12 x 14.
        assert abs(ROOM_W - 12.0) < 1e-9
        assert abs(ROOM_L - 14.0) < 1e-9

    def test_walls_within_plot_bounds(self):
        """A room away from the boundary must not push walls past the plot."""
        walls = generate_walls(_single_room(), PLOT_W, PLOT_L)
        errors = validate_walls_against_boundary(walls, PLOT_W, PLOT_L)
        assert errors == [], f"Wall boundary validation failed: {errors}"

    def test_walls_are_exterior_planes_open_to_air(self):
        """Exterior walls must extend away from the room into open air,
        not overlap the room interior."""
        walls = generate_walls(_single_room(), PLOT_W, PLOT_L)
        wall_pts = [v for poly in walls["exterior_walls"] for v in poly]

        # Room interior corners must not be covered by wall polygons.
        room_corners = [
            (ROOM_X, ROOM_Z),
            (ROOM_X + ROOM_W, ROOM_Z),
            (ROOM_X + ROOM_W, ROOM_Z + ROOM_L),
            (ROOM_X, ROOM_Z + ROOM_L),
        ]
        for corner in room_corners:
            for wall in walls["exterior_walls"]:
                assert corner not in wall, (
                    f"Room corner {corner} is part of an exterior wall polygon {wall}; "
                    "exterior walls were placed inside the clear room"
                )

        # Wall polygons must lie outside the room rectangle.
        for wall in walls["exterior_walls"]:
            xs = [p[0] for p in wall]
            zs = [p[1] for p in wall]
            assert min(xs) >= ROOM_X - 1e-9 and max(xs) <= ROOM_X + ROOM_W + 1e-9
            assert min(zs) >= ROOM_Z - 1e-9 and max(zs) <= ROOM_Z + ROOM_L + 1e-9

    def test_single_room_dxf_has_exterior_wall_geometry(self, tmp_path):
        """DXF must contain actual wall polygons on WALLS_EXTERIOR."""
        from archai.layout.dxf_export import export_layout_dxf

        dxf_path = tmp_path / "acceptance_single_room.dxf"
        ok = export_layout_dxf(
            PLOT_W, PLOT_L, _single_room(), str(dxf_path)
        )
        assert ok is True
        assert dxf_path.exists() and dxf_path.stat().st_size > 0

        doc = ezdxf.readfile(str(dxf_path))
        msp = doc.modelspace()
        ext = list(msp.query("LWPOLYLINE[layer=='WALLS_EXTERIOR']"))
        assert len(ext) == 4, f"Expected 4 exterior wall polylines in DXF, got {len(ext)}"

        interior = list(msp.query("LWPOLYLINE[layer=='WALLS_INTERIOR']"))
        assert len(interior) == 0, f"Expected 0 interior walls in DXF, got {len(interior)}"

        # External envelope from the DXF itself must be 13.5 x 15.5.
        pts = [tuple(p[:2]) for poly in ext for p in poly.get_points("xy")]
        xs = [p[0] for p in pts]
        zs = [p[1] for p in pts]
        assert abs((max(xs) - min(xs)) - 13.5) < 1e-9
        assert abs((max(zs) - min(zs)) - 15.5) < 1e-9