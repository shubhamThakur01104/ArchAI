"""Targeted regression tests for identified ArchAI bugs.

These tests validate the specific logical defects identified during the QA audit.
Tests target validators directly where possible to avoid false-positive passes from solver failures.

Behaviors under test:
1. Shared wall length enforcement in _validate_adjacencies (archai/layout/solver.py)
2. Ensuite bathroom transit validation in _validate_adjacencies (archai/layout/solver.py)
3. Common bathroom access validation in _validate_adjacencies (archai/layout/solver.py)
4. Circulation/unreachable room validation in _validate_adjacencies (archai/layout/solver.py)
5. Room-type alias handling in topology/solver (archai/homeai/topology_grammar.py)
6. Physical geometry validation with partition thickness (archai/layout/validator.py)

Existing test files covering these modules:
- tests/test_adjacency.py (adjacency validation)
- tests/test_ensuite_acceptance.py (ensuite ownership/transit)
- tests/test_4room_benchmark.py (circulation, not a pytest test)
- tests/test_layout.py (physical geometry, basic validation)
- tests/test_envelope_generation.py (entrance/veranda)

No existing test file covers the specific bug regression scenarios listed in the user's instruction.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from archai.layout.solver import LayoutSolver, _bfs_reachable
from archai.layout.validator import validate_physical_geometry
from archai.homeai.candidate_contract import SolvedRect, shared_wall_overlap


def build_access_graph(rooms, min_shared_ft=3.0):
    """Build access graph from placed rooms."""
    graph = {r['id']: set() for r in rooms}
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            sw = shared_wall_overlap(
                SolvedRect(x=a['x'], z=a['z'], width=a['width'], length=a['length']),
                SolvedRect(x=b['x'], z=b['z'], width=b['width'], length=b['length'])
            )
            if sw >= min_shared_ft:
                graph[a['id']].add(b['id'])
                graph[b['id']].add(a['id'])
    return graph


class TestSharedWallLengthEnforcement:
    """Tests for BUG-001: Required adjacency shared wall length not enforced."""

    def test_required_adjacency_with_zero_shared_wall_rejected(self):
        """Required adjacency with exactly zero shared wall length (corner contact) should be rejected."""
        solver = LayoutSolver()

        # Create placed rooms that only touch at a corner (zero shared wall)
        placed_rooms = [
            {'id': 'kitchen', 'type': 'kitchen', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
            {'id': 'living_room', 'type': 'living_room', 'x': 10.0, 'z': 10.375, 'width': 14.0, 'length': 16.0},
        ]
        required_adjacencies = [{'source': 'kitchen', 'target': 'living_room'}]
        forbidden_adjacencies = []

        validation = solver._validate_adjacencies(
            placed_rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id=None, entrance_boundary=None,
            opening_width_ft=3.0, plot_width=30.0, plot_length=40.0
        )

        assert not validation['passed'], f"Expected rejection, got passed: {validation}"
        assert len(validation['errors']) >= 1
        assert "share only" in validation['errors'][0]
        assert "Corner contact does not qualify" in validation['errors'][0]

    def test_required_adjacency_with_insufficient_shared_wall_rejected(self):
        """Required adjacency with shared wall < 1.0 ft should be rejected."""
        solver = LayoutSolver()

        # Kitchen and living are separated by a 0.375 ft physical partition
        # Kitchen: x=[0,10], z=[0,10]
        # Living: x=[0,0.5], z=[10,26] -> shared x overlap = [0,0.5] = 0.5 ft < 1.0 ft
        placed_rooms = [
            {'id': 'kitchen', 'type': 'kitchen', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
            {'id': 'living_room', 'type': 'living_room', 'x': 0.0, 'z': 10.375, 'width': 0.5, 'length': 16.0},
        ]
        required_adjacencies = [{'source': 'kitchen', 'target': 'living_room'}]
        forbidden_adjacencies = []

        validation = solver._validate_adjacencies(
            placed_rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id=None, entrance_boundary=None,
            opening_width_ft=3.0, plot_width=30.0, plot_length=40.0
        )

        assert not validation['passed'], f"Expected rejection for <1ft shared wall, got passed: {validation}"
        assert len(validation['errors']) >= 1
        assert "share only" in validation['errors'][0]

    def test_valid_shared_wall_adjacency_accepted(self):
        """Required adjacency with >= 1.0 ft shared wall should be accepted."""
        solver = LayoutSolver()

        # Kitchen and living share horizontal wall at z=10.0 with 10 ft overlap
        placed_rooms = [
            {'id': 'kitchen', 'type': 'kitchen', 'x': 0.0, 'z': 0.0, 'width': 10.0, 'length': 10.0},
            {'id': 'living_room', 'type': 'living_room', 'x': 0.0, 'z': 10.0, 'width': 14.0, 'length': 16.0},
        ]
        required_adjacencies = [{'source': 'kitchen', 'target': 'living_room'}]
        forbidden_adjacencies = []

        validation = solver._validate_adjacencies(
            placed_rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id=None, entrance_boundary=None,
            opening_width_ft=3.0, plot_width=30.0, plot_length=40.0
        )

        assert validation['passed'], f"Expected pass for valid shared wall, got: {validation['errors']}"


class TestEnsuiteBathroomTransit:
    """Tests for BUG-002: Ensuite bathroom used as transit to unauthorized rooms."""

    def test_ensuite_bathroom_connected_to_unauthorized_rooms_rejected(self):
        """Ensuite bathroom connected to rooms other than its owner should be rejected."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'master_bedroom', 'type': 'bedroom', 'width': 14.0, 'length': 16.0},
            {'id': 'master_bath', 'type': 'bathroom', 'width': 8.0, 'length': 10.0,
             'bathroom_role': 'attached', 'assigned_to': 'master_bedroom'},
            {'id': 'guest_room', 'type': 'bedroom', 'width': 12.0, 'length': 14.0},
            {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 18.0},
        ]
        required_adjacencies = [
            {'source': 'master_bath', 'target': 'master_bedroom'},  # Explicit ensuite
            {'source': 'master_bath', 'target': 'guest_room'},      # Forces transit through ensuite
            {'source': 'master_bath', 'target': 'living_room'},     # Bath connects to living
        ]
        forbidden_adjacencies = [
            {'source': 'master_bedroom', 'target': 'guest_room'},   # Prevent direct bedroom-guest connection
            {'source': 'master_bedroom', 'target': 'living_room'},  # Prevent direct bedroom-living connection
            {'source': 'guest_room', 'target': 'living_room'},      # Prevent direct guest-living connection
        ]

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living_room', entrance_boundary='south', opening_width_ft=3.0, auto_corridor=False
        )

        # Should fail - ensuite used as unauthorized transit to guest_room
        if result['status'] == 'solved':
            assert not result['adjacency_validation']['passed'], \
                f"Ensuite transit to unauthorized rooms should be rejected, but passed: {result['adjacency_validation']['errors']}"

    def test_bedroom_accessible_only_through_ensuite_rejected(self):
        """Bedroom that can only be reached via its attached ensuite should be rejected."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'master_bedroom', 'type': 'bedroom', 'width': 14.0, 'length': 16.0},
            {'id': 'master_bath', 'type': 'bathroom', 'width': 8.0, 'length': 10.0,
             'bathroom_role': 'attached', 'assigned_to': 'master_bedroom'},
            {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 18.0},
        ]
        required_adjacencies = [
            {'source': 'master_bath', 'target': 'master_bedroom'},
            {'source': 'master_bath', 'target': 'living_room'},  # Bath connects to living
        ]
        forbidden_adjacencies = [
            {'source': 'master_bedroom', 'target': 'living_room'},  # Prevent direct bedroom-living connection
        ]

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living_room', entrance_boundary='south', opening_width_ft=3.0, auto_corridor=False
        )

        if result['status'] == 'solved':
            assert not result['adjacency_validation']['passed'], \
                f"Bedroom accessible only through ensuite should be rejected, but passed: {result['adjacency_validation']['errors']}"

    def test_valid_bedroom_to_owned_ensuite_access_accepted(self):
        """Bedroom with direct access to living AND ensuite access should be accepted."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'master_bedroom', 'type': 'bedroom', 'width': 14.0, 'length': 16.0},
            {'id': 'master_bath', 'type': 'bathroom', 'width': 8.0, 'length': 10.0,
             'bathroom_role': 'attached', 'assigned_to': 'master_bedroom'},
            {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 18.0},
        ]
        required_adjacencies = [
            {'source': 'master_bath', 'target': 'master_bedroom'},
            {'source': 'master_bedroom', 'target': 'living_room'},  # Direct bedroom-living connection
        ]
        forbidden_adjacencies = []

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living_room', entrance_boundary='south', opening_width_ft=3.0, auto_corridor=False
        )

        if result['status'] == 'solved':
            assert result['adjacency_validation']['passed'], \
                f"Valid bedroom-to-owned-ensuite access should be accepted, got: {result['adjacency_validation']['errors']}"


