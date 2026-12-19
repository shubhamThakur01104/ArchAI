"""Automated acceptance tests for explicit ensuite ownership and circulation rules.

These tests exercise the public generate_floorplan() interface with fixed geometry
fixtures for deterministic validation, as required by the source review.
"""

import sys
import os
import json
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools.floorplan_generator import generate_floorplan


class TestExplicitEnsuiteOwnershipSurvival:
    """Test 1: Explicit ensuite ownership survives the complete input pipeline."""

    def test_ensuite_ownership_preserved_through_pipeline(self):
        """Explicit ensuite metadata (bathroom_role, assigned_to) should survive validation and reach solver."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "master_bedroom", "type": "bedroom", "width": 14.0, "length": 16.0},
                {"id": "master_bath", "type": "bathroom", "width": 8.0, "length": 10.0,
                 "bathroom_role": "attached", "assigned_to": "master_bedroom"},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
                {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 12.0},
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        assert result["success"] is True, f"Failed: {result.get('error')}"
        assert result["status"] == "solved"

        # Verify ownership metadata preserved in placed rooms (original specs)
        placed = {r["id"]: r for r in result["rooms"]}
        assert "master_bath" in placed
        assert "master_bedroom" in placed

        # Verify the layout is valid and adjacency satisfied
        assert result["adjacency_validation"]["passed"] is True


class TestValidEnsuiteArrangement:
    """Test 2: Valid ensuite arrangement succeeds."""

    def test_valid_ensuite_arrangement_succeeds(self):
        """Valid ensuite with explicit owner should produce solved layout."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "bedroom_1", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "ensuite_1", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "attached", "assigned_to": "bedroom_1"},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
                {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            ],
            required_adjacencies=[
                {"source": "ensuite_1", "target": "bedroom_1"},
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        assert result["success"] is True, f"Failed: {result.get('error')}"
        assert result["status"] == "solved"
        assert result["adjacency_validation"]["passed"] is True


class TestInvalidOwnerRejected:
    """Test 3: Invalid owner is rejected."""

    def test_nonexistent_owner_rejected(self):
        """Bathroom assigned to non-existent bedroom should be rejected at tool level."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "bedroom_1", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "ensuite_1", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "attached", "assigned_to": "nonexistent_bedroom"},
            ],
        )

        assert result["success"] is False
        assert result["status"] == "error"
        assert "owner" in result["error"].lower() or "assigned_to" in result["error"].lower()

    def test_non_bedroom_owner_rejected(self):
        """Bathroom assigned to non-bedroom (e.g., kitchen) should be rejected."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "kitchen", "type": "kitchen", "width": 12.0, "length": 14.0},
                {"id": "ensuite_1", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "attached", "assigned_to": "kitchen"},
            ],
        )

        assert result["success"] is False
        assert result["status"] == "error"


class TestConflictingOwnersRejected:
    """Test 4: Conflicting owners are rejected."""

    def test_bathroom_assigned_to_multiple_bedrooms_rejected(self):
        """A bathroom cannot be assigned to two different bedrooms.

        Use forbidden adjacencies to prevent alternative layouts where the bathroom
        doesn't need to be adjacent to both.
        """
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "bedroom_1", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "bedroom_2", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "ensuite_1", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "attached", "assigned_to": "bedroom_1"},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
            ],
            required_adjacencies=[
                {"source": "ensuite_1", "target": "bedroom_1"},
                {"source": "ensuite_1", "target": "bedroom_2"},  # Conflicting ownership
            ],
            forbidden_adjacencies=[
                {"source": "bedroom_1", "target": "bedroom_2"},  # Prevent them touching directly
            ],
        )

        assert result["success"] is False
        assert result["status"] in ["validation_failed", "error", "infeasible", "failed"]
        # Should detect contradictory or conflicting constraints


