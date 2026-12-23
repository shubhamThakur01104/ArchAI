"""Local MCP adapter. No LLM client, API credentials or chat agent required."""
import argparse
import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path

# Temporary development policy for saved conceptual floorplan generation.
# Restore True to require a fresh interactive approval for every attempt.
REQUIRE_FLOORPLAN_APPROVAL = False

from tools.project_memory import ProjectMemory
from tools.requirements_interview import RequirementsInterview
from tools.design_knowledge import DesignKnowledge

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

class RoomInput(InputModel):
    id: str = Field(min_length=1)
    type: str = Field(min_length=1)
    width: float = Field(gt=0, description="Clear internal width in feet")
    length: float = Field(gt=0, description="Clear internal length in feet")
    bathroom_role: Literal["attached", "common"] | None = None
    assigned_to: str | None = None
    attached_to_id: str | None = None

    @model_validator(mode="after")
    def ownership(self):
        if self.assigned_to and self.attached_to_id and self.assigned_to != self.attached_to_id:
            raise ValueError("Conflicting bathroom owners")
        if any(t in self.type.lower() for t in ("bath", "toilet")):
            if not self.bathroom_role:
                raise ValueError("Specify bathroom_role: attached or common")
            if self.bathroom_role == "attached" and not (self.assigned_to or self.attached_to_id):
                raise ValueError("Attached bathroom requires owner room ID")
        return self

class SetbacksInput(InputModel):
    north: float = Field(ge=0)
    south: float = Field(ge=0)
    east: float = Field(ge=0)
    west: float = Field(ge=0)

class AdjacencyInput(InputModel):
    source: str
    target: str

class RequestInput(InputModel):
    plot_width: float | None = Field(default=None, gt=0)
    plot_length: float | None = Field(default=None, gt=0)
    entrance_boundary: Literal["north", "south", "east", "west"] | None = None
    entrance_room_id: str | None = None
    rooms: list[RoomInput] | None = Field(default=None, min_length=1, max_length=20)
    setbacks: SetbacksInput | None = None
    required_adjacencies: list[AdjacencyInput] | None = None
    forbidden_adjacencies: list[AdjacencyInput] | None = None
    opening_width_ft: float | None = Field(default=None, gt=0)
    conceptual_design_mode: bool | None = None

class BudgetInput(InputModel):
    limit_inr: float | None = Field(default=None, gt=0)
    rate_per_sqft_inr: float | None = Field(default=None, gt=0)
    extras_inr: float | None = Field(default=None, ge=0)
    contingency_fraction: float | None = Field(default=None, ge=0, le=1)
    gross_area_sqft: float | None = Field(default=None, gt=0)

class ContextInput(InputModel):
    configuration: str | None = None
    family_members: int | None = Field(default=None, ge=0)
    occupants: str | None = None
    floors: str | None = None
    parking: str | None = None
    kitchen_style: str | None = None
    accessibility: str | None = None
    vastu: str | None = None
    ventilation: str | None = None
    future_expansion: str | None = None
    budget: BudgetInput | None = None
    family: dict | None = None
    room_priorities: dict | None = None
    site_exposure: dict | None = None
    site_program: dict | None = None

class FurnitureInput(InputModel):
    id: str
    kind: Literal["bed","sofa","table","wardrobe","counter","toilet","basin","shower","kitchen_counter","fridge"]
    width: float = Field(gt=0)
    length: float = Field(gt=0)

class VehicleInput(InputModel):
    width: float = Field(gt=0, description="Vehicle plus required lateral clearance")
    length: float = Field(gt=0, description="Vehicle plus required longitudinal clearance")

class StairInput(InputModel):
    height_ft: float = Field(gt=0)
    kind: Literal["straight","L","U"]
    width_ft: float = Field(gt=0)
    max_riser_ft: float = Field(gt=0)
    tread_ft: float = Field(gt=0)
    landing_ft: float = Field(gt=0)

class FunctionalBrief(InputModel):
    furniture: list[FurnitureInput] | None = Field(default=None, max_length=20)
    clearance_ft: float | None = Field(default=None, gt=0)
    vehicles: list[VehicleInput] | None = Field(default=None, max_length=20)
    stair: StairInput | None = None

    @model_validator(mode="after")
    def check_clearance(self):
        if self.furniture and self.clearance_ft is None:
            raise ValueError("Supply furniture clearance")
        return self

