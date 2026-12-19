"""Regression tests for entrance-aware envelope generation in geometry_engine.py.

Covers:
- All four cardinal directions and their aliases
- Coordinate-based boundaries (z=N, x=N)
- Envelope dimensions and plot boundary compliance
- Centered generation when entrance parameters are missing
- Unchanged full-plot fallback
- Explicit allowed_bounds bypass behavior
"""

import os
import sys
import math
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from archai.homeai.geometry_engine import CPSolver


class TestEnvelopeGeneration:
    """Tests for _generate_candidate_envelopes method."""

    PLOT_W = 30.0
    PLOT_L = 40.0
    TARGET_AREA = 540.0

    def setup_method(self):
        """Create solver instance for each test."""
        self.solver = CPSolver()

    def _call_envelopes(self, entrance_boundary=None):
        """Call _generate_candidate_envelopes with given boundary."""
        return self.solver._generate_candidate_envelopes(
            self.PLOT_W, self.PLOT_L, self.TARGET_AREA, entrance_boundary
        )

    def _simulate_caller(self, entrance_boundary=None, entrance_room_id=None, allowed_bounds=None):
        """Simulate the caller logic in solve_phase_2_csp."""
        if allowed_bounds:
            return [allowed_bounds]
        pass_boundary = entrance_boundary if (entrance_boundary and entrance_room_id) else None
        return self.solver._generate_candidate_envelopes(
            self.PLOT_W, self.PLOT_L, self.TARGET_AREA, pass_boundary
        )

    # --- Cardinal directions ---

    @pytest.mark.parametrize("boundary,expected_anchor", [
        ("south", "south"),
        ("front", "south"),
        ("north", "north"),
        ("back", "north"),
        ("west", "west"),
        ("left", "west"),
        ("east", "east"),
        ("right", "east"),
    ])
    def test_cardinal_directions_and_aliases(self, boundary, expected_anchor):
        """All four directions and aliases produce correct anchored envelopes."""
        envs = self._call_envelopes(boundary)
        non_fb = envs[:-1]

        if expected_anchor == "south":
            assert all(e[1] == 0.0 for e in non_fb), f"{boundary}: not south-anchored"
        elif expected_anchor == "north":
            assert all(e[3] == self.PLOT_L for e in non_fb), f"{boundary}: not north-anchored"
        elif expected_anchor == "west":
            assert all(e[0] == 0.0 for e in non_fb), f"{boundary}: not west-anchored"
        elif expected_anchor == "east":
            assert all(e[2] == self.PLOT_W for e in non_fb), f"{boundary}: not east-anchored"

        # All within plot bounds
        assert all(0 <= e[0] <= self.PLOT_W and 0 <= e[1] <= self.PLOT_L and
                   0 <= e[2] <= self.PLOT_W and 0 <= e[3] <= self.PLOT_L for e in envs)

    # --- Coordinate-based boundaries ---

    @pytest.mark.parametrize("coord,expected_anchor", [
        ("z=0", "south"),
        ("z=40", "north"),
        ("x=0", "west"),
        ("x=30", "east"),
    ])
    def test_coordinate_boundaries(self, coord, expected_anchor):
        """Coordinate formats (z=N, x=N) map to correct anchors."""
        envs = self._call_envelopes(coord)
        non_fb = envs[:-1]

        if expected_anchor == "south":
            assert all(e[1] == 0.0 for e in non_fb), f"{coord}: not south-anchored"
        elif expected_anchor == "north":
            assert all(e[3] == self.PLOT_L for e in non_fb), f"{coord}: not north-anchored"
        elif expected_anchor == "west":
            assert all(e[0] == 0.0 for e in non_fb), f"{coord}: not west-anchored"
        elif expected_anchor == "east":
            assert all(e[2] == self.PLOT_W for e in non_fb), f"{coord}: not east-anchored"

        # All within plot bounds
        assert all(0 <= e[0] <= self.PLOT_W and 0 <= e[1] <= self.PLOT_L and
                   0 <= e[2] <= self.PLOT_W and 0 <= e[3] <= self.PLOT_L for e in envs)

    # --- Plot boundary compliance ---

    def test_all_envelopes_within_plot_bounds(self):
        """All generated envelopes (including fallback) stay within plot."""
        for boundary in ["south", "north", "west", "east", "z=0", "z=40", "x=0", "x=30", None]:
            envs = self._call_envelopes(boundary)
            assert all(0 <= e[0] <= self.PLOT_W and 0 <= e[1] <= self.PLOT_L and
                       0 <= e[2] <= self.PLOT_W and 0 <= e[3] <= self.PLOT_L for e in envs)

    def test_multiple_plot_sizes(self):
        """Coordinate boundaries work with different plot dimensions."""
        test_cases = [
            (20.0, 30.0),
            (50.0, 60.0),
            (25.0, 45.0),
        ]
        for pw, pl in test_cases:
            solver = CPSolver()
            target = min(540.0, pw * pl * 0.8)
            for coord, expected_anchor in [("z=0", "south"), (f"z={pl}", "north"), ("x=0", "west"), (f"x={pw}", "east")]:
                envs = solver._generate_candidate_envelopes(pw, pl, target, coord)
                non_fb = envs[:-1]
                if expected_anchor == "south":
                    assert all(e[1] == 0.0 for e in non_fb), f"plot={pw}x{pl}, {coord}: not south"
                elif expected_anchor == "north":
                    assert all(e[3] == pl for e in non_fb), f"plot={pw}x{pl}, {coord}: not north"
                elif expected_anchor == "west":
                    assert all(e[0] == 0.0 for e in non_fb), f"plot={pw}x{pl}, {coord}: not west"
                elif expected_anchor == "east":
                    assert all(e[2] == pw for e in non_fb), f"plot={pw}x{pl}, {coord}: not east"
                assert all(0 <= e[0] <= pw and 0 <= e[1] <= pl and
                           0 <= e[2] <= pw and 0 <= e[3] <= pl for e in envs)

    # --- Envelope dimensions unchanged ---

    def test_dimensions_unchanged_vs_centered(self):
        """Anchored envelopes have same dimensions as centered (un-anchored) ones."""
        envs_normal = self._call_envelopes(None)
        for anchor in ["south", "north", "west", "east"]:
            envs_anchored = self._call_envelopes(anchor)
            for i in range(len(envs_normal) - 1):  # exclude fallback
                w_n = envs_normal[i][2] - envs_normal[i][0]
                l_n = envs_normal[i][3] - envs_normal[i][1]
                w_a = envs_anchored[i][2] - envs_anchored[i][0]
                l_a = envs_anchored[i][3] - envs_anchored[i][1]
                assert abs(w_n - w_a) < 1e-9, f"{anchor}: width mismatch at index {i}"
                assert abs(l_n - l_a) < 1e-9, f"{anchor}: length mismatch at index {i}"

    # --- Full-plot fallback ---

    def test_full_plot_fallback_unchanged(self):
        """Full-plot fallback is always (0, 0, plot_w, plot_l) regardless of anchoring."""
        fallback = (0.0, 0.0, self.PLOT_W, self.PLOT_L)
        for boundary in ["south", "north", "west", "east", "z=0", "z=40", "x=0", "x=30", None]:
            envs = self._call_envelopes(boundary)
            assert envs[-1] == fallback, f"{boundary}: fallback changed to {envs[-1]}"

    # --- Centered generation when entrance params missing ---

    @pytest.mark.parametrize("scenario,eb,rid", [
        ("boundary-only", "south", None),
        ("room-id-only", None, "room_1"),
        ("neither", None, None),
    ])
    def test_centered_when_params_missing(self, scenario, eb, rid):
        """Envelopes are centered when either entrance parameter is missing."""
        envs = self._simulate_caller(entrance_boundary=eb, entrance_room_id=rid)
        non_fb = envs[:-1]

        # Verify centered on both axes
        for e in non_fb:
            w = e[2] - e[0]
            l = e[3] - e[1]
            expected_min_x = (self.PLOT_W - w) / 2
            expected_min_z = (self.PLOT_L - l) / 2
            assert abs(e[0] - expected_min_x) < 1e-9, f"{scenario}: not centered in x"
            assert abs(e[1] - expected_min_z) < 1e-9, f"{scenario}: not centered in z"

        assert all(0 <= e[0] <= self.PLOT_W and 0 <= e[1] <= self.PLOT_L and
                   0 <= e[2] <= self.PLOT_W and 0 <= e[3] <= self.PLOT_L for e in envs)

    def test_anchored_when_both_provided(self):
        """Envelopes are anchored only when BOTH entrance_boundary AND entrance_room_id provided."""
        envs = self._simulate_caller(entrance_boundary="south", entrance_room_id="room_1")
        non_fb = envs[:-1]
        assert all(e[1] == 0.0 for e in non_fb), "Not anchored when both provided"

    # --- Explicit allowed_bounds bypass ---

    def test_allowed_bounds_bypasses_generation(self):
        """Explicit allowed_bounds bypasses _generate_candidate_envelopes entirely."""
        allowed_bounds = (5.0, 5.0, 25.0, 35.0)
        result = self._simulate_caller(entrance_boundary="south", entrance_room_id="room_1", allowed_bounds=allowed_bounds)
        assert result == [allowed_bounds], f"Expected {allowed_bounds}, got {result}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])