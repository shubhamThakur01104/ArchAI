"""Central orchestration for independent planning assessments.

No construction approval is issued. Module adapters explicitly translate
domain results into the common contract; unknown evidence is never a pass.
"""
from dataclasses import dataclass
from typing import Callable
from copy import deepcopy

@dataclass(frozen=True)
class PlanningModule:
    name: str
    evaluate: Callable
    mandatory: bool = True
    dependencies: tuple = ()

class PlanningCoordinator:
    def __init__(self, modules, *, required_modules=()):
        self.modules={}
        for m in modules:
            if not isinstance(m,PlanningModule) or not m.name or m.name in self.modules:
                raise ValueError("Invalid or duplicate module")
            self.modules[m.name]=m
        self.required_modules=frozenset(required_modules)
        if self.required_modules-set(self.modules):
            raise ValueError("Required module missing")
        if any(not self.modules[n].mandatory for n in self.required_modules):
            raise ValueError("Required module cannot be advisory")
        self.order=self._order()

    def _order(self):
        pending=set(self.modules); ordered=[]
        while pending:
            ready=sorted(n for n in pending if set(self.modules[n].dependencies)<=set(ordered))
            if not ready: raise ValueError("Missing dependency or dependency cycle")
            ordered.extend(ready); pending.difference_update(ready)
        return ordered

    def evaluate(self, project):
        results={}; blockers=[]; advisories=[]
        for name in self.order:
            m=self.modules[name]
            unavailable=[d for d in m.dependencies if results[d]["status"]!="pass"]
            if unavailable:
                result=dict(status="unknown",issues=["Unresolved dependencies: "+", ".join(unavailable)])
            else:
                try:
                    result=m.evaluate(deepcopy(project),deepcopy(results))
                    if not isinstance(result,dict) or result.get("status") not in ("pass","fail","unknown"):
                        raise ValueError("Invalid module result contract")
                    issues=result.get("issues",[])
                    if not isinstance(issues,list) or any(not isinstance(i,str) for i in issues):
                        raise ValueError("Invalid issue list")
                    result=deepcopy(result)
                except Exception as exc:
                    result=dict(status="unknown",issues=["Module evaluation error: "+type(exc).__name__],reason="evaluation_error",error_type=type(exc).__name__)
            result["mandatory"]=m.mandatory
            results[name]=result
            if result["status"]!="pass":
                (blockers if m.mandatory else advisories).append(dict(module=name,status=result["status"],issues=result.get("issues",[])))
        return dict(status="review_required" if blockers or not self.required_modules else "screening_passed",
                    modules=results,blockers=blockers,advisories=advisories,
                    required_modules=sorted(self.required_modules),
                    construction_approval=False,structural_safety_verified=False)