class DimensionOption(InputModel):
    room_id: str
    mode: Literal["fixed", "flexible", "automatic"]
    preferred_width: float = Field(gt=0)
    preferred_length: float = Field(gt=0)
    minimum_width: float | None = Field(default=None, gt=0)
    minimum_length: float | None = Field(default=None, gt=0)
    maximum_width: float | None = Field(default=None, gt=0)
    maximum_length: float | None = Field(default=None, gt=0)


ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def project_session(project_id):
    """Serialize MCP and local approval operations for one project."""
    projects = ProjectMemory()
    folder = projects._folder(project_id)
    if not folder.is_dir():
        raise ValueError("Unknown project")
    lock = folder / ".mcp.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("Project busy or interrupted; inspect lock before recovery") from None
    try:
        interview = RequirementsInterview()
        projects.resume(project_id, interview)
        yield projects, interview
    finally:
        lock.rmdir()


def review(projects, interview):
    state = interview.status()
    knowledge = DesignKnowledge()
    conflicts = knowledge.check(interview.request) if not state["questions"] and not state["errors"] else []
    state["knowledge_conflicts"] = conflicts
    state["ready"] = state["ready"] and not conflicts
    # Never expose the legacy session token to the model.
    state.pop("approval_code", None)
    state["approved"] = False
    events = projects.history(projects.active)
    snapshots = [e for e in events if e["kind"] == "requirements"]
    payload = dict(request=state["request"], context=state["context"],
                   unresolved=state["unresolved"], revision=knowledge.revision(),
                   snapshot=snapshots[-1]["timestamp"] if snapshots else None)
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
    state["review_digest"] = digest
    state["project_id"] = projects.active
    state["construction_approval"] = False
    return state


def create_project(name: str) -> dict:
    """Create a persistent local architectural project; no drawing generated."""
    projects = ProjectMemory()
    return {"project_id": projects.create(name), "name": name}


def list_projects() -> list:
    """List local saved architectural projects."""
    return ProjectMemory().list_projects()


def get_project_status(project_id: str) -> dict:
    """Read requirements, missing questions, budget and feasibility; no generation."""
    with project_session(project_id) as (projects, interview):
        state = review(projects, interview)
        if not state["ready"]:
            from tools.layout_alternatives import consult_constraints
            state["consultation"] = consult_constraints(state["request"], state["context"])
        return state


def update_requirements(project_id: str, request: RequestInput | None = None,
                        context: ContextInput | None = None, unresolved: list[str] | None = None) -> dict:
    """Save client facts using existing interview schema. Omit unchanged fields.
    Request: plot_width, plot_length, entrance_boundary, rooms, entrance_room_id,
    setbacks, required_adjacencies, forbidden_adjacencies, opening_width_ft,
    conceptual_design_mode. Context: configuration, family_members, occupants,
    floors, parking, kitchen_style, accessibility, vastu, ventilation, budget,
    future_expansion, family, room_priorities, site_exposure, site_program.
    Budget: limit_inr, rate_per_sqft_inr, extras_inr, contingency_fraction,
    gross_area_sqft. Unresolved is the complete outstanding list if supplied.
    """
    with project_session(project_id) as (projects, interview):
        request = request.model_dump(exclude_none=True) if request is not None else None
        context = context.model_dump(exclude_none=True) if context is not None else None
        # Recover legacy null optional values without erasing confirmed facts.
        for key in ("opening_width_ft", "required_adjacencies", "forbidden_adjacencies", "conceptual_design_mode"):
            if interview.request.get(key) is None:
                interview.request.pop(key, None)
        if isinstance(interview.context.get("budget"), dict):
            interview.context["budget"] = {k: v for k, v in interview.context["budget"].items() if v is not None}
        json.dumps([request, context, unresolved], allow_nan=False)
        interview.update(request=request, context=context, unresolved=unresolved)
        projects.save_requirements(interview)
        return review(projects, interview)