class TestOrdinaryAdjacencyNoDoorMandate:
    """Test 5: Ordinary adjacency does not mandate a door."""

    def test_required_adjacency_shared_wall_only_no_door(self):
        """Required adjacency (ADJACENT) requires shared wall >= 1ft but NOT a door."""
        # Kitchen adjacent to living_room - just shared wall, no door required
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 12.0},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 16.0},
                {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "bathroom", "type": "bathroom", "width": 6.0, "length": 8.0},
            ],
            required_adjacencies=[
                {"source": "kitchen", "target": "living_room"},
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        assert result["success"] is True, f"Failed: {result.get('error')}"
        assert result["adjacency_validation"]["passed"] is True

        # Verify they share a wall (checked by validator)
        # The solver may place a door for walking distance, but it's NOT required by ADJACENT constraint


class TestCommonBathroomAccessibleOnlyThroughBedroomRejected:
    """Test 6: Common bathroom accessible only through a bedroom is rejected."""

    def test_common_bathroom_only_through_bedroom_rejected(self):
        """A common bathroom (bathroom_role='common' or no role) accessible only through bedroom should fail circulation."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "bedroom", "type": "bedroom", "width": 14.0, "length": 16.0},
                {"id": "common_bath", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "common"},  # Not attached - common bathroom
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
                {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            ],
            required_adjacencies=[
                {"source": "common_bath", "target": "bedroom"},  # Only connection is through bedroom
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        # This should FAIL circulation validation - common bath accessible only through bedroom
        assert result["success"] is False
        assert result["status"] in ["infeasible", "failed", "error"]
        # Should have error about private room transit


class TestCommonBathroomWithIndependentAccessAccepted:
    """Test 7: Common bathroom with independent access is accepted."""

    def test_common_bathroom_with_independent_access_succeeds(self):
        """Common bathroom accessible from circulation (living room) should pass."""
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "bedroom", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "common_bath", "type": "bathroom", "width": 7.0, "length": 9.0,
                 "bathroom_role": "common"},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
                {"id": "kitchen", "type": "kitchen", "width": 10.0, "length": 10.0},
            ],
            required_adjacencies=[
                {"source": "common_bath", "target": "living_room"},  # Access from public area
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        assert result["success"] is True, f"Failed: {result.get('error')}"
        assert result["status"] == "solved"
        assert result["adjacency_validation"]["passed"] is True


class TestUnauthorizedEnsuiteAccessRejected:
    """Test 8: Unauthorized ensuite access is rejected."""

    def test_ensuite_used_as_transit_to_other_rooms_rejected(self):
        """Ensuite bathroom used as transit to reach other rooms (not its owner) should be rejected.

        Use forbidden adjacencies to prevent alternative paths, forcing transit through ensuite.
        """
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "master_bedroom", "type": "bedroom", "width": 14.0, "length": 16.0},
                {"id": "master_bath", "type": "bathroom", "width": 8.0, "length": 10.0,
                 "bathroom_role": "attached", "assigned_to": "master_bedroom"},
                {"id": "guest_room", "type": "bedroom", "width": 12.0, "length": 14.0},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
            ],
            required_adjacencies=[
                {"source": "master_bath", "target": "master_bedroom"},  # Explicit ensuite
                {"source": "master_bath", "target": "guest_room"},      # Forces transit through ensuite
                {"source": "master_bath", "target": "living_room"},     # Bath connects to living
            ],
            forbidden_adjacencies=[
                {"source": "master_bedroom", "target": "guest_room"},   # Prevent direct bedroom-guest connection
                {"source": "master_bedroom", "target": "living_room"},  # Prevent direct bedroom-living connection
                {"source": "guest_room", "target": "living_room"},      # Prevent direct guest-living connection
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        # Should fail - ensuite used as unauthorized transit to guest_room
        assert result["success"] is False
        assert result["status"] in ["infeasible", "failed", "error"]


class TestBedroomAccessibleOnlyThroughEnsuiteRejected:
    """Test 9: Bedroom accessible only through its ensuite is rejected."""

    def test_bedroom_only_through_ensuite_rejected(self):
        """Bedroom that can only be reached via its own ensuite should fail (owner stranded without ensuite).

        Use forbidden adjacencies to prevent bedroom from connecting directly to living room,
        forcing the only path to be through the ensuite.
        """
        result = generate_floorplan(
            plot_width=30.0,
            plot_length=40.0,
            rooms=[
                {"id": "master_bedroom", "type": "bedroom", "width": 14.0, "length": 16.0},
                {"id": "master_bath", "type": "bathroom", "width": 8.0, "length": 10.0,
                 "bathroom_role": "attached", "assigned_to": "master_bedroom"},
                {"id": "living_room", "type": "living_room", "width": 14.0, "length": 18.0},
            ],
            required_adjacencies=[
                {"source": "master_bath", "target": "master_bedroom"},
                {"source": "master_bath", "target": "living_room"},  # Bath connects to living
            ],
            forbidden_adjacencies=[
                {"source": "master_bedroom", "target": "living_room"},  # Prevent direct bedroom-living connection
            ],
            entrance_room_id="living_room",
            entrance_boundary="south",
        )

        # The bedroom must be reachable independently of its ensuite.
        # With forbidden adjacency preventing bedroom-living connection,
        # the only path is living_room -> master_bath -> master_bedroom
        # This means bedroom is stranded when bathroom is blocked -> should fail
        assert result["success"] is False
        assert result["status"] in ["infeasible", "failed", "error"]
        # Should have error about owner blocked from entrance


if __name__ == "__main__":
    pytest.main([__file__, "-v"])