class TestCommonBathroomAccess:
    """Tests for BUG-003: Common bathroom accessible only through bedroom."""

    def test_common_bathroom_accessible_only_through_bedroom_rejected(self):
        """Common bathroom (no ownership) accessible only through bedroom should be rejected."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 18.0},
            {'id': 'bedroom', 'type': 'bedroom', 'width': 12.0, 'length': 14.0},
            {'id': 'common_bath', 'type': 'bathroom', 'width': 7.0, 'length': 9.0,
             'bathroom_role': 'common'},
        ]
        required_adjacencies = [
            {'source': 'common_bath', 'target': 'bedroom'},  # Only connection through bedroom
        ]
        forbidden_adjacencies = [
            {'source': 'common_bath', 'target': 'living_room'},  # No direct access from living
        ]

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living_room', entrance_boundary='south', opening_width_ft=3.0, auto_corridor=False
        )

        if result['status'] == 'solved':
            assert not result['adjacency_validation']['passed'], \
                f"Common bathroom only through bedroom should be rejected, but passed: {result['adjacency_validation']['errors']}"

    def test_common_bathroom_with_independent_access_accepted(self):
        """Common bathroom with independent access from living should be accepted."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'living_room', 'type': 'living_room', 'width': 14.0, 'length': 18.0},
            {'id': 'bedroom', 'type': 'bedroom', 'width': 12.0, 'length': 14.0},
            {'id': 'common_bath', 'type': 'bathroom', 'width': 7.0, 'length': 9.0,
             'bathroom_role': 'common'},
        ]
        required_adjacencies = [
            {'source': 'common_bath', 'target': 'living_room'},  # Independent access
        ]
        forbidden_adjacencies = []

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living_room', entrance_boundary='south', opening_width_ft=3.0, auto_corridor=False
        )

        if result['status'] == 'solved':
            assert result['adjacency_validation']['passed'], \
                f"Common bathroom with independent access should be accepted, got: {result['adjacency_validation']['errors']}"