def revise_requirements(project_id: str, edits: list[dict]) -> dict:
    """Propose and save scoped room edits using the existing revision engine.
    Show the client all changes; fresh local approval is required."""
    from tools.design_revision import propose_revision
    with project_session(project_id) as (projects, interview):
        candidate, result = propose_revision(interview, edits)
        if result["changed"]:
            projects.save_requirements(candidate)
        state = review(projects, candidate)
        state["edits"] = result["edits"]
        state["limitations"] = result["limitations"]
        return state


def review_room_dimensions(project_id: str, options: list[DimensionOption],
                           functional_briefs: dict[str, FunctionalBrief] | None = None,
                           gross_allowance_fraction: float | None = None,
                           outdoor_room_ids: list[str] | None = None,
                           geometry_labels: list[Literal['saved','compact','preferred','spacious']] | None = None,
                           geometry_seconds: int = 10,
                           blocked_sides: list[Literal['north','south','east','west']] | None = None,
                           ranking_weights: dict[Literal['compactness','usable_space','ventilation','furniture','cost_efficiency'], float] | None = None,
                           persist_proposals: bool = False) -> dict:
    """Dimension alternatives; optionally persist exact conceptual proposals. Preferred sizes are architect/AI proposals,
    not standards. Fixed sizes stay unchanged; flexible/automatic ranges must be
    explicitly supplied. Optional bounded geometry diagnostics and advisory ranking. No requirement changes or approval."""
    from copy import deepcopy
    from tools.layout_alternatives import assess_feasibility
    from archai.homeai.client_planning import assess_client_program
    from archai.homeai.functional_review import assess_functions, candidate_cost
    briefs = {rid: brief.model_dump(exclude_none=True) for rid, brief in (functional_briefs or {}).items()}
    with project_session(project_id) as (projects, interview):
        request = deepcopy(interview.request)
        rooms = request.get("rooms")
        if not isinstance(rooms, list) or not rooms:
            raise ValueError("Save a structured room schedule first")
        rooms = [RoomInput.model_validate(r).model_dump(exclude_none=True) for r in rooms]
        indexed = {r["id"]: r for r in rooms}
        if len(indexed) != len(rooms):
            raise ValueError("Duplicate room IDs")
        seen = set()
        ranges = {}
        for option in options:
            rid = option.room_id
            if rid not in indexed or rid in seen:
                raise ValueError("Unknown or duplicate option room ID")
            seen.add(rid)
            room = indexed[rid]
            preferred = (option.preferred_width, option.preferred_length)
            if option.mode == "fixed":
                if preferred != (room["width"], room["length"]):
                    raise ValueError("Fixed room must retain saved dimensions")
                continue
            low = (option.minimum_width, option.minimum_length)
            high = (option.maximum_width, option.maximum_length)
            if any(v is None for v in low + high):
                raise ValueError("Flexible/automatic rooms require explicit min/max bounds")
            if any(not a <= b <= c for a,b,c in zip(low, preferred, high)):
                raise ValueError("Preferred dimensions must lie within bounds")
            ranges[rid] = (low, preferred, high)
        candidates = []
        for label, index in (("saved", None), ("compact", 0), ("preferred", 1), ("spacious", 2)):
            candidate = deepcopy(rooms)
            for room in candidate:
                if index is not None and room["id"] in ranges:
                    room["width"], room["length"] = ranges[room["id"]][index]
            if any(c["rooms"] == candidate for c in candidates):
                continue
            args = dict(request, rooms=candidate)
            feasibility = assess_feasibility(args)
            planning = assess_client_program(candidate, interview.context)
            functions = assess_functions(candidate, briefs)
            cost = candidate_cost(candidate, interview.context.get("budget"),
                                  gross_allowance_fraction, outdoor_room_ids or ())
            candidates.append(dict(label=label, rooms=candidate, feasibility=feasibility,
                                   client_planning=planning, functional_review=functions,
                                   candidate_cost=cost,
                                   knowledge_conflicts=DesignKnowledge().check(args),
                                   scheduled_area_sqft=sum(r["width"]*r["length"] for r in candidate)))
        if geometry_labels:
            from tools.geometry_review import review_geometry
            if len(geometry_labels) > 2 or len(set(geometry_labels)) != len(geometry_labels):
                raise ValueError("Select one or two distinct geometry labels")
            if not 1 <= geometry_seconds <= 20:
                raise ValueError("Geometry seconds must be 1..20")
            available = {c["label"]: c for c in candidates}
            if set(geometry_labels) - set(available):
                raise ValueError("Choose distinct returned candidate labels; identical schedules are deduplicated")
            for label in geometry_labels:
                c = available[label]
                if c["feasibility"]["errors"] or c["knowledge_conflicts"]:
                    c["geometry_review"] = dict(status="blocked", blockers=c["feasibility"]["errors"]+c["knowledge_conflicts"])
                elif request.get("opening_width_ft", 3.0) != 3.0:
                    c["geometry_review"] = dict(status="blocked", blockers=["Custom opening width not supported by diagnostic adapter"])
                else:
                    c["geometry_review"] = review_geometry(dict(request, rooms=c["rooms"]),
                        knowledge_conflicts=c["knowledge_conflicts"], seconds=geometry_seconds/len(geometry_labels),
                        blocked_sides=blocked_sides or ())
                    from archai.homeai.placed_functional_review import assess_placed
                    for proposal in c["geometry_review"].get("candidates", []):
                        proposal["placed_functional_review"] = assess_placed(
                            proposal, dict(request, rooms=c["rooms"]), briefs=briefs,
                            budget=interview.context.get("budget"), blocked_sides=blocked_sides or ())
        comparison = None
        if ranking_weights is not None:
            from archai.homeai.architect_ranking import compare_proposals
            if not geometry_labels:
                raise ValueError("Ranking requires explicit geometry labels")
            comparison = compare_proposals(candidates, weights=ranking_weights, ranges=ranges)
        snapshots = []
        if persist_proposals:
            if not geometry_labels:
                raise ValueError("Persistence requires explicit geometry labels")
            from tools.candidate_snapshot import save_proposals
            snapshots = save_proposals(projects, review(projects, interview), candidates,
                                       blocked_sides or (), ranges)
        return dict(candidates=candidates, comparison=comparison, snapshot_ids=snapshots, saved=False, approved=False,
                    limitations=["Optional geometry diagnostics are conceptual; airflow, structural and statutory compliance remain unverified.",
                                 "Legacy budget uses supplied gross area; candidate_cost is a separate lower bound or explicit allowance scenario. Outdoor exclusions affect candidate cost only.",
                                 "No automatic selection; architect must explicitly save chosen dimensions."])


