"""Generate multiple topology candidates before any numerical geometry solve."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
import hashlib
from typing import Dict, Iterable, List, Sequence

from .candidate_contract import LayoutCandidate, SpatialRelation, stable_relation_id
from .constraint_schema import ConstraintKind, ConstraintStrength, IntentContract
from .topology_grammar import (
    TopologyEdge, attach_unhandled, choose_all_by_type, choose_by_type,
    classify_rooms, dedupe_edges, edge, hub_chain, mutate_insert_short_corridor,
    mutate_move_utility_behind_kitchen, mutate_split_public_private_hub,
    private_branch, public_chain, room_zone,
)

import logging
import re
from typing import Dict, Any, Iterable, List, Optional

logger = logging.getLogger(__name__)


_TYPE_ALIASES = {
    "living": "living_room", "living room": "living_room", "hall": "living_room",
    "dining": "dining_room", "dining room": "dining_room",
    "master bedroom": "master_bedroom", "master room": "master_bedroom",
    "washroom": "bathroom", "toilet": "bathroom",
    "passage": "corridor", "hallway": "corridor",
}


def _canonical(value: Any) -> str:
    text = str(value or "").strip().lower().replace("-", "_")
    text = re.sub(r"\s+", " ", text)
    return _TYPE_ALIASES.get(text, text.replace(" ", "_"))


def assert_relation_endpoints(
    contract: IntentContract,
    rooms: Iterable[Dict[str, Any]],
    *,
    candidate_id: str = "",
) -> None:
    """Drop contract relations that no longer name a room on this floor.

    Inline replacement for intent_compiler.assert_relation_endpoints to avoid dependency.
    """
    from typing import Dict, Any, Iterable
    room_ids = {str(room.get("id")) for room in rooms}
    available = sorted(room_ids)
    owner = candidate_id or contract.program_id or "topology-program"
    live_relations = []
    for relation in contract.constraints:
        if relation.source not in room_ids:
            logger.warning(
                "[RELATION DROPPED] %s: relation=%s source=%r is not on this floor; available=%s",
                owner, relation.relation_id,
                relation.original_source_selector or relation.source, available,
            )
            continue
        if relation.target and relation.target not in room_ids:
            logger.warning(
                "[RELATION DROPPED] %s: relation=%s target=%r is not on this floor; available=%s",
                owner, relation.relation_id,
                relation.original_target_selector or relation.target, available,
            )
            continue
        live_relations.append(relation)
    contract.constraints = live_relations

    # Group constraints get the same treatment
    live_groups = []
    for grp in contract.group_constraints:
        source_ids = [rid for rid in grp.resolved_source_room_ids if rid in room_ids]
        target_ids = [rid for rid in grp.resolved_target_room_ids if rid in room_ids]
        if len(source_ids) != len(grp.resolved_source_room_ids) or len(target_ids) != len(grp.resolved_target_room_ids):
            logger.warning(
                "[GROUP CONSTRAINT NARROWED] %s: group=%s kept %d/%d sources and %d/%d targets",
                owner, grp.id, len(source_ids), len(grp.resolved_source_room_ids),
                len(target_ids), len(grp.resolved_target_room_ids),
            )
        if source_ids or target_ids:
            grp.resolved_source_room_ids = tuple(source_ids)
            grp.resolved_target_room_ids = tuple(target_ids)
            live_groups.append(grp)
    contract.group_constraints = live_groups


@dataclass
class TopologyCandidate:
    name: str
    rooms: List[dict]
    edges: List[TopologyEdge]
    topology_family: str = ""
    candidate_id: str = ""
    objectives: Dict[str, float] = field(default_factory=dict)
    hard_errors: List[str] = field(default_factory=list)
    hard_user_violations: List[str] = field(default_factory=list)
    hard_code_violations: List[str] = field(default_factory=list)
    hard_topology_violations: List[str] = field(default_factory=list)

    @property
    def edge_signature(self) -> frozenset[tuple[frozenset[str], str]]:
        return frozenset(item.semantic_key for item in self.edges)

    def to_layout_candidate(self, contract: IntentContract) -> LayoutCandidate:
        rooms_by_id = {str(room["id"]): copy.deepcopy(room) for room in self.rooms}
        relations: Dict[str, SpatialRelation] = {}

        def add_relation(
            source: str, target: str | None, kind: str, strength: str,
            provenance: str, weight: float = 1.0, value: str | None = None,
            required_overlap: float = 0.0, topology_edge: bool = False,
            original_source_selector: str = "",
            original_target_selector: str = "",
        ) -> None:
            if not source or (target is not None and source == target):
                return
            relation_id = stable_relation_id(source, target, kind, provenance, value)
            relations[relation_id] = SpatialRelation(
                relation_id=relation_id,
                source_room_id=source,
                target_room_id=target,
                kind=kind,
                strength=strength,
                provenance=provenance,
                weight=weight,
                value=value,
                required_overlap_ft=required_overlap,
                topology_edge=topology_edge,
                original_source_selector=original_source_selector or source,
                original_target_selector=original_target_selector or target or "",
            )

        for item in self.edges:
            kind = {
                "direct_door": "direct_access",
                "attached": "exclusive_access",
                "open_flow": "open_flow",
                "adjacent": "adjacent",
            }.get(item.intent, item.intent)
            required_overlap = 4.0 if kind == "open_flow" else 3.0 if kind in {"direct_access", "exclusive_access"} else 0.0
            add_relation(
                item.source, item.target, kind, item.strength, item.origin,
                item.weight, required_overlap=required_overlap,
                topology_edge=True,
            )

        for constraint in contract.constraints:
            source_ids = _resolve_refs(constraint.source, self.rooms)
            target_ids = _resolve_refs(constraint.target, self.rooms) if constraint.target else []
            kind = {
                ConstraintKind.DIRECT_CONNECTION: "direct_access",
                ConstraintKind.EXCLUSIVE_ACCESS: "exclusive_access",
                ConstraintKind.SEPARATION: "separated",
            }.get(constraint.kind, constraint.kind.value)
            if not source_ids:
                continue
            pairs = [(source, None) for source in source_ids]
            if target_ids:
                pairs = [
                    (source, target_ids[min(index, len(target_ids) - 1)])
                    for index, source in enumerate(source_ids)
                ]
            for source, target in pairs:
                required_overlap = 0.0
                if kind in {"direct_access", "exclusive_access"}:
                    required_overlap = 3.0
                elif kind == "open_flow" and constraint.strength == ConstraintStrength.HARD:
                    required_overlap = 4.0
                elif kind == "adjacent" and constraint.strength == ConstraintStrength.HARD:
                    required_overlap = 1.0
                add_relation(
                    source, target, kind, constraint.strength.value,
                    constraint.origin.value, constraint.weight,
                    value=constraint.value, required_overlap=required_overlap,
                    original_source_selector=constraint.original_source_selector,
                    original_target_selector=constraint.original_target_selector,
                )

        fallback_entry = next((room_id for room_id, room in rooms_by_id.items() if room.get("main_entrance")), "")
        if not fallback_entry:
            fallback_entry = next((room_id for room_id, room in rooms_by_id.items() if str(room.get("type")) in {"foyer", "living_room", "lobby"}), "")
        candidate = LayoutCandidate(
            candidate_id=self.candidate_id,
            topology_id=self.name,
            topology_family=self.topology_family,
            rooms_by_id=rooms_by_id,
            relations_by_id=relations,
            entry_room_id=contract.entry_room_id if contract.entry_room_id in rooms_by_id else fallback_entry,
            objective_vector=dict(self.objectives),
            group_constraints_by_id={grp.id: grp for grp in contract.group_constraints},
        )
        from .candidate_contract import ValidationError
        candidate.hard_user_violations = [ValidationError("HARD_USER", value) for value in self.hard_user_violations]
        candidate.hard_code_violations = [ValidationError("HARD_CODE", value) for value in self.hard_code_violations]
        candidate.hard_topology_violations = [ValidationError("HARD_TOPOLOGY", value) for value in self.hard_topology_violations]
        candidate.assert_identity_invariants()
        return candidate


def topology_family_for_name(name: str) -> str:
    if name.startswith("compact_central_hub"):
        return "compact_central_hub"
    if name.startswith("reroute__"):
        return "public_private_branch_reroute"
    if name.startswith("entry_"):
        return "entry_lobby_sequence"
    return name.split("__", 1)[0]


def _ensure_ids(rooms: Iterable[dict]) -> List[dict]:
    result = copy.deepcopy(list(rooms))
    counts: Dict[str, int] = {}
    for room in result:
        room_type = str(room.get("type") or "room").lower().replace(" ", "_")
        counts[room_type] = counts.get(room_type, 0) + 1
        room["id"] = str(room.get("id") or f"{room_type}-{counts[room_type]}")
    return result


def _resolve_refs(ref: str, rooms: Sequence[dict]) -> List[str]:
    direct = [str(room.get("id")) for room in rooms if str(room.get("id")) == ref]
    if direct:
        return direct
    canonical = str(ref or "").replace(" ", "_").lower()
    return [str(room.get("id")) for room in rooms if str(room.get("type", "")).replace(" ", "_").lower() == canonical]


def _required_edges(rooms: Sequence[dict], contract: IntentContract) -> List[TopologyEdge]:
    result: List[TopologyEdge] = []
    for constraint in contract.constraints:
        if not constraint.target or constraint.kind not in {
            ConstraintKind.DIRECT_CONNECTION, ConstraintKind.OPEN_FLOW,
            ConstraintKind.EXCLUSIVE_ACCESS, ConstraintKind.ADJACENT,
        }:
            continue
        # Only treat as required if HARD strength (user-specified required adjacency)
        if constraint.kind == ConstraintKind.ADJACENT and constraint.strength != ConstraintStrength.HARD:
            continue
        sources = _resolve_refs(constraint.source, rooms)
        targets = _resolve_refs(constraint.target, rooms)
        if not sources or not targets:
            continue
        # An explicit instance id is exact. A repeated type reference is paired
        # deterministically rather than connected to every duplicate.
        for source, target in zip(sources, targets if len(targets) > 1 else targets * len(sources)):
            if constraint.kind == ConstraintKind.OPEN_FLOW:
                intent = "open_flow"
            elif constraint.kind == ConstraintKind.DIRECT_CONNECTION:
                # Explicit direct access (door required)
                intent = "direct_door"
            elif constraint.kind == ConstraintKind.EXCLUSIVE_ACCESS:
                # Exclusive access (ensuite) - attached edge
                intent = "attached"
            elif constraint.kind == ConstraintKind.ADJACENT:
                # Required adjacency (HARD) - shared wall only, NO door mandated
                intent = "adjacent"
            else:
                intent = "direct_door"
            result.append(TopologyEdge(
                source, target,
                intent=intent,
                origin=constraint.origin.value,
                strength=constraint.strength.value,
                weight=constraint.weight,
                reason=constraint.kind.value,
            ))
    return result


def _preferred_edges(rooms: Sequence[dict], contract: IntentContract) -> List[TopologyEdge]:
    result: List[TopologyEdge] = []
    for constraint in contract.constraints:
        if not constraint.target or constraint.kind != ConstraintKind.ADJACENT:
            continue
        sources, targets = _resolve_refs(constraint.source, rooms), _resolve_refs(constraint.target, rooms)
        if sources and targets:
            result.append(TopologyEdge(
                sources[0], targets[0], intent="adjacent", origin=constraint.origin.value,
                strength=constraint.strength.value, weight=constraint.weight,
                reason="explicit_adjacency",
            ))
    return result


def _enforce_exclusive_ownership(
    edges: Iterable[TopologyEdge], rooms: Sequence[dict], contract: IntentContract,
) -> List[TopologyEdge]:
    """Make each exclusive room a leaf connected only to its exact owner."""
    result = list(edges)
    for constraint in contract.constraints:
        if constraint.kind != ConstraintKind.EXCLUSIVE_ACCESS or not constraint.target:
            continue
        sources, targets = _resolve_refs(constraint.source, rooms), _resolve_refs(constraint.target, rooms)
        for source, target in zip(sources, targets if len(targets) > 1 else targets * len(sources)):
            # source = exclusive room (e.g., bathroom), target = owner (e.g., bedroom)
            exclusive_room = source
            owner = target
            # Remove all edges connecting the exclusive room to anything except its owner
            result = [item for item in result if not (exclusive_room in (item.source, item.target) and owner not in (item.source, item.target))]
            # Add the exclusive owner edge
            result.append(TopologyEdge(
                exclusive_room, owner, intent="attached", origin=constraint.origin.value,
                strength="hard", weight=constraint.weight, reason="exclusive_owner",
            ))
    return dedupe_edges(result)


def _materialize(candidate: TopologyCandidate, contract: IntentContract) -> TopologyCandidate:
    rooms = copy.deepcopy(candidate.rooms)
    by_id = {str(room.get("id")): room for room in rooms}
    for room in rooms:
        room["connections"] = []
    for item in dedupe_edges(candidate.edges):
        if item.source not in by_id or item.target not in by_id:
            continue
        target = by_id[item.target]
        by_id[item.source]["connections"].append({
            "target_room": target.get("type"),
            "target_room_id": item.target,
            "intent": item.intent,
            "kind": "direct_connection" if item.intent == "direct_door" else item.intent,
            "strength": item.strength,
            "origin": item.origin,
            "weight": max(1, int(10 * item.weight)),
            "topology_edge": True,
            "reason": item.reason,
        })

    # Near/far and direction requirements remain typed geometry objectives.
    rooms = apply_contract_to_room_specs(rooms, contract)
    candidate.rooms = rooms
    candidate.edges = dedupe_edges(candidate.edges)
    return candidate


def apply_contract_to_room_specs(
    rooms: Iterable[Dict[str, Any]], contract: IntentContract
) -> List[Dict[str, Any]]:
    """Attach geometry-relevant typed constraints without flattening semantics.

    Inline replacement for intent_compiler.apply_contract_to_room_specs.
    """
    import copy
    from .constraint_schema import ConstraintKind

    result = copy.deepcopy(list(rooms))
    by_id = {str(room.get("id")): room for room in result}
    by_type: Dict[str, List[Dict[str, Any]]] = {}
    for room in result:
        by_type.setdefault(_canonical(room.get("type")), []).append(room)

    def targets(ref: str) -> List[Dict[str, Any]]:
        if ref in by_id:
            return [by_id[ref]]
        return by_type.get(_canonical(ref), [])

    for constraint in contract.constraints:
        source_rooms = targets(constraint.source)
        for source in source_rooms:
            source.setdefault("typed_constraints", []).append(constraint.to_dict())
            if constraint.kind == ConstraintKind.DIRECTION:
                source.setdefault("direction_constraints", []).append(constraint.to_dict())
            elif constraint.target and constraint.kind in {ConstraintKind.NEAR, ConstraintKind.SEPARATION}:
                for target in targets(constraint.target)[:1]:
                    source.setdefault("connections", []).append({
                        "target_room": target.get("type"),
                        "target_room_id": target.get("id"),
                        "intent": "proximity" if constraint.kind == ConstraintKind.NEAR else "separation",
                        "kind": constraint.kind.value,
                        "strength": constraint.strength.value,
                        "origin": constraint.origin.value,
                        "weight": max(1, int(constraint.priority_weight / 20)),
                    })
    return result


def generate_topology_candidates(
    rooms: Iterable[dict], contract: IntentContract, count: int = 12
) -> List[TopologyCandidate]:
    rooms = _ensure_ids(rooms)
    assert_relation_endpoints(contract, rooms, candidate_id=contract.program_id or "topology-generation")
    zones = classify_rooms(rooms)
    living = choose_by_type(rooms, "living_room", "living", "family_lounge", "foyer")
    corridors = choose_all_by_type(rooms, "circulation", "corridor", "hallway", "passage", "lobby", "entrance_lobby")
    corridor = corridors[0] if corridors else ""
    # Every corridor the program was given, not just the first. ensure_circulation
    # provisions extra hubs for a busy floor and they used to receive one stub
    # edge each and carry nothing, leaving one corridor to seat every door.
    chain = hub_chain(corridors)
    foyer = choose_by_type(rooms, "foyer", "entrance_lobby")
    entry = contract.entry_room_id if contract.entry_room_id in {str(r.get("id")) for r in rooms} else (foyer or living or corridor)
    default_hub = corridor or living or entry
    required = _required_edges(rooms, contract)
    preferred = _preferred_edges(rooms, contract)
    base_public = public_chain(rooms, contract.open_plan)
    # Preserve the explicit outdoor entrance connection to the public core.
    entry_link = edge(entry, living or corridor, reason="explicit_entry_sequence") if entry and entry != living and entry in zones["outdoor"] else None
    if entry_link:
        base_public = dedupe_edges(base_public + [entry_link])

    candidates: List[tuple[str, List[TopologyEdge]]] = []

    # Public/private spine: the everyday residential grammar.
    private_hubs = corridors or ([living] if living else [])
    spine = base_public + list(chain) + private_branch(rooms, private_hubs)
    if living and corridor and living != corridor:
        item = edge(living, corridor, reason="public_private_threshold")
        if item: spine.append(item)
    candidates.append(("public_private_spine", attach_unhandled(rooms, spine, private_hubs or default_hub)))

    # Split branches: private circulation and service circulation diverge.
    split = list(base_public) + list(chain) + private_branch(rooms, private_hubs)
    candidates.append(("split_public_private_branches", attach_unhandled(rooms, split, private_hubs or default_hub)))

    # Small central lobby. Unlike a living-room hub, a lobby may branch freely.
    lobby_hubs = corridors or [h for h in (foyer, living) if h]
    lobby_edges = list(base_public) + list(chain) + private_branch(rooms, lobby_hubs)
    candidates.append(("small_central_lobby", attach_unhandled(rooms, lobby_edges, lobby_hubs)))

    # Open-plan public core is rewarded only when the request supports it.
    open_edges = public_chain(rooms, True) + list(chain) + private_branch(rooms, private_hubs)
    if living and corridor and living != corridor:
        item = edge(living, corridor, reason="open_core_private_threshold")
        if item: open_edges.append(item)
    candidates.append(("open_plan_public_core", attach_unhandled(rooms, open_edges, private_hubs or default_hub)))

    # A compact hub remains an option; adaptive privacy scoring decides when it
    # is suitable instead of a global maximum-degree rule.
    compact_hub = living or entry or corridor
    hub_edges = [TopologyEdge(compact_hub, str(room.get("id")), reason="compact_hub")
                 for room in rooms if compact_hub and str(room.get("id")) != compact_hub]
    candidates.append(("compact_central_hub", hub_edges))

    # Linear spine attaches destinations to the circulation line and public
    # service rooms in their natural sequence.
    linear = list(base_public) + list(chain) + private_branch(rooms, private_hubs)
    candidates.append(("linear_spine", attach_unhandled(rooms, linear, private_hubs or default_hub)))

    # Explore mixed public/private branches rather than forcing every
    # private destination onto a single short corridor.
    from .planning_rules import zone, can_connect, can_transit
    by_id = {r["id"]: r for r in rooms}
    owners = {}
    for item in _enforce_exclusive_ownership([], rooms, contract):
        if item.intent == "attached":
            owners[item.source] = item.target
    for r in rooms:
        owner = r.get("assigned_to") or r.get("attached_to_id")
        if owner and zone(r) == "sanitary":
            owners.setdefault(r["id"], str(owner))
    leaves = [r["id"] for r in rooms if zone(r) in ("private", "sanitary")
              and r["id"] not in owners and r["id"] != entry]
    if corridor and living and corridor != living and leaves:
        base = [item for item in candidates[0][1]
                if not (item.intent in ("direct_door", "open_flow", "standard")
                        and (item.source in leaves or item.target in leaves))]
        # Both hubs are connected to the public core. Rotate which private
        # leaves use the corridor, including common bathrooms.
        for offset in range(min(len(leaves), 6)):
            for split_at in sorted({1, max(1, len(leaves)//2), len(leaves)-1}):
                if not 0 < split_at < len(leaves):
                    continue
                ordered = leaves[offset:] + leaves[:offset]
                branch = list(base)
                for index, rid in enumerate(ordered):
                    anchor = corridor if index < split_at else living
                    if can_connect(anchor, rid, by_id, owners):
                        branch.append(TopologyEdge(anchor, rid, reason="mixed_privacy_safe_branch"))
                candidates.append((f"mixed_circulation__{offset}_{split_at}", dedupe_edges(branch)))

    seeds = [(name, edges) for name, edges in candidates if not name.startswith("mixed_circulation__")]
    for name, edges in seeds:
        candidates.append((f"{name}__short_corridor", mutate_insert_short_corridor(edges, rooms, corridor)))
        candidates.append((f"{name}__service_tail", mutate_move_utility_behind_kitchen(edges, rooms)))
        candidates.append((f"{name}__split_hub", mutate_split_public_private_hub(edges, rooms, corridor)))

    # Structural reroutes supply genuine graph diversity for beam/Pareto
    # search. They are especially useful when the default spine is infeasible
    # geometrically: CP-SAT receives a different adjacency graph, not a new
    # random seed for the same one.
    room_by_id = {str(room.get("id")): room for room in rooms}
    alternate_hubs = list(dict.fromkeys(filter(None, [corridor, living, foyer, choose_by_type(rooms, "dining_room", "dining_area", "dining")])))
    spine_edges = candidates[0][1] if candidates else []
    for destination in zones["private"] + zones["service"] + zones["semi_public"]:
        for anchor in alternate_hubs:
            if destination == entry or destination == anchor:
                continue
            # Move the incoming branch without dropping downstream destinations.
            rerouted = [item for item in spine_edges
                        if item.target != destination or item.intent == "adjacent"]
            destination_type = room_by_id[destination].get("type", "")
            # Never reroute an assigned ensuite away from its owner.
            if room_by_id[destination].get("bathroom_role") == "attached" or room_by_id[destination].get("assigned_to"):
                continue
            if not can_transit(by_id[anchor]) or not can_connect(anchor, destination, by_id, owners):
                continue
            rerouted.append(TopologyEdge(anchor, destination, reason="move_room_to_different_branch"))
            candidates.append((f"reroute__{destination}__to__{anchor}", dedupe_edges(rerouted)))

    if foyer and corridor and living:
        changed_entry = [item for item in spine_edges if item.key not in {
            frozenset((foyer, living)), frozenset((foyer, corridor)), frozenset((living, corridor)),
        }]
        changed_entry.extend([
            TopologyEdge(foyer, corridor, reason="change_entry_sequence"),
            TopologyEdge(corridor, living, reason="change_entry_sequence"),
        ])
        candidates.append(("entry_foyer_to_lobby_to_living", dedupe_edges(changed_entry)))

    # NEU-008 (Neufert, printed p.66): prefer direct dining access to
    # kitchen or pantry. Record preference without pruning search families;
    # never manufacture a mandatory adjacency or override user constraints.
    dining_ids = set(choose_all_by_type(rooms, "dining_room", "dining_area", "dining"))
    service_ids = set(choose_all_by_type(rooms, "kitchen", "open_kitchen", "pantry"))

    def dining_access_score(edges):
        return sum(any(
            item.intent in {"direct_door", "open_flow"}
            and ((item.source == dining and item.target in service_ids)
                 or (item.target == dining and item.source in service_ids))
            for item in edges) for dining in dining_ids)

    # Keep the control topology first and preserve family diversity before
    # applying the bounded materialization limit. Dining access is a measured
    # preference, not a reason to exclude alternative circulation families.
    family_buckets = {}
    for name, edges in candidates:
        family_buckets.setdefault(topology_family_for_name(name), []).append((name, edges))
    family_order = list(family_buckets)
    if "mixed_circulation" in family_order:
        family_order.remove("mixed_circulation")
        family_order.insert(1, "mixed_circulation")
    candidates = [
        bucket[index]
        for index in range(max(map(len, family_buckets.values()), default=0))
        for family in family_order
        for bucket in [family_buckets[family]]
        if index < len(bucket)
    ]

    materialized: List[TopologyCandidate] = []
    seen = set()
    for name, edges in candidates:
        combined = _enforce_exclusive_ownership(required + preferred + ([entry_link] if entry_link else []) + edges, rooms, contract)
        signature = frozenset(item.semantic_key for item in combined)
        if signature in seen:
            continue
        seen.add(signature)
        family = topology_family_for_name(name)
        signature_text = "|".join(
            sorted(f"{min(item.source, item.target)}>{max(item.source, item.target)}:{item.intent}" for item in combined)
        )
        candidate_id = "cand_" + hashlib.sha256(
            f"{family}|{name}|{signature_text}".encode("utf-8")
        ).hexdigest()[:16]
        materialized.append(_materialize(TopologyCandidate(
            name, copy.deepcopy(rooms), combined,
            topology_family=family, candidate_id=candidate_id,
            objectives={"NEU-008_dining_access": float(dining_access_score(combined))}
            if dining_ids and service_ids else {},
        ), contract))
        if len(materialized) >= max(1, count):
            break
    return materialized