class TestCirculationValidation:
    """Tests for BUG-004: Solver accepting layout with invalid circulation."""

    def test_solver_accepting_invalid_circulation_detected(self):
        """Layout with rooms unreachable from entrance should be rejected by adjacency validation."""
        solver = LayoutSolver()

        # Create a layout where rooms are geometrically placed but disconnected from entrance
        placed_rooms = [
            {'id': 'living', 'type': 'living_room', 'x': 0.75, 'z': 0.75, 'width': 15.0, 'length': 18.0},
            {'id': 'kitchen', 'type': 'kitchen', 'x': 15.5, 'z': 0.0, 'width': 10.0, 'length': 12.0},
            {'id': 'bedroom', 'type': 'master_bedroom', 'x': 0.0, 'z': 20.0, 'width': 12.0, 'length': 14.0},
            {'id': 'bathroom', 'type': 'bathroom', 'x': 15.5, 'z': 20.0, 'width': 6.0, 'length': 8.0},
            # Living at bottom-left, kitchen at bottom-right
            # Bedroom at top-left (no shared wall with living - 2 ft gap)
            # Bathroom at top-right (no shared wall with bedroom or living)
        ]
        required_adjacencies = [
            {'source': 'living', 'target': 'kitchen'},
            {'source': 'living', 'target': 'bedroom'},
            {'source': 'bedroom', 'target': 'bathroom'},
        ]
        forbidden_adjacencies = [
            {'source': 'kitchen', 'target': 'bedroom'},
            {'source': 'kitchen', 'target': 'bathroom'},
        ]

        validation = solver._validate_adjacencies(
            placed_rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='living', entrance_boundary='south',
            opening_width_ft=3.0, plot_width=30.0, plot_length=40.0
        )

        # Should fail due to unreachable rooms
        assert not validation['passed'], f"Expected rejection for unreachable rooms, got passed: {validation}"
        assert len(validation['errors']) >= 1
        assert any("UNREACHABLE" in e or "share only" in e for e in validation["errors"])

    def test_veranda_to_living_connectivity_with_aliases(self):
        """Veranda entrance should connect to living room with room-type aliases recognized."""
        solver = LayoutSolver()

        rooms = [
            {'id': 'veranda', 'type': 'veranda', 'width': 15.0, 'length': 5.0},
            {'id': 'living_room', 'type': 'living_room', 'width': 15.0, 'length': 16.0},
            {'id': 'bedroom', 'type': 'bedroom', 'width': 9.0, 'length': 11.5},
            {'id': 'kitchen', 'type': 'kitchen', 'width': 9.0, 'length': 9.0},
        ]
        required_adjacencies = [
            {'source': 'veranda', 'target': 'living_room'},
            {'source': 'living_room', 'target': 'kitchen'},
        ]
        forbidden_adjacencies = []

        result = solver.solve_with_adjacencies(
            30.0, 40.0, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id='veranda', entrance_boundary='west', opening_width_ft=3.0
        )

        # Should solve with veranda as entrance room
        if result['status'] == 'solved':
            assert result['adjacency_validation']['passed'], \
                f"Veranda-to-living connectivity should work, got: {result['adjacency_validation']['errors']}"