def read_design_rules() -> list:
    """Read confirmed architectural knowledge; never alter rules."""
    return DesignKnowledge().rules()


def generate_approved_floorplan(project_id: str, snapshot_id: str | None = None) -> dict:
    """Generate exact ready saved requirements. Manual approval is optional in development.
    Selected candidate export still requires approval. No construction approval or visual verification is implied."""
    with project_session(project_id) as (projects, interview):
        state = review(projects, interview)
        if snapshot_id is not None:
            from tools.candidate_snapshot import load_snapshot, export_request
            from tools.approved_candidate_export import export_selected_candidate
            event = load_snapshot(projects,state,snapshot_id)
            receipts = [e for e in projects.history(project_id)
                        if e["kind"] in ("candidate_approval","candidate_consumed")]
            if not receipts or receipts[-1]["kind"]!="candidate_approval" or receipts[-1]["snapshot_id"]!=snapshot_id or receipts[-1]["digest"]!=event["digest"]:
                return dict(success=False,status="human_candidate_approval_required",
                            command=f"python -m tools.mcp_server approve-candidate {project_id} {snapshot_id}")
            projects._write(projects._folder(project_id),dict(kind="candidate_consumed",snapshot_id=snapshot_id,digest=event["digest"]))
            payload=event["payload"]
            result=export_selected_candidate(dict(client_approved=True,selected=payload["candidate"]),
                export_request(payload),conceptual_geometry_only=True)
            projects.record_generation("export_selected_candidate",dict(snapshot_id=snapshot_id),result)
            return dict(result,success=True,snapshot_id=snapshot_id)
        if not state["ready"]:
            from tools.layout_alternatives import consult_constraints
            return {"success": False, "status": "requirements_not_ready", "review": state,
                    "consultation": consult_constraints(state["request"], state["context"])}
        if REQUIRE_FLOORPLAN_APPROVAL:
            events = projects.history(project_id)
            receipts = [e for e in events if e["kind"] in ("mcp_approval", "mcp_consumed")]
            if not receipts or receipts[-1]["kind"] != "mcp_approval" or receipts[-1]["digest"] != state["review_digest"]:
                return {"success": False, "status": "human_approval_required",
                        "command": f"python -m tools.mcp_server approve {project_id}"}
            # Consume before execution; no automatic retry after failure.
            projects._write(projects._folder(project_id), dict(kind="mcp_consumed", digest=state["review_digest"]))
        else:
            projects._write(projects._folder(project_id), dict(kind="mcp_consumed", digest=state["review_digest"], approval_required=False))
        from tools.floorplan_generator import generate_floorplan
        request = dict(state["request"])
        context = state["context"]
        preference = context.get("vastu")
        if isinstance(preference, str) and preference.lower() in ("off", "preferred", "strict"):
            request["vastu_mode"] = preference.lower()
        result = generate_floorplan(**request)
        if result.get("success"):
            from archai.homeai.client_planning import assess_client_program
            planning = assess_client_program(result.get("rooms", []), context)
            result["client_requirement_review"] = dict(
                conflicts=planning["conflicts"], questions=planning["questions"],
                parking_requested=context.get("parking"), parking_verified=False,
                client_brief_verified=False,
                requires_review=True)
            if planning["conflicts"]:
                result["status"] = "requirements_review_required"
                result["success"] = False
        if not result.get("success"):
            from tools.layout_alternatives import consult_constraints
            result["consultation"] = consult_constraints(request, context, result)
        projects.record_generation("generate_floorplan", state["request"], result)
        return dict(result, construction_approval=False, visual_verified=False, human_approval_required=REQUIRE_FLOORPLAN_APPROVAL)


