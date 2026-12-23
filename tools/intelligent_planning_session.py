"""Session-local planning commands and explicit conceptual CAD export."""
import json
from copy import deepcopy
from secrets import token_hex, compare_digest

class IntelligentPlanningSession:
    def __init__(self):
        self.clear()

    def clear(self):
        self.request=None
        self.token=None
        self.report=None
        self.selection=None
        self.phase=None

    def command(self, command, *, knowledge_revision):
        action, _, payload=command.strip().partition(" ")
        if action=="clear":
            self.clear()
            return {"status":"cleared"}
        if action=="prepare":
            self.clear()
            request=json.loads(payload)
            required={"rooms","requirements","solver_options","feasibility_inputs","rules"}
            allowed=required|{"jurisdiction","blocked_sides","weights","generation_options","reference_selections"}
            if not isinstance(request,dict) or not required<=request.keys() or request.keys()-allowed:
                raise ValueError("Provide explicit rooms, requirements, solver_options, feasibility_inputs and rules; unsupported fields rejected")
            if "reference_selections" in request:
                from archai.homeai.reference_rule_adapter import prepare_reference_rules
                if not isinstance(request["rules"], list):
                    raise ValueError("Rules must be a list")
                proposed=prepare_reference_rules(request.pop("reference_selections"), request["rooms"], jurisdiction=request.get("jurisdiction"))
                request["rules"]=request["rules"]+proposed
                if len({r["id"] for r in request["rules"]})!=len(request["rules"]):
                    raise ValueError("Duplicate rule IDs")
            # Snapshot is reviewed by the human, not constructed by the solver.
            json.dumps(request,allow_nan=False)
            self.request=deepcopy(request)
            self.revision=knowledge_revision
            self.token=token_hex(8)
            self.phase="run"
            return {"status":"awaiting_review","request":deepcopy(request),
                    "next_command":"/planning run "+self.token,
                    "notice":"Conceptual only. Confirm all inputs and applicable rules; no CAD export."}
        if self.request is None or self.revision!=knowledge_revision:
            self.clear()
            return {"status":"prepare_required"}
        if action=="run":
            if self.phase!="run" or self.token is None or not compare_digest(payload,self.token):
                return {"status":"approval_required"}
            self.token=None
            self.report=None
            self.selection=None
            from archai.homeai.intelligent_planning_pipeline import plan_candidates
            self.report=plan_candidates(**deepcopy(self.request))
            optimization=self.report.get("optimization") or {}
            ranking=optimization.get("ranking") or {}
            eligible=[{"id":c["id"],"score":c["score"],"rooms":c["candidate"]["rooms"],
                       "openings":c["candidate"]["openings"]}
                      for c in ranking.get("eligible",[]) if c["score"] is not None]
            self.token=token_hex(8) if eligible else None
            self.phase="select" if eligible else None
            return {"status":self.report["status"],"feasibility":self.report["feasibility"],
                    "compiled":self.report["compiled"],"eligible":eligible,
                    "rejected":ranking.get("rejected",[]),
                    "validation":[{"id":c["id"],"issues":c["issues"],"quality":c.get("quality")} for c in self.report["validation"]],
                    "attempts":(self.report.get("generation") or {}).get("attempts",[]),
                    "recommended_id":optimization.get("recommended_id"),
                    "selection_command":"/planning select CANDIDATE_ID "+self.token if self.token else None,
                    "construction_approval":False}
        if action=="select":
            cid, _, code=payload.partition(" ")
            if self.phase!="select" or self.report is None or self.token is None or not compare_digest(code,self.token):
                return {"status":"approval_required"}
            from archai.homeai.candidate_selection import select_candidate
            self.selection=select_candidate(self.report["optimization"]["ranking"],cid,client_approved=True)
            self.token=token_hex(8)
            self.phase="export"
            return {"status":"conceptual_selection_saved","candidate_id":cid,"construction_approval":False,"cad_exported":False,"next_command":"/planning export "+self.token}
        if action=="export":
            if self.phase!="export" or self.selection is None or self.token is None or not compare_digest(payload,self.token):
                return {"status":"approval_required"}
            self.token=None
            self.phase=None
            from tools.approved_candidate_export import export_selected_candidate
            return export_selected_candidate(self.selection,self.request)
        return {"status":"unknown_command"}
