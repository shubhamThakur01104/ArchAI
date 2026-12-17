"""Solver adapter for HomeAi geometry engine.

Provides a simple interface for room placement without the full HomeAi pipeline.
"""

from typing import List, Dict, Any, Optional
import time

from ..homeai.geometry_engine import LayoutGeometryEngine, CPSolver
from ..homeai.candidate_contract import LayoutCandidate, SpatialRelation, SolvedRect, CandidateStatus
from ..homeai.constraint_schema import IntentContract, ConstraintKind, ConstraintStrength, ConstraintOrigin
from ..homeai.topology_generator import generate_topology_candidates
from ..homeai.topology_optimizer import optimize_topologies
from ..homeai.room_minimums import ROOM_MINIMUMS, _DEFAULT_MIN


class LayoutSolver:
    """Standalone layout solver using HomeAi CP-SAT engine."""

    def __init__(self, max_workers: int = 1, max_time_seconds: float = 10.0):
        self.engine = LayoutGeometryEngine()
        self.max_workers = max_workers
        self.max_time_seconds = max_time_seconds

    def solve(self, plot_width: float, plot_length: float, rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Solve room placement for given rooms on a rectangular plot.

        Args:
            plot_width: Plot width in feet
            plot_length: Plot length in feet
            rooms: List of room dicts with id, type, width, length

        Returns:
            Dict with 'rooms' (placed rooms), 'status', 'solve_time', 'validation'
        """
        start_time = time.time()

        # Build floor_data for the geometry engine
        floor_data = self._build_floor_data(plot_width, plot_length, rooms)

        # Run the CP-SAT solver
        result = self.engine.solve_phase_2_csp(floor_data)

        solve_time = time.time() - start_time

        # Extract placed rooms
        placed_rooms = result.get('resolved_rooms', [])
        validation = result.get('validation', {})

        return {
            'plot': {'width': plot_width, 'length': plot_length},
            'rooms': placed_rooms,
            'status': 'solved' if placed_rooms else 'failed',
            'solve_time': solve_time,
            'validation': validation,
            'candidate': result.get('candidate')
        }

    def _build_floor_data(self, plot_width: float, plot_length: float, rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Build floor_data dict expected by geometry_engine."""

        # Create room specs with FIXED exact dimensions using fixed_rect
        # The geometry engine will use fixed_rect to lock room dimensions
        room_specs = []
        for room in rooms:
            w = room['width']
            l = room['length']
            room_specs.append({
                'id': room['id'],
                'type': room['type'],
                'target_area': w * l,
                'target_min_dim': min(w, l),
                'exact_w_override': w,
                'exact_l_override': l,
                'connections': [],  # No adjacency constraints for POC
            })

        # Create minimal intent contract (no hard constraints beyond geometry)
        contract = IntentContract(
            constraints=[],
            open_plan=False,
            topology_hint=None,
            entry_room_id=rooms[0]['id'] if rooms else '',
            optimization_preferences=[],
            program_id='poc_experiment',
            group_constraints=[]
        )

        # Generate topology candidates
        topo_candidates = generate_topology_candidates(room_specs, contract, count=4)

        # Optimize/select best topologies
        selected = optimize_topologies(topo_candidates, contract, keep=2)

        # Convert TopologyCandidate to LayoutCandidate for geometry engine
        candidate = selected[0].to_layout_candidate(contract) if selected else None

        return {
            'plot_width': plot_width,
            'plot_length': plot_length,
            'rooms': room_specs,
            'candidate': candidate,
            'attempt': 0,
        }


def solve_layout(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]],
                 max_workers: int = 1, max_time_seconds: float = 10.0) -> Dict[str, Any]:
    """Convenience function for one-shot layout solving."""
    solver = LayoutSolver(max_workers=max_workers, max_time_seconds=max_time_seconds)
    return solver.solve(plot_width, plot_length, rooms)