def approve_locally(project_id):
    """Separate interactive terminal, deliberately not an MCP tool."""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("Approval requires a separate interactive human terminal")
    with project_session(project_id) as (projects, interview):
        state = review(projects, interview)
        print(json.dumps(state, indent=2, ensure_ascii=False))
        if not state["ready"]:
            raise ValueError("Resolve all outstanding requirements and conflicts first")
        phrase = "APPROVE " + state["review_digest"][:12]
        if input("Review exact request and context. Type " + phrase + ": ").strip() != phrase:
            print("Approval cancelled")
            return
        projects._write(projects._folder(project_id), dict(kind="mcp_approval", digest=state["review_digest"]))
        print("One generation approved. Return to Claude Code.")


def approve_candidate_locally(project_id,snapshot_id):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("Approval requires a separate interactive human terminal")
    from tools.candidate_snapshot import load_snapshot
    with project_session(project_id) as (projects,interview):
        state=review(projects,interview)
        event=load_snapshot(projects,state,snapshot_id)
        print(json.dumps(dict(current_review=state,proposal=event["payload"],
                              conceptual_only=True,construction_approval=False),indent=2,ensure_ascii=False))
        phrase="APPROVE CONCEPT "+event["digest"][:12]
        if input("Review exact geometry and unresolved requirements. Type "+phrase+": ").strip()!=phrase:
            print("Approval cancelled")
            return
        projects._write(projects._folder(project_id),dict(kind="candidate_approval",snapshot_id=snapshot_id,digest=event["digest"]))
        print("One conceptual candidate export approved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["serve", "approve", "approve-candidate"], nargs="?", default="serve")
    parser.add_argument("project_id", nargs="?")
    parser.add_argument("snapshot_id", nargs="?")
    args = parser.parse_args()
    if args.action == "approve-candidate":
        if not args.project_id or not args.snapshot_id:
            parser.error("approve-candidate requires project and snapshot IDs")
        approve_candidate_locally(args.project_id,args.snapshot_id)
        return
    if args.snapshot_id:
        parser.error("Unexpected snapshot ID")
    if args.action == "approve":
        if not args.project_id:
            parser.error("approve requires project_id")
        approve_locally(args.project_id)
        return
    if args.project_id:
        parser.error("serve does not accept project_id")
    from mcp.server.fastmcp import FastMCP
    server = FastMCP("ArchAI")
    for function in (create_project, list_projects, get_project_status, update_requirements,
                     revise_requirements, review_room_dimensions, read_design_rules, generate_approved_floorplan):
        server.tool()(function)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