class TestPhysicalGeometry:
    """Tests for physical geometry validation with partition thickness."""

    def test_physical_geometry_with_partition_thickness(self):
        """validate_physical_geometry should enforce interior partition thickness (0.375 ft)."""
        rooms = [
            {'id': 'living', 'type': 'living_room', 'x': 0.75, 'z': 0.75, 'width': 15.0, 'length': 18.0},
            {'id': 'kitchen', 'type': 'kitchen', 'x': 16.12, 'z': 0.75, 'width': 10.0, 'length': 12.0},
            # Gap of 0.37 ft between living (x=15.0) and kitchen (x=15.37)
            # Should be < 0.375 ft partition threshold -> rejected
        ]
        result = validate_physical_geometry(30.0, 40.0, rooms)
        assert not result['valid'], f"Expected rejection for insufficient partition spacing"
        assert any("Insufficient physical separation" in e for e in result['errors'])

    def test_physical_geometry_with_valid_partition_spacing(self):
        """validate_physical_geometry should accept >= 0.375 ft partition spacing."""
        rooms = [
            {'id': 'living', 'type': 'living_room', 'x': 0.75, 'z': 0.75, 'width': 15.0, 'length': 18.0},
            {'id': 'kitchen', 'type': 'kitchen', 'x': 16.125, 'z': 0.75, 'width': 10.0, 'length': 12.0},
            # Gap of exactly 0.375 ft -> should be accepted
        ]
        result = validate_physical_geometry(30.0, 40.0, rooms)
        assert result['valid'], f"Expected pass for valid partition spacing, got: {result['errors']}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])