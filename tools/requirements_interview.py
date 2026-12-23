"""Session-local requirements interview and explicit approval gate."""
from copy import deepcopy
from uuid import uuid4
from tools.validation import validate_dimension

QUESTIONS = {
    "plot_width": "What is the plot width in feet?",
    "plot_length": "What is the plot length in feet?",
    "entrance_boundary": "Which side faces the road: north, south, east or west?",
    "rooms": "Which rooms do you need, with clear dimensions in feet? I can propose sizes for your approval.",
    "entrance_room_id": "Which room should receive the main entrance?",
    "setbacks": "What north, south, east and west setbacks apply? Confirm zero only for a conceptual no-setback design.",
}
OPTIONAL = {"required_adjacencies", "forbidden_adjacencies", "opening_width_ft", "conceptual_design_mode"}
CONTEXT = {"configuration", "family_members", "occupants", "floors", "parking", "kitchen_style", "accessibility", "vastu", "ventilation", "budget", "future_expansion", "family", "room_priorities", "site_exposure", "site_program"}

def requirements_tool_spec():
    """Expose the same field allowlists used by the interview."""
    request = {key: {} for key in sorted(set(QUESTIONS) | OPTIONAL)}
    request.update(plot_width={"type":"number"}, plot_length={"type":"number"},
                   entrance_boundary={"type":"string","enum":["north","south","east","west"]},
                   rooms={"type":"array","items":{"type":"object"}},
                   entrance_room_id={"type":"string"}, setbacks={"type":"object"})
    context = {key: {} for key in sorted(CONTEXT)}
    context.update(configuration={"type":"string"}, family_members={"type":"integer"},
                   family={"type":"object"}, budget={"type":"object","properties":{
                       "limit_inr":{"type":"number"}, "rate_per_sqft_inr":{"type":"number"},
                       "extras_inr":{"type":"number"}, "contingency_fraction":{"type":"number"},
                       "gross_area_sqft":{"type":"number"}}, "additionalProperties":False})
    context.pop("budget", None)  # Legacy saved context remains readable.
    return {"type":"function","function":{"name":"update_requirements",
        "description":"Save newly supplied client facts before asking more questions. Plot dimensions and road direction belong in request; family, configuration, parking belong in context. Preserve exact quantities. Budget is legacy metadata only; do not request it. Unresolved is the complete outstanding list; omit it to preserve prior entries.",
        "parameters":{"type":"object","additionalProperties":False,"properties":{
            "request":{"type":"object","properties":request,"additionalProperties":False},
            "context":{"type":"object","properties":context,"additionalProperties":False},
            "unresolved":{"type":"array","items":{"type":"string"}},"reset":{"type":"boolean"}}}}}


