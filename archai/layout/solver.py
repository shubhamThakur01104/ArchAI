"""Solver adapter for HomeAi geometry engine.

Provides a simple interface for room placement without the full HomeAi pipeline.
"""

from typing import List, Dict, Any, Optional, Set
import time
from math import ceil
from dataclasses import replace

from ..homeai.geometry_engine import LayoutGeometryEngine, CPSolver, COORD_SCALE, SOLVE_DEADLINE, solve_deadline_passed
from ..homeai.candidate_contract import LayoutCandidate, SpatialRelation, SolvedRect, CandidateStatus
from ..homeai.constraint_schema import IntentContract, ConstraintKind, ConstraintStrength, ConstraintOrigin, ArchitecturalConstraint
from ..homeai.topology_generator import generate_topology_candidates
from ..homeai.topology_optimizer import optimize_topologies
from ..homeai.room_minimums import ROOM_MINIMUMS, _DEFAULT_MIN, get_min_dim, get_min_area


class LayoutSolver:
    """Standalone layout solver using HomeAi CP-SAT engine."""

    def __init__(self, max_workers: int = 1, max_time_seconds: float = 10.0):
        self.engine = LayoutGeometryEngine()
        self.max_workers = max_workers
        self.max_time_seconds = max_time_seconds

    @staticmethod
    def area_preflight(plot_width, plot_length, rooms, allowed_bounds=None):
        """Necessary area bound, not a proof of packability.

        The production adapter locks clear rectangles and reserves a partition
        gap between every pair. Inflating each rectangle by half that gap on
        every side yields disjoint rectangles inside an equally inflated
        clear envelope. This is a conservative mathematical area bound.
        """
        from ..homeai.candidate_contract import INTERIOR_PARTITION_FT
        from ..homeai.geometry_engine import to_cp
        from math import floor, isfinite
        # allowed_bounds is the gross building envelope, not clear room bounds.
        bounds = allowed_bounds if allowed_bounds is not None else (0, 0, plot_width, plot_length)
        wall_allowance = 2 * to_cp(0.75) / COORD_SCALE
        w = max(0, floor(bounds[2]*COORD_SCALE)/COORD_SCALE - ceil(bounds[0]*COORD_SCALE)/COORD_SCALE - wall_allowance)
        l = max(0, floor(bounds[3]*COORD_SCALE)/COORD_SCALE - ceil(bounds[1]*COORD_SCALE)/COORD_SCALE - wall_allowance)
        gap = to_cp(INTERIOR_PARTITION_FT)/COORD_SCALE
        dims = [(float(r['width']), float(r['length'])) for r in rooms]
        if any(not isfinite(a) or not isfinite(b) or a <= 0 or b <= 0 for a,b in dims):
            raise ValueError("Room dimensions must be finite and positive")
        exact = sum(a*b for a,b in dims)
        locked = [(to_cp(a)/COORD_SCALE,to_cp(b)/COORD_SCALE) for a,b in dims]
        locked_area = sum(a*b for a,b in locked)
        net = w*l
        inflated = sum((a+gap)*(b+gap) for a,b in locked)
        allowance = max(0.0, inflated-locked_area-((w+gap)*(l+gap)-net))
        needed = locked_area+allowance
        fill = 100*needed/net if net else None
        corridor = sum(a*b for r,(a,b) in zip(rooms,dims)
                       if r['type'].lower() in {'corridor','hallway','passage','circulation','lobby'})
        passed = net > 0 and needed <= net+1e-6
        message = (f"Program needs at least {needed:.2f} of {net:.2f} sq ft"
                   + (f" ({fill:.1f}% fill)" if fill is not None else "")
                   + (". Area screen passed; packing and access are not proven." if passed
                      else ". Reduce room area or review legally permitted setbacks."))
        return dict(passed=passed, exact_room_area_sqft=exact, locked_grid_area_sqft=locked_area,
                    net_usable_area_sqft=net, minimum_partition_allowance_sqft=allowance,
                    corridor_area_included_sqft=corridor, minimum_required_area_sqft=needed,
                    fill_percent=fill, message=message)

    def validate_room_ids(self, rooms: List[Dict[str, Any]], adjacencies: List[Dict[str, str]]) -> List[str]:
        """Validate that all room IDs in adjacencies exist in rooms list.

        Args:
            rooms: List of room dicts with 'id' field
            adjacencies: List of adjacency dicts with 'source' and 'target' fields

        Returns:
            List of error messages (empty if all valid)
        """
        room_ids = {room['id'] for room in rooms}
        errors = []

        for adj in adjacencies:
            source = adj.get('source')
            target = adj.get('target')
            if source not in room_ids:
                errors.append(f"Unknown room ID in adjacency: '{source}' (source)")
            if target not in room_ids:
                errors.append(f"Unknown room ID in adjacency: '{target}' (target)")
            if source == target:
                errors.append(f"Self-referential adjacency: '{source}' cannot be adjacent to itself")

        return errors

    def check_contradictory_constraints(self, required_adjacencies: List[Dict[str, str]],
                                         forbidden_adjacencies: List[Dict[str, str]]) -> List[str]:
        """Check for contradictory required/forbidden adjacencies.

        Args:
            required_adjacencies: List of required adjacency dicts
            forbidden_adjacencies: List of forbidden adjacency dicts

        Returns:
            List of error messages (empty if no contradictions)
        """
        required_pairs = {frozenset([adj['source'], adj['target']]) for adj in required_adjacencies}
        forbidden_pairs = {frozenset([adj['source'], adj['target']]) for adj in forbidden_adjacencies}

        errors = []
        for pair in required_pairs & forbidden_pairs:
            rooms = list(pair)
            errors.append(f"Contradictory constraints: rooms {rooms[0]} and {rooms[1]} are both required and forbidden to be adjacent")

        return errors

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
        return self.solve_with_adjacencies(plot_width, plot_length, rooms, [], [])

    def solve_with_adjacencies(self, plot_width: float, plot_length: float,
                                rooms: List[Dict[str, Any]],
                                required_adjacencies: List[Dict[str, str]] = None,
                                forbidden_adjacencies: List[Dict[str, str]] = None,
                                entrance_room_id: str = None,
                                entrance_boundary: str = None,
                                opening_width_ft: float = 3.0,
                                conceptual_design_mode: bool = False, *, allowed_bounds=None, auto_corridor=True, require_window_hosts=False, blocked_window_sides=(), portfolio_limit=1) -> Dict[str, Any]:
        """Apply one shared deadline across topology and corridor attempts."""
        if type(portfolio_limit) is not int or not 1 <= portfolio_limit <= 4:
            raise ValueError('Invalid portfolio limit')
        current = SOLVE_DEADLINE.get()
        deadline = time.monotonic() + max(0.001, self.max_time_seconds)
        token = SOLVE_DEADLINE.set(min(current, deadline) if current is not None else deadline)
        try:
            return self._solve_with_adjacencies(
                plot_width, plot_length, rooms, required_adjacencies, forbidden_adjacencies,
                entrance_room_id, entrance_boundary, opening_width_ft, conceptual_design_mode,
                allowed_bounds=allowed_bounds, auto_corridor=auto_corridor, require_window_hosts=require_window_hosts, blocked_window_sides=blocked_window_sides, portfolio_limit=portfolio_limit)
        finally:
            SOLVE_DEADLINE.reset(token)

    def _solve_with_adjacencies(self, plot_width: float, plot_length: float,
                                rooms: List[Dict[str, Any]],
                                required_adjacencies: List[Dict[str, str]] = None,
                                forbidden_adjacencies: List[Dict[str, str]] = None,
                                entrance_room_id: str = None,
                                entrance_boundary: str = None,
                                opening_width_ft: float = 3.0,
                                conceptual_design_mode: bool = False, *, allowed_bounds=None, auto_corridor=True, require_window_hosts=False, blocked_window_sides=(), portfolio_limit=1) -> Dict[str, Any]:
        """
        Solve room placement with required and forbidden adjacency constraints.

        Args:
            plot_width: Plot width in feet
            plot_length: Plot length in feet
            rooms: List of room dicts with id, type, width, length
            required_adjacencies: List of dicts with 'source' and 'target' room IDs that must be adjacent
            forbidden_adjacencies: List of dicts with 'source' and 'target' room IDs that must NOT be adjacent
            entrance_room_id: Optional room ID designated as the entrance room
            entrance_boundary: Optional plot boundary for entrance
            opening_width_ft: Configurable opening width for entrance validation
            conceptual_design_mode: When True, treats architectural defaults as recommendations
                for rooms with exact user-specified dimensions, returning warnings instead
                of hard constraints. Disabled by default for backward compatibility.

        Returns:
            Dict with 'rooms' (placed rooms), 'status', 'solve_time', 'validation', 'adjacency_validation',
            and 'conceptual_warnings' (when conceptual_design_mode is enabled)
        """
        if required_adjacencies is None:
            required_adjacencies = []
        # Mandatory kitchen/temple separation from washrooms, including owned bathrooms.
        # Copy caller constraints so recursive solves cannot mutate their inputs.
        forbidden_adjacencies = list(forbidden_adjacencies or [])
        forbidden_pairs = {frozenset((a['source'], a['target']))
                           for a in forbidden_adjacencies}
        protected_rooms = [r for r in rooms if any(
            token in r['type'].lower() for token in ('kitchen', 'temple', 'pooja', 'puja', 'prayer'))]
        washrooms = [r for r in rooms if any(
            token in r['type'].lower()
            for token in ('bath', 'toilet', 'washroom', 'wash_room', 'wash room', 'restroom', 'wc', 'powder'))]
        for kitchen in protected_rooms:
            for washroom in washrooms:
                if kitchen['id'] == washroom['id']:
                    continue
                pair = frozenset((kitchen['id'], washroom['id']))
                if pair not in forbidden_pairs:
                    forbidden_adjacencies.append({
                        'source': kitchen['id'], 'target': washroom['id']})
                    forbidden_pairs.add(pair)

        start_time = time.time()

        # Validate inputs
        validation_errors = []
        validation_errors.extend(self.validate_room_ids(rooms, required_adjacencies))
        validation_errors.extend(self.validate_room_ids(rooms, forbidden_adjacencies))
        validation_errors.extend(self.check_contradictory_constraints(required_adjacencies, forbidden_adjacencies))

        if validation_errors:
            return {
                'plot': {'width': plot_width, 'length': plot_length},
                'rooms': [],
                'status': 'validation_failed',
                'solve_time': time.time() - start_time,
                'validation': {'passed': False, 'errors': validation_errors},
                'adjacency_validation': {'passed': False, 'errors': validation_errors}
            }

        preflight = self.area_preflight(plot_width, plot_length, rooms, allowed_bounds)
        if not preflight['passed']:
            return {
                'plot': {'width': plot_width, 'length': plot_length},
                'rooms': [], 'status': 'failed', 'solve_time': time.time()-start_time,
                'validation': {'passed': False, 'errors': [preflight['message']],
                               'preflight': preflight, 'failure_stage': 'area_preflight'},
                'adjacency_validation': {'passed': False, 'errors': []},
                'topology_attempts': [],
            }

        # Choose a public entry for accessibility checks even without a road side.
        if entrance_room_id is None and rooms:
            entrance_room_id = next((r['id'] for r in rooms if r['type'] in
                {'foyer', 'entrance_lobby', 'living', 'living_room', 'hall', 'family_lounge'}), rooms[0]['id'])

        # Build floor_data for the geometry engine with adjacency constraints
        base_floor_data = self._build_floor_data_with_adjacencies(
            plot_width, plot_length, rooms, required_adjacencies, forbidden_adjacencies,
            entrance_room_id, entrance_boundary, opening_width_ft,
            conceptual_design_mode
        )

        # Get all selected topology candidates from the optimizer
        room_specs = base_floor_data['rooms']
        if allowed_bounds is not None:
            base_floor_data['allowed_bounds'] = allowed_bounds

        contract = self._build_intent_contract(rooms, required_adjacencies, forbidden_adjacencies, entrance_room_id)
        # Search a wider bounded pool; the shared solve deadline still applies.
        topo_candidates = generate_topology_candidates(room_specs, contract, count=32)
        selected = optimize_topologies(topo_candidates, contract, keep=len(topo_candidates))

        solve_time = time.time() - start_time
        overall_passed = False
        all_errors = []
        placed_rooms = []
        validation = {'passed': False, 'errors': ['No topology candidates available']}
        adjacency_validation = {'passed': False, 'errors': ['No topology candidates available']}
        final_candidate = None
        conceptual_warnings = []
        candidate_results = []
        for rejected in topo_candidates:
            if rejected.hard_errors:
                all_errors.extend(rejected.hard_errors)
                candidate_results.append({
                    'candidate_name': rejected.name,
                    'candidate_id': rejected.candidate_id,
                    'topology_family': rejected.topology_family,
                    'cp_sat_status': 'NOT_RUN',
                    'rejection_stage': 'hard_topology',
                    'geometry_validation_passed': False,
                    'geometry_errors': [],
                    'adjacency_validation_passed': False,
                    'adjacency_errors': list(rejected.hard_errors),
                    'overall_passed': False,
                })

        best_valid = None
        portfolio = []
        signatures = set()
        families = set()
        valid_count = 0
        # Try each selected topology candidate in ranked order
        search_queue = [(t, False) for t in selected]
        for idx, (topo_candidate, compact_refinement) in enumerate(search_queue):
            if solve_deadline_passed():
                break
            candidate = topo_candidate.to_layout_candidate(contract)
            # Realize the selected access topology with room for a 3 ft door
            # and the drawing pipeline's two 0.5 ft end clearances.
            for rid, relation in candidate.relations_by_id.items():
                if relation.creates_access and (relation.topology_edge or relation.is_hard):
                    candidate.relations_by_id[rid] = replace(
                        relation, strength='hard',
                        required_overlap_ft=max(4.0, relation.required_overlap_ft))
            floor_data = dict(base_floor_data)
            floor_data['candidate'] = candidate
            floor_data['attempt'] = idx
            if compact_refinement:
                floor_data['compact_refinement'] = True
                # Search the entire permitted envelope rather than stopping
                # at the first feasible generated sub-envelope.
                floor_data['allowed_bounds'] = allowed_bounds or (0, 0, plot_width, plot_length)

            # Run the CP-SAT solver for this topology
            try:
                result = self.engine.solve_phase_2_csp(floor_data)
            except RuntimeError as exc:
                all_errors.append(str(exc))
                reported_status = floor_data.get('cp_sat_status', 'UNKNOWN')
                candidate_results.append({
                    'candidate_name': topo_candidate.name,
                    'candidate_id': topo_candidate.candidate_id,
                    'topology_family': topo_candidate.topology_family,
                    'cp_sat_status': reported_status,
                    'rejection_stage': 'cp_sat',
                    'geometry_validation_passed': False,
                    'geometry_errors': [str(exc)],
                    'adjacency_validation_passed': False,
                    'adjacency_errors': [],
                    'overall_passed': False,
                })
                continue

            placed_rooms = result.get('resolved_rooms', [])
            validation = result.get('validation', {'passed': False, 'errors': ['Solver infeasible']})

            from .validator import validate_physical_geometry
            envelope = result.get('allowed_bounds', allowed_bounds)
            physical = validate_physical_geometry(plot_width, plot_length, placed_rooms, allowed_bounds=envelope)
            validation = dict(validation)
            validation['passed'] = validation.get('passed', False) and physical['valid']
            validation['errors'] = list(validation.get('errors', [])) + physical['errors']

            # Build lookup with original room specs (which contain assigned_to, bathroom_role, etc.)
            orig_rooms_by_id = {r['id']: r for r in rooms}

            # Independent adjacency validation (including entrance/circulation)
            adjacency_validation = self._validate_adjacencies(
                placed_rooms, required_adjacencies, forbidden_adjacencies,
                entrance_room_id, entrance_boundary, opening_width_ft,
                plot_width, plot_length,
                orig_rooms_by_id, allowed_bounds=envelope
            )

            # Reject candidates that cannot realize the actual drawing openings.
            if validation.get('passed', False) and adjacency_validation['passed']:
                from .drawing_intent import plan_drawing_inputs
                from .wall_generator import generate_walls
                from .door_placement import place_doors
                from .entrance_placement import place_entrance
                try:
                    inputs = plan_drawing_inputs(
                        placed_rooms, plot_width, plot_length,
                        entrance_room=entrance_room_id, road_side=entrance_boundary,
                        allowed_bounds=envelope, ownership=self._build_ownership_map(rooms))
                    walls = generate_walls(placed_rooms, plot_width, plot_length, allowed_bounds=envelope)
                    doors = place_doors(
                        walls, inputs['connections'], entrance_room=inputs['entrance_room'],
                        room_ids=[r['id'] for r in placed_rooms],
                        private_rooms=inputs['private_rooms'], ensuite_owners=inputs['ensuite_owners'])
                    entrance_errors = []
                    for side in ([inputs['road_side']] if inputs['road_side'] else ['south', 'west', 'east', 'north']):
                        try:
                            entrance = place_entrance(placed_rooms, walls, inputs['entrance_room'],
                                           side, plot_width, plot_length, existing_openings=doors)
                            break
                        except ValueError as exc:
                            entrance_errors.append(str(exc))
                    else:
                        raise ValueError('; '.join(entrance_errors))
                    if require_window_hosts:
                        from .window_placement import place_windows
                        window_specs = place_windows(placed_rooms, walls, inputs['window_requests'],
                                      existing_openings=doors+[entrance], blocked_sides=blocked_window_sides)
                except ValueError as exc:
                    adjacency_validation['passed'] = False
                    adjacency_validation['errors'].append(f'Physical opening feasibility: {exc}')

            # Combine validation results
            overall_passed = validation.get('passed', True) and adjacency_validation['passed']
            all_errors.extend(validation.get('errors', []) + adjacency_validation['errors'])

            # Collect conceptual warnings
            conceptual_warnings = result.get('conceptual_warnings', [])

            # Record candidate attempt result
            candidate_results.append({
                'candidate_name': topo_candidate.name,
                'candidate_id': topo_candidate.candidate_id,
                'topology_family': topo_candidate.topology_family,
                'cp_sat_status': result.get('cp_sat_status', 'UNKNOWN'),
                'geometry_validation_passed': validation.get('passed', False),
                'geometry_errors': validation.get('errors', []),
                'adjacency_validation_passed': adjacency_validation['passed'],
                'adjacency_errors': adjacency_validation['errors'],
                'overall_passed': overall_passed,
            })

            if overall_passed:
                final_candidate = candidate
                # Compare realized, validated layouts rather than accepting the
                # first feasible topology regardless of its unused footprint.
                x0 = min(r['x'] for r in placed_rooms)
                z0 = min(r['z'] for r in placed_rooms)
                x1 = max(r['x'] + r['width'] for r in placed_rooms)
                z1 = max(r['z'] + r['length'] for r in placed_rooms)
                area = sum(r['width'] * r['length'] for r in placed_rooms)
                from ..homeai.candidate_quality import evaluate_spatial_composition
                composition = evaluate_spatial_composition(placed_rooms)
                enclosed_void = composition['enclosed_void_proxy_ft2']
                exterior_perimeter = composition['exterior_perimeter_proxy_ft']
                bounding_unused = (x1-x0)*(z1-z0)-area
                # Prefer layouts without trapped residual space, then compact
                # footprints and simpler external boundaries. All hard checks
                # have already passed; no geometry is changed by this ranking.
                # NEU-008: assess realized access, not merely shared walls
                # or the proposed topology. Prefer direct kitchen/pantry access
                # among candidates that have passed all mandatory checks.
                from ..homeai.topology_grammar import canonical
                dining_ids = {r['id'] for r in placed_rooms
                              if canonical(r['type']) in {'dining', 'dining_room', 'dining_area'}}
                service_ids = {r['id'] for r in placed_rooms
                               if canonical(r['type']) in {'kitchen', 'open_kitchen', 'pantry'}}
                # Use the topology score only as a preference until the final
                # opening report can independently verify the realized access.
                dining_preference = topo_candidate.objectives.get('NEU-008_dining_access', 0.0)
                candidate_results[-1]['knowledge_preferences'] = {
                    'NEU-008_proposed_direct_access_count': dining_preference,
                    'NEU-008_applicable': bool(dining_ids and service_ids),
                }
                privacy_exposure = topo_candidate.objectives.get('CHI-009_bedroom_exposure', 0.0)
                candidate_results[-1]['knowledge_preferences']['CHI-009_bedroom_exposure'] = privacy_exposure
                # CIR-001 / CHI-007: compare circulation provision and
                # graph route complexity after mandatory access validation.
                # These are proxies, not measured walking paths or clear widths.
                circulation_area = sum(r['width'] * r['length'] for r in placed_rooms
                    if canonical(r['type']) in {'circulation', 'corridor', 'hallway',
                                                'passage', 'lobby', 'entrance_lobby'})
                circulation_fraction = circulation_area / area if area else 0.0
                circulation_cost = topo_candidate.objectives.get('circulation_cost', 0.0)
                candidate_results[-1]['knowledge_preferences'].update({
                    'CIR-001_circulation_area_ft2': circulation_area,
                    'CIR-001_circulation_area_fraction': circulation_fraction,
                    'CHI-007_topology_route_cost': circulation_cost,
                })
                # DIM-001: screen the actual requested furniture schedule
                # against clear room dimensions before selecting a layout.
                # Use the existing packing margin, not a new regulatory rule.
                # Necessary conditions only: no second furniture solver run.
                room_by_id = {r['id']: r for r in placed_rooms}
                furniture_area = {}
                furniture_fit_issues = []
                for item in inputs['furniture_requests']:
                    rid = item['room_id']
                    room = room_by_id[rid]
                    w, l = item['width'], item['length']
                    rw, rl = room['width'] - 1.0, room['length'] - 1.0
                    if not ((w <= rw and l <= rl) or (l <= rw and w <= rl)):
                        furniture_fit_issues.append(item['id'])
                    furniture_area[rid] = furniture_area.get(rid, 0.0) + w*l
                crowded_rooms = sorted(rid for rid, occupied in furniture_area.items()
                    if occupied > max(0.0, room_by_id[rid]['width']-1.0)
                                  * max(0.0, room_by_id[rid]['length']-1.0))
                furniture_cost = len(furniture_fit_issues) + len(crowded_rooms)
                candidate_results[-1]['knowledge_preferences'].update({
                    'DIM-001_oversize_furniture_ids': furniture_fit_issues,
                    'DIM-001_insufficient_footprint_rooms': crowded_rooms,
                    'DIM-001_preflight_cost': furniture_cost,
                })
                # Evaluate actual door/furniture reservations using the existing
                # bounded optimizer, without joint door refinement or export.
                # Only the production drawing path requests this extra check.
                functional_score = (0, 0, 0, 0)
                if require_window_hosts:
                    from .drawing_pipeline import cut_openings
                    from .furniture_optimizer import optimize_furniture
                    from .furniture_geometry import audit_furniture
                    cut = cut_openings(walls, doors + [entrance])
                    fit = optimize_furniture(placed_rooms, cut, inputs['furniture_requests'],
                                             max_attempts=1)
                    audit = audit_furniture(placed_rooms, cut, fit['furniture']['placed'])
                    functional_score = (*fit['score'], len(audit['issues']))
                    candidate_results[-1]['functional_clearance'] = {
                        'score': list(functional_score),
                        'audit_status': audit['status'],
                        'issues': audit['issues'],
                        'unplaced': fit['furniture']['unplaced'],
                        'passage_ft': 2.5,
                        'stage': 'initial_door_geometry',
                    }
                # NEU-009: rank actual exterior opening exposure, not merely
                # room adjacency. Unknown climate and opening heights remain
                # unverified; do not activate conditional NBC area thresholds.
                ventilation_cost = (0, 0)
                if require_window_hosts:
                    from .ventilation_analysis import assess_ventilation
                    opening_geometry = cut_openings(walls, doors + [entrance] + window_specs)
                    ventilation = assess_ventilation(
                        placed_rooms, opening_geometry['openings'],
                        blocked_sides=blocked_window_sides)
                    required = set(inputs['window_requests'])
                    screened = [v for v in ventilation['rooms'] if v['room_id'] in required]
                    missing = sorted(required - {v['room_id'] for v in screened
                                                  if v['available_window_sides']})
                    habitable = {r['id'] for r in placed_rooms
                                 if any(t in canonical(r['type']) for t in ('bed', 'living', 'dining'))}
                    cross = sorted(v['room_id'] for v in screened
                                   if v['room_id'] in habitable and v['cross_ventilation_potential'])
                    ventilation_cost = (len(missing), -len(cross))
                    candidate_results[-1]['ventilation_screening'] = {
                        'NEU-009_missing_exposed_window_rooms': missing,
                        'NEU-009_cross_ventilation_potential_rooms': cross,
                        'assessment': ventilation,
                    }
                rank = (functional_score, furniture_cost, ventilation_cost, round(enclosed_void, 6), privacy_exposure, -dining_preference,
                        circulation_cost, round(circulation_fraction, 6), round(bounding_unused, 6),
                        round(exterior_perimeter, 6), (x1-x0)+(z1-z0))
                candidate_results[-1]['enclosed_void_proxy_ft2'] = enclosed_void
                candidate_results[-1]['exterior_perimeter_proxy_ft'] = exterior_perimeter
                candidate_results[-1]['bounding_unused_area_ft2'] = bounding_unused
                candidate_results[-1]['bounding_area_ft2'] = (x1-x0)*(z1-z0)
                candidate_results[-1]['spatial_composition'] = composition
                candidate_results[-1]['compact_refinement'] = compact_refinement
                if best_valid is None or rank < best_valid[0]:
                    best_valid = (rank, placed_rooms, validation, adjacency_validation,
                                  final_candidate, envelope, conceptual_warnings)
                signature = tuple(sorted((r['id'], r['x'], r['z'], r['width'], r['length']) for r in placed_rooms))
                if signature not in signatures and topo_candidate.topology_family not in families and len(portfolio) < portfolio_limit:
                    from copy import deepcopy
                    portfolio.append(dict(rooms=deepcopy(placed_rooms), topology_family=topo_candidate.topology_family))
                    signatures.add(signature)
                    families.add(topo_candidate.topology_family)
                valid_count += 1
                if valid_count == 1 and require_window_hosts and not compact_refinement:
                    # Re-solve the same access graph with a different geometry
                    # objective; a different graph alone may repeat the layout.
                    search_queue.insert(idx+1, (topo_candidate, True))
                # Bound refinement to two valid topologies and the existing deadline.
                if (portfolio_limit > 1 and len(portfolio) >= portfolio_limit) or (portfolio_limit == 1 and (valid_count >= 2 or not require_window_hosts)):
                    break

        if best_valid is not None:
            (_, placed_rooms, validation, adjacency_validation, final_candidate,
             envelope, conceptual_warnings) = best_valid
            overall_passed = True

        # Try additional circulation space only after the original program fails.
        if not overall_passed and auto_corridor and len(rooms) >= 3 and not any(
            r['type'] in {'corridor', 'hallway', 'passage'} for r in rooms
        ):
            used = {r['id'] for r in rooms}
            corridor_id = 'auto_corridor'
            while corridor_id in used:
                corridor_id += '_1'
            # Keep synthesized passages consistent with the room minimums.
            min_width = ceil(get_min_dim('corridor') * COORD_SCALE) / COORD_SCALE
            min_length = ceil(max(min_width, get_min_area('corridor') / min_width) * COORD_SCALE) / COORD_SCALE
            compact_length = max(min_length, 8.0)
            extended_length = max(min_length, 12.0)
            corridor_sizes = dict.fromkeys((
                (min_width, compact_length), (min_width, extended_length),
                (compact_length, min_width), (extended_length, min_width),
            ))
            for width, length in corridor_sizes:
                if solve_deadline_passed():
                    break
                corridor = {'id': corridor_id, 'type': 'corridor', 'width': width, 'length': length}
                corridor_preflight = self.area_preflight(plot_width, plot_length, list(rooms)+[corridor], allowed_bounds)
                if not corridor_preflight['passed']:
                    candidate_results.append({'cp_sat_status': 'NOT_RUN', 'rejection_stage': 'area_preflight', 'auto_added_rooms': [corridor], 'preflight': corridor_preflight, 'overall_passed': False})
                    continue
                retry = self.solve_with_adjacencies(
                    plot_width, plot_length, list(rooms) + [corridor],
                    required_adjacencies, forbidden_adjacencies, entrance_room_id,
                    entrance_boundary, opening_width_ft, conceptual_design_mode,
                    allowed_bounds=allowed_bounds, auto_corridor=False, require_window_hosts=require_window_hosts, blocked_window_sides=blocked_window_sides, portfolio_limit=portfolio_limit)
                candidate_results.extend(
                    dict(attempt, auto_added_rooms=[dict(corridor)])
                    for attempt in retry.get('topology_attempts', []))
                if retry.get('status') != 'solved':
                    all_errors.extend(retry.get('validation', {}).get('errors', []))
                if retry.get('status') == 'solved':
                    retry['auto_added_rooms'] = [corridor]
                    retry['topology_attempts'] = candidate_results
                    retry['solve_time'] = time.time() - start_time
                    return retry

        # If none passed, report all attempted topologies with CP-SAT status
        if not overall_passed:
            return {
                'plot': {'width': plot_width, 'length': plot_length},
                'rooms': [],
                'status': 'failed',
                'solve_time': time.time() - start_time,
                'validation': {'passed': False, 'timeout': solve_deadline_passed(), 'preflight': preflight, 'failure_stage': 'bounded_search', 'errors': list(dict.fromkeys(all_errors)) or ['Bounded topology search found no valid layout; global geometric infeasibility is not established']},
                'adjacency_validation': {'passed': False, 'errors': ['All topology candidates failed']},
                'candidate': None,
                'conceptual_warnings': conceptual_warnings,
                'topology_attempts': candidate_results,
            }

        return {
            'plot': {'width': plot_width, 'length': plot_length},
            'rooms': placed_rooms,
            'status': 'solved' if overall_passed else 'failed',
            'solve_time': time.time() - start_time,
            'validation': {'passed': overall_passed, 'errors': []},
            'adjacency_validation': adjacency_validation,
            'candidate': final_candidate,
            'allowed_bounds': envelope,
            'portfolio': portfolio,
            'conceptual_warnings': conceptual_warnings,
            'topology_attempts': candidate_results,
        }

    def _build_floor_data_with_adjacencies(self, plot_width: float, plot_length: float,
                                            rooms: List[Dict[str, Any]],
                                            required_adjacencies: List[Dict[str, str]],
                                            forbidden_adjacencies: List[Dict[str, str]],
                                            entrance_room_id: str = None,
                                            entrance_boundary: str = None,
                                            opening_width_ft: float = 3.0,
                                            conceptual_design_mode: bool = False) -> Dict[str, Any]:
        """Build floor_data dict expected by geometry_engine with adjacency constraints."""

        # Create room specs with FIXED exact dimensions using fixed_rect
        room_specs = []
        for room in rooms:
            w = room['width']
            l = room['length']
            spec = {
                'id': room['id'],
                'type': room['type'],
                'target_area': w * l,
                'target_min_dim': min(w, l),
                'exact_w_override': w,
                'exact_l_override': l,
                'connections': [],
                'conceptual_design_mode': conceptual_design_mode,
            }
            # Pass optional fields for ensuite detection
            for field in ['bathroom_role', 'assigned_to', 'attached_to_id']:
                if field in room and room[field]:
                    spec[field] = room[field]
            room_specs.append(spec)

        # Build intent contract with adjacency constraints
        contract = self._build_intent_contract(rooms, required_adjacencies, forbidden_adjacencies, entrance_room_id)

        # Generate topology candidates
        topo_candidates = generate_topology_candidates(room_specs, contract, count=4)

        # Optimize/select best topologies
        selected = optimize_topologies(topo_candidates, contract, keep=2)

        # Convert TopologyCandidate to LayoutCandidate for geometry engine
        candidate = selected[0].to_layout_candidate(contract) if selected else None

        # Add hard_forbidden_pairs to floor_data for CP-SAT solver
        hard_forbidden_pairs = []
        for adj in forbidden_adjacencies:
            # Find room types for the source and target
            source_type = next(r['type'] for r in room_specs if r['id'] == adj['source'])
            target_type = next(r['type'] for r in room_specs if r['id'] == adj['target'])
            hard_forbidden_pairs.append([source_type, target_type])

        return {
            'plot_width': plot_width,
            'plot_length': plot_length,
            'rooms': room_specs,
            'candidate': candidate,
            'attempt': 0,
            'hard_forbidden_pairs': hard_forbidden_pairs,
            'entrance_room_id': entrance_room_id,
            'entrance_boundary': entrance_boundary,
            'opening_width_ft': opening_width_ft,
            'conceptual_design_mode': conceptual_design_mode,
        }

    def _build_ownership_map(self, rooms: List[Dict[str, Any]]) -> Dict[str, str]:
        """
        Build a consistent ownership map from explicit metadata only.

        Returns dict mapping bathroom_id -> bedroom_id for explicitly assigned ensuites.
        Only uses explicit metadata: bathroom_role="attached" + assigned_to/attached_to_id.
        Does NOT infer from room types or bathroom_role alone.
        """
        ownership = {}
        rooms_by_id = {r['id']: r for r in rooms}

        for room in rooms:
            room_type = room.get('type', '').lower()
            if 'bath' in room_type or 'toilet' in room_type:
                # Only consider bathrooms with explicit ownership metadata
                bathroom_role = room.get('bathroom_role')
                assigned_to = room.get('assigned_to')
                attached_to_id = room.get('attached_to_id')

                # Must have bathroom_role="attached" AND explicit owner reference
                if bathroom_role == "attached" and (assigned_to or attached_to_id):
                    owner_id = assigned_to or attached_to_id
                    if owner_id in rooms_by_id:
                        owner_room = rooms_by_id[owner_id]
                        owner_type = owner_room.get('type', '').lower()
                        if 'bed' in owner_type:
                            ownership[room['id']] = owner_id

        return ownership

    def _build_intent_contract(self, rooms: List[Dict[str, Any]],
                                required_adjacencies: List[Dict[str, str]],
                                forbidden_adjacencies: List[Dict[str, str]],
                                entrance_room_id: str = None) -> IntentContract:
        """Build intent contract with adjacency constraints."""
        constraints = []

        # Build consistent ownership map from explicit metadata only
        ownership_map = self._build_ownership_map(rooms)
        rooms_by_id = {r['id']: r for r in rooms}

        # Required adjacency: ADJACENT kind with HARD strength
        # EXCLUSIVE_ACCESS is ONLY created for explicitly assigned ensuites via ownership map
        for adj in required_adjacencies:
            source_room = rooms_by_id.get(adj['source'], {})
            target_room = rooms_by_id.get(adj['target'], {})
            source_id = adj['source']
            target_id = adj['target']

            # Check if this adjacency represents an explicit ensuite ownership
            is_ensuite = False
            bedroom_id = None
            bathroom_id = None

            # Check if source is explicitly assigned ensuite bathroom for target bedroom
            if ownership_map.get(source_id) == target_id:
                is_ensuite = True
                bathroom_id = source_id
                bedroom_id = target_id
            # Check if target is explicitly assigned ensuite bathroom for source bedroom
            elif ownership_map.get(target_id) == source_id:
                is_ensuite = True
                bathroom_id = target_id
                bedroom_id = source_id

            if is_ensuite:
                # Use EXCLUSIVE_ACCESS for explicitly assigned ensuite - creates HARD strength "attached" edge
                # Direction: bathroom (exclusive room) -> bedroom (owner)
                # The optimizer expects source=exclusive room, target=owner
                constraints.append(ArchitecturalConstraint(
                    kind=ConstraintKind.EXCLUSIVE_ACCESS,
                    source=bathroom_id,
                    target=bedroom_id,
                    strength=ConstraintStrength.HARD,
                    origin=ConstraintOrigin.USER,
                    weight=1.0,
                    evidence=f"Ensuite (explicit): {bathroom_id} has exclusive access via {bedroom_id}"
                ))
            else:
                # Regular required adjacency - rooms must share a wall (ADJACENT)
                constraints.append(ArchitecturalConstraint(
                    kind=ConstraintKind.ADJACENT,
                    source=source_id,
                    target=target_id,
                    strength=ConstraintStrength.HARD,
                    origin=ConstraintOrigin.USER,
                    weight=1.0,
                    evidence=f"Required adjacency: {source_id} adjacent to {target_id}"
                ))

        # Ownership is a hard access requirement even when the caller did
        # not repeat the ensuite pair in required_adjacencies.
        for bathroom_id, bedroom_id in ownership_map.items():
            if not any(c.kind == ConstraintKind.EXCLUSIVE_ACCESS
                       and c.source == bathroom_id and c.target == bedroom_id
                       for c in constraints):
                constraints.append(ArchitecturalConstraint(
                    kind=ConstraintKind.EXCLUSIVE_ACCESS,
                    source=bathroom_id,
                    target=bedroom_id,
                    strength=ConstraintStrength.HARD,
                    origin=ConstraintOrigin.USER,
                    weight=1.0,
                    evidence=f"Explicit ensuite ownership: {bathroom_id} via {bedroom_id}"
                ))

        # Forbidden adjacency: SEPARATION kind with HARD strength
        for adj in forbidden_adjacencies:
            constraints.append(ArchitecturalConstraint(
                kind=ConstraintKind.SEPARATION,
                source=adj['source'],
                target=adj['target'],
                strength=ConstraintStrength.HARD,
                origin=ConstraintOrigin.USER,
                weight=1.0,
                evidence=f"Forbidden adjacency: {adj['source']} separated from {adj['target']}"
            ))

        return IntentContract(
            constraints=constraints,
            open_plan=False,
            topology_hint=None,
            entry_room_id=entrance_room_id or rooms[0]['id'] if rooms else '',
            optimization_preferences=[],
            program_id='poc_experiment_adjacency',
            group_constraints=[]
        )

    def _validate_adjacencies(self, placed_rooms: List[Dict[str, Any]],
                               required_adjacencies: List[Dict[str, str]],
                               forbidden_adjacencies: List[Dict[str, str]],
                               entrance_room_id: str = None,
                               entrance_boundary: str = None,
                               opening_width_ft: float = 3.0,
                               plot_width: float = None,
                               plot_length: float = None,
                               orig_rooms_by_id: Dict[str, Any] = None, *, allowed_bounds=None) -> Dict[str, Any]:
        """Independently validate required and forbidden adjacencies after solving.

        Required adjacency: shared boundary segment >= 1.0 ft (corner contact alone does not qualify)
        Forbidden adjacency: no shared boundary (rooms must be separated by at least 1 grid unit)
        """
        errors = []

        if not placed_rooms:
            return {'passed': False, 'errors': ['No rooms placed']}

        # Build lookup for placed rooms
        placed_rooms_by_id = {r['id']: r for r in placed_rooms}

        # Use original room specs for ensuite metadata (assigned_to, bathroom_role, etc.)
        if orig_rooms_by_id is None:
            orig_rooms_by_id = placed_rooms_by_id

        # Build consistent ownership map from explicit metadata only (same as _build_intent_contract)
        ownership_map = self._build_ownership_map(list(orig_rooms_by_id.values()))

        def shared_wall_length(room_a: Dict[str, Any], room_b: Dict[str, Any]) -> float:
            from ..homeai.candidate_contract import SolvedRect, shared_wall_overlap
            def rect(room):
                return SolvedRect(x=room['x'], z=room['z'], width=room['width'], length=room['length'])
            return shared_wall_overlap(rect(room_a), rect(room_b))

        def is_private_room(room: Dict[str, Any]) -> bool:
            """Check if a room is a private bedroom or bathroom."""
            rtype = room['type'].lower()
            return 'bedroom' in rtype or 'bath' in rtype or 'toilet' in rtype

        def is_explicit_ensuite_bathroom(room: Dict[str, Any]) -> tuple:
            """
            Check if a bathroom is an explicitly assigned ensuite using consistent ownership map.
            Returns (is_ensuite, owner_bedroom_id) tuple.
            """
            room_id = room['id']
            owner_id = ownership_map.get(room_id)
            if owner_id:
                return True, owner_id
            return False, None

        def is_ensuite_owner(room: Dict[str, Any]) -> bool:
            """
            Check if a bedroom is the explicit owner of an ensuite bathroom using consistent ownership map.
            Returns True if this bedroom has a bathroom explicitly assigned to it.
            """
            room_id = room['id']
            return any(bath_id for bath_id, owner_id in ownership_map.items() if owner_id == room_id)

        def build_access_graph(rooms: List[Dict[str, Any]], min_shared_ft: float = 2.0) -> Dict[str, Set[str]]:
            """Build a graph of rooms connected by sufficient shared wall for door access."""
            graph = {r['id']: set() for r in rooms}
            for i, a in enumerate(rooms):
                for b in rooms[i + 1:]:
                    sw = shared_wall_length(a, b)
                    if sw >= min_shared_ft:
                        graph[a['id']].add(b['id'])
                        graph[b['id']].add(a['id'])
            return graph

        # Validate required adjacencies (shared boundary >= 1.0 ft)
        for adj in required_adjacencies:
            source_id = adj['source']
            target_id = adj['target']

            if source_id not in placed_rooms_by_id or target_id not in placed_rooms_by_id:
                errors.append(f"Required adjacency validation: room {source_id} or {target_id} not in solution")
                continue

            source_room = placed_rooms_by_id[source_id]
            target_room = placed_rooms_by_id[target_id]

            shared_length = shared_wall_length(source_room, target_room)
            if shared_length < 1.0 - 1e-6:  # Must share at least 1 ft of wall
                errors.append(
                    f"Required adjacency FAILED: {source_id} ({source_room['type']}) and "
                    f"{target_id} ({target_room['type']}) share only {shared_length:.2f} ft of wall "
                    f"(minimum 1.0 ft required). Corner contact does not qualify."
                )

        # Validate forbidden adjacencies (no shared boundary - must be separated)
        for adj in forbidden_adjacencies:
            source_id = adj['source']
            target_id = adj['target']

            if source_id not in placed_rooms_by_id or target_id not in placed_rooms_by_id:
                errors.append(f"Forbidden adjacency validation: room {source_id} or {target_id} not in solution")
                continue

            source_room = placed_rooms_by_id[source_id]
            target_room = placed_rooms_by_id[target_id]

            shared_length = shared_wall_length(source_room, target_room)
            if shared_length > 0.01:  # Any shared wall is a violation
                errors.append(
                    f"Forbidden adjacency FAILED: {source_id} ({source_room['type']}) and "
                    f"{target_id} ({target_room['type']}) share {shared_length:.2f} ft of wall "
                    f"(must have no shared boundary)."
                )

        # ---- Entrance and Circulation Validation ----

        # 1. Validate entrance room touches specified boundary with sufficient opening
        if entrance_room_id and entrance_boundary:
            if entrance_room_id not in placed_rooms_by_id:
                errors.append(f"Entrance room '{entrance_room_id}' not found in solution")
            else:
                entrance_room = placed_rooms_by_id[entrance_room_id]
                if not _entrance_touches_boundary(entrance_room, entrance_boundary, plot_width, plot_length, opening_width_ft, allowed_bounds=allowed_bounds):
                    errors.append(
                        f"Entrance room '{entrance_room_id}' ({entrance_room['type']}) does not touch "
                        f"the specified '{entrance_boundary}' boundary with sufficient opening ({opening_width_ft} ft). "
                        f"Room bounds: x={entrance_room['x']:.2f}, z={entrance_room['z']:.2f}, "
                        f"w={entrance_room['width']:.2f}, l={entrance_room['length']:.2f}"
                    )

        # 2. Validate reachability from entrance to all required rooms
        if entrance_room_id and entrance_room_id in placed_rooms_by_id:
            # Build access graph with configured opening width
            access_graph = build_access_graph(placed_rooms, min_shared_ft=opening_width_ft)
            reachable = _bfs_reachable(access_graph, entrance_room_id)
            unreachable = [r['id'] for r in placed_rooms if r['id'] not in reachable]
            if unreachable:
                errors.append(
                    f"UNREACHABLE from entrance '{entrance_room_id}': {unreachable}. "
                    f"Access graph edges: {dict((k, list(v)) for k, v in access_graph.items())}"
                )

        # 3. Validate private rooms are not used as transit (except explicit ensuites for their owners)
        if entrance_room_id and entrance_room_id in placed_rooms_by_id:
            access_graph = build_access_graph(placed_rooms, min_shared_ft=opening_width_ft)
            for room in placed_rooms:
                if is_private_room(room):
                    room_id = room['id']

                    # Check if this bedroom is the explicit owner of an ensuite bathroom (using consistent ownership map)
                    is_ensuite_owner_room = is_ensuite_owner(room)

                    # Check if this is an explicitly assigned ensuite bathroom (using consistent ownership map)
                    is_ensuite, owner_id = is_explicit_ensuite_bathroom(room)

                    if is_ensuite and owner_id in access_graph:
                        # For ensuite bathrooms: verify correct circulation rules
                        # 1. Owner must be reachable from entrance INDEPENDENTLY of this ensuite
                        # 2. No other rooms (except owner) should be stranded when this ensuite is blocked

                        # Check if owner is reachable without going through this ensuite
                        owner_reachable_without = _bfs_reachable(access_graph, entrance_room_id, blocked=room_id)
                        if owner_id not in owner_reachable_without:
                            errors.append(
                                f"Ensuite bathroom '{room_id}' ({room['type']}) blocks its owner '{owner_id}' "
                                f"from entrance. Owner must be independently reachable from entrance."
                            )

                        # Check for unauthorized transit through ensuite (other rooms stranded when ensuite blocked)
                        blocked_reachable = _bfs_reachable(access_graph, entrance_room_id, blocked=room_id)
                        all_reachable = _bfs_reachable(access_graph, entrance_room_id)
                        stranded = all_reachable - {room_id} - blocked_reachable

                        # Remove owner from stranded (owner's access through ensuite is intended)
                        if owner_id in stranded:
                            stranded = stranded - {owner_id}

                        if stranded:
                            errors.append(
                                f"Ensuite bathroom '{room_id}' ({room['type']}) is used as transit route "
                                f"to reach unauthorized rooms: {', '.join(sorted(stranded))}"
                            )
                    elif is_ensuite_owner_room:
                        # Bedroom that owns an explicit ensuite - allow transit to its ensuite ONLY
                        # Check if any OTHER rooms (not owned ensuites) are stranded when this bedroom is blocked
                        blocked_reachable = _bfs_reachable(access_graph, entrance_room_id, blocked=room_id)
                        all_reachable = _bfs_reachable(access_graph, entrance_room_id)
                        stranded = all_reachable - {room_id} - blocked_reachable

                        # Find this bedroom's ensuite bathrooms using ownership map
                        owned_ensuites = [bath_id for bath_id, owner_id in ownership_map.items() if owner_id == room_id]

                        # Remove owned ensuites from stranded (they're allowed to be accessed through owner)
                        for ens in owned_ensuites:
                            if ens in stranded:
                                stranded.discard(ens)

                        if stranded:
                            errors.append(
                                f"Private room '{room_id}' ({room['type']}) is used as transit route "
                                f"to reach: {', '.join(sorted(stranded))}"
                            )
                    elif is_private_room(room):
                        # Regular private room (bedroom or common bathroom) - block all transit
                        room_id = room['id']
                        blocked_reachable = _bfs_reachable(access_graph, entrance_room_id, blocked=room_id)
                        all_reachable = _bfs_reachable(access_graph, entrance_room_id)
                        stranded = all_reachable - {room_id} - blocked_reachable
                        if stranded:
                            errors.append(
                                f"Private room '{room_id}' ({room['type']}) is used as transit route "
                                f"to reach: {', '.join(sorted(stranded))}"
                            )

        return {'passed': len(errors) == 0, 'errors': errors}


