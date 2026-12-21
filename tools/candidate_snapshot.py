"""Local immutable-by-convention proposal events; no model-supplied geometry."""
import hashlib
import json
from uuid import uuid4
from tools.design_knowledge import DesignKnowledge

REQUIRED=("requirements","dimensions","overlap","physical_geometry",
          "internal_openings","circulation","entrance_realization","window_realization")

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()

def save_proposals(projects, state, schedules, blocked_sides, ranges):
    saved=[]
    for schedule in schedules:
        if schedule["knowledge_conflicts"]: continue
        if any(r["id"] in ranges and not all(a<=v<=b for a,v,b in zip(
                ranges[r["id"]][0],(r["width"],r["length"]),ranges[r["id"]][2]))
                for r in schedule["rooms"]): continue
        for proposal in schedule.get("geometry_review",{}).get("candidates",[]):
            if any(proposal["checks"].get(k)!="pass" for k in REQUIRED): continue
            request=dict(state["request"],rooms=schedule["rooms"])
            if DesignKnowledge().check(request): continue
            payload=dict(base_digest=state["review_digest"],request=request,
                         candidate=proposal,blocked_sides=list(blocked_sides),
                         label=schedule["label"])
            sid=uuid4().hex
            projects._write(projects._folder(projects.active),dict(kind="candidate_snapshot",
                snapshot_id=sid,payload=payload,digest=digest(payload)))
            proposal["snapshot_id"]=sid
            saved.append(sid)
    return saved

def load_snapshot(projects,state,snapshot_id):
    matches=[e for e in projects.history(projects.active)
             if e["kind"]=="candidate_snapshot" and e["snapshot_id"]==snapshot_id]
    if len(matches)!=1: raise ValueError("Unknown candidate snapshot")
    event=matches[0]; payload=event["payload"]
    if digest(payload)!=event["digest"] or payload["base_digest"]!=state["review_digest"]:
        raise ValueError("Candidate snapshot stale or changed; fresh review required")
    if DesignKnowledge().check(payload["request"]):
        raise ValueError("Confirmed knowledge conflict")
    if any(payload["candidate"]["checks"].get(k)!="pass" for k in REQUIRED):
        raise ValueError("Candidate geometry checks incomplete")
    return event

def export_request(payload):
    r=payload["request"]; s=r["setbacks"]
    return dict(rooms=r["rooms"],rules=[],blocked_sides=payload["blocked_sides"],
        solver_options=dict(plot_width=r["plot_width"],plot_length=r["plot_length"],
            allowed_bounds=(s["west"],s["south"],r["plot_width"]-s["east"],r["plot_length"]-s["north"]),
            entry_room_id=r["entrance_room_id"],entrance_boundary=r["entrance_boundary"]))
