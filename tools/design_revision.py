"""Apply scoped requirement edits to a copy; generation uses existing approval gate."""
from copy import deepcopy
from tools.requirements_interview import RequirementsInterview
from tools.validation import validate_dimension

def propose_revision(interview, edits):
    if not isinstance(edits,list) or not 1<=len(edits)<=20:
        raise ValueError("Provide 1 to 20 explicit edits")
    before=deepcopy(interview.request)
    request=deepcopy(before)
    rooms=request["rooms"]
    def find(rid):
        matches=[r for r in rooms if r["id"]==rid]
        if len(matches)!=1: raise ValueError("Unknown or ambiguous room: "+str(rid))
        return matches[0]
    for edit in edits:
        op=edit["op"]
        if op=="resize":
            room=find(edit["room_id"])
            values=edit["dimensions"]
            if not values or set(values)-{"width","length"}: raise ValueError("Specify width or length")
            for k,v in values.items():
                room[k]=validate_dimension(k,v)
        elif op=="add_room":
            room=deepcopy(edit["room"])
            if any(r["id"]==room["id"] for r in rooms): raise ValueError("Duplicate room ID")
            rooms.append(room)
        elif op=="remove_room":
            room=find(edit["room_id"])
            rid=room["id"]
            if request.get("entrance_room_id")==rid or any(r.get("assigned_to")==rid or r.get("attached_to_id")==rid for r in rooms):
                raise ValueError("Resolve entrance or bathroom ownership first")
            if any(rid in (e["source"],e["target"]) for k in ("required_adjacencies","forbidden_adjacencies") for e in request.get(k,[]) or []):
                raise ValueError("Resolve room adjacency references first")
            rooms.remove(room)
        elif op=="bathroom":
            room=find(edit["room_id"])
            if not any(t in room["type"].lower() for t in ("bath","toilet")): raise ValueError("Not a bathroom")
            role=edit["role"]
            if role not in ("attached","common"): raise ValueError("Invalid bathroom role")
            room.pop("assigned_to",None); room.pop("attached_to_id",None)
            room["bathroom_role"]=role
            if role=="attached":
                owner=find(edit["owner_id"])
                if owner is room or "bed" not in owner["type"].lower(): raise ValueError("Owner must be a bedroom")
                room["assigned_to"]=owner["id"]
        elif op=="adjacency":
            a,b=edit["source"],edit["target"]
            find(a); find(b)
            if a==b: raise ValueError("Self adjacency")
            key=edit["kind"]
            if key not in ("required_adjacencies","forbidden_adjacencies"): raise ValueError("Invalid adjacency kind")
            edges=request.setdefault(key,[])
            pair={a,b}
            matches=[e for e in edges if {e["source"],e["target"]}==pair]
            if edit["action"]=="remove":
                if not matches: raise ValueError("Adjacency not found")
                request[key]=[e for e in edges if e not in matches]
            elif edit["action"]=="add":
                if not matches: edges.append(dict(source=a,target=b))
            else: raise ValueError("Invalid adjacency action")
        else: raise ValueError("Unsupported revision operation")
    candidate=RequirementsInterview()
    status=candidate.update(request=request,context=interview.context,unresolved=interview.unresolved)
    return candidate,dict(status,previous_request=before,edits=deepcopy(edits),changed=request!=before,
                          limitations=["Regenerates entire floorplan; exact positions of unchanged rooms are not locked.",
                                       "Existing DXFs are not edited; downstream drawings require regeneration."])
