"""Local MCP adapter. No LLM client, API credentials or chat agent required."""
import argparse
import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from tools.project_memory import ProjectMemory
from tools.requirements_interview import RequirementsInterview
from tools.design_knowledge import DesignKnowledge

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
        return review(projects, interview)


def update_requirements(project_id: str, request: dict | None = None,
                        context: dict | None = None, unresolved: list[str] | None = None) -> dict:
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


def read_design_rules() -> list:
    """Read confirmed architectural knowledge; never alter rules."""
    return DesignKnowledge().rules()


def generate_approved_floorplan(project_id: str) -> dict:
    """Generate exact saved requirements only after separate local human approval.
    No construction approval or visual verification is implied."""
    with project_session(project_id) as (projects, interview):
        state = review(projects, interview)
        if not state["ready"]:
            return {"success": False, "status": "requirements_not_ready", "review": state}
        events = projects.history(project_id)
        receipts = [e for e in events if e["kind"] in ("mcp_approval", "mcp_consumed")]
        if not receipts or receipts[-1]["kind"] != "mcp_approval" or receipts[-1]["digest"] != state["review_digest"]:
            return {"success": False, "status": "human_approval_required",
                    "command": f"python -m tools.mcp_server approve {project_id}"}
        # Consume before execution; no automatic retry after failure.
        projects._write(projects._folder(project_id), dict(kind="mcp_consumed", digest=state["review_digest"]))
        from tools.floorplan_generator import generate_floorplan
        result = generate_floorplan(**state["request"])
        projects.record_generation("generate_floorplan", state["request"], result)
        return dict(result, construction_approval=False, visual_verified=False)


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["serve", "approve"], nargs="?", default="serve")
    parser.add_argument("project_id", nargs="?")
    args = parser.parse_args()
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
                     revise_requirements, read_design_rules, generate_approved_floorplan):
        server.tool()(function)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