class RequirementsInterview:
    def __init__(self):
        self.reset()

    def reset(self):
        self.request = {}
        self.context = {}
        self.unresolved = []
        self.token = None
        self.approved = False

    def update(self, request=None, context=None, unresolved=None, reset=False):
        if request is not None and not isinstance(request,dict) or context is not None and not isinstance(context,dict):
            raise ValueError("request and context must be objects")
        request = deepcopy(request or {})
        context = deepcopy(context or {})
        unknown_request = set(request)-set(QUESTIONS)-OPTIONAL
        unknown_context = set(context)-CONTEXT
        if unknown_request or unknown_context:
            raise ValueError(f"Unknown requirements fields: request={sorted(unknown_request)}, context={sorted(unknown_context)}. Use the advertised tool schema.")
        if unresolved is not None and (not isinstance(unresolved,list) or not all(isinstance(x,str) and x.strip() for x in unresolved)):
            raise ValueError("Unresolved requirements must be nonempty descriptions")
        if reset:
            self.reset()
        if not (request or context or unresolved is not None or reset):
            return self.status()
        for key in ("family","budget","room_priorities"):
            if isinstance(context.get(key),dict) and isinstance(self.context.get(key),dict):
                context[key] = {**self.context[key], **context[key]}
        self.request.update(request)
        self.context.update(context)
        if unresolved is not None:
            self.unresolved = list(unresolved)
        self.token = None
        self.approved = False
        return self.status()

    def status(self):
        r=self.request
        questions=[q for k,q in QUESTIONS.items() if k not in r or r[k] is None]
        errors=[]
        for k in ("plot_width","plot_length"):
            if r.get(k) is not None:
                try: validate_dimension(k,r[k])
                except ValueError as exc: errors.append(str(exc))
        if r.get("entrance_boundary") not in (None,"north","south","east","west"):
            errors.append("Choose a cardinal entrance direction")
        rooms=r.get("rooms") or []
        ids=set()
        if not isinstance(rooms,list) or not rooms:
            questions.append("Provide a nonempty room schedule.")
            rooms=[]
        for room in rooms:
            if not isinstance(room,dict):
                errors.append("Each room must be an object"); continue
            rid=room.get("id")
            if not isinstance(rid,str) or not rid.strip() or rid in ids:
                errors.append("Room IDs must be unique nonempty strings"); continue
            ids.add(rid)
            if not isinstance(room.get("type"),str) or not room["type"].strip():
                errors.append(f"{rid}: missing room type")
            for k in ("width","length"):
                if room.get(k) is None:
                    questions.append(f"What is the {k} of {rid} in feet?")
                else:
                    try: validate_dimension(f"{rid}.{k}",room[k])
                    except ValueError as exc: errors.append(str(exc))
            if any(t in str(room.get("type","")).lower() for t in ("bath","toilet")):
                if room.get("bathroom_role") not in ("attached","common"):
                    questions.append(f"Is {rid} attached to a bedroom or shared?")
                elif room["bathroom_role"]=="attached" and not (room.get("assigned_to") or room.get("attached_to_id")):
                    questions.append(f"Which bedroom owns {rid}?")
        for room in rooms:
            if isinstance(room,dict) and room.get("bathroom_role")=="attached":
                owner=room.get("assigned_to") or room.get("attached_to_id")
                if owner and owner not in ids: errors.append("Unknown attached bathroom owner")
        if r.get("entrance_room_id") and r["entrance_room_id"] not in ids:
            errors.append("Entrance room must exist in room schedule")
        setbacks=r.get("setbacks")
        if setbacks is not None:
            if not isinstance(setbacks,dict) or set(setbacks)!={"north","south","east","west"}:
                errors.append("Specify all four setbacks")
            else:
                from math import isfinite
                if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not isfinite(v) or v<0 for v in setbacks.values()):
                    errors.append("Setbacks must be finite nonnegative feet")
        feasibility=None
        if not (questions or errors):
            from tools.layout_alternatives import assess_feasibility
            try:
                feasibility=assess_feasibility(r)
                errors.extend(feasibility["errors"])
            except (ValueError, TypeError, KeyError) as exc:
                errors.append(str(exc))
        client_planning=None
        try:
            from archai.homeai.client_planning import assess_client_program
            client_planning=assess_client_program([room for room in rooms if isinstance(room,dict)],self.context)
            questions.extend(client_planning['questions'])
            errors.extend(client_planning['conflicts'])
        except (ValueError,TypeError,KeyError) as exc:
            errors.append(str(exc))
        ready=not (questions or errors or self.unresolved)
        if ready and self.token is None:
            self.token=uuid4().hex[:8]
        return dict(success=True,ready=ready,approved=self.approved,request=deepcopy(r),
                    context=deepcopy(self.context),questions=list(dict.fromkeys(questions)),
                    errors=errors,feasibility=feasibility,client_planning=client_planning,unresolved=list(self.unresolved),approval_code=self.token if ready else None)

    def confirm(self, text):
        if self.token and text.strip()==f"approve {self.token}" and self.status()["ready"]:
            self.approved=True
            return True
        return False

    def authorize(self, args):
        if not self.approved or not self.status()["ready"] or args!=self.request:
            return False
        self.approved=False
        self.token=None
        return True