def _entrance_touches_boundary(room: Dict[str, Any], boundary: str,
                                plot_width: float, plot_length: float,
                                min_opening_ft: float, *, allowed_bounds=None) -> bool:
    """Check if entrance room touches the specified plot boundary with sufficient width."""
    TOL = 0.125 + 1e-6
    bx, bz, bX, bZ = allowed_bounds or (0, 0, plot_width, plot_length)
    x, z = room['x'], room['z']
    w, l = room['width'], room['length']
    x2, z2 = x + w, z + l
    boundary = boundary.lower()

    # Parse coordinate-based boundaries (z=N, x=N)
    def parse_coord_boundary(b, coord):
        if b.startswith(coord + '='):
            try:
                return float(b[len(coord)+1:])
            except ValueError:
                return None
        return None

    z_val = parse_coord_boundary(boundary, 'z')
    x_val = parse_coord_boundary(boundary, 'x')

    # Helper to compare with tolerance
    def coord_match(val, target):
        return val is not None and abs(val - target) < 1e-6

    if boundary in ('south', 'front') or coord_match(z_val, 0.0):
        # Room must touch z=0 boundary
        if abs(z - (bz + 0.75)) > TOL:
            return False
        return w >= min_opening_ft
    elif boundary in ('north', 'back') or coord_match(z_val, plot_length):
        if abs(z2 - (bZ - 0.75)) > TOL:
            return False
        return w >= min_opening_ft
    elif boundary in ('west', 'left') or coord_match(x_val, 0.0):
        if abs(x - (bx + 0.75)) > TOL:
            return False
        return l >= min_opening_ft
    elif boundary in ('east', 'right') or coord_match(x_val, plot_width):
        if abs(x2 - (bX - 0.75)) > TOL:
            return False
        return l >= min_opening_ft
    return False


def _bfs_reachable(graph: Dict[str, Set[str]], start: str, blocked: str = None) -> Set[str]:
    """BFS to find reachable rooms from start, optionally blocking a node."""
    if start not in graph or start == blocked:
        return set()
    visited = {start}
    queue = [start]
    while queue:
        node = queue.pop(0)
        for neighbor in graph.get(node, set()):
            if neighbor != blocked and neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return visited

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