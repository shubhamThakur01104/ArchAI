"""Bounded regeneration with immutable approved requirements."""
from copy import deepcopy
import json
from pathlib import Path
from tools.layout_alternatives import assess_feasibility, _signature
from tools.floorplan_generator import generate_floorplan

def _diagnose(result):
    if not result.get("success") or not (result.get("validation") or {}).get("overall_valid") or not (result.get("adjacency_validation") or {}).get("passed"):
        return None, [result.get("error") or "Geometry or access validation failed"]
    report=json.loads(Path(result["output_files"]["report_path"]).read_text(encoding="utf-8"))
    if not report["dxf_check"]["valid"]:
        return None, ["DXF verification failed"]
    metrics=dict(missing_windows=len(report["missing_windows"]), collisions=len(report["collisions"]),
                 unplaced_furniture=len(report["furniture"]["unplaced"]), review=int(bool(report["requires_review"])))
    issues=list(report["quality"]["issues"])
    issues.extend(str(x) for x in report["missing_windows"])
    return metrics, issues

def correct_design(request):
    """Generate baseline and at most two alternative orders; never overwrite outputs."""
    request=deepcopy(request)
    preflight=assess_feasibility(request)
    if preflight["errors"]:
        return dict(success=False,status="requirements_revision_needed",feasibility=preflight,attempts=[])
    rooms=request["rooms"]
    orders=[rooms,list(reversed(rooms)),sorted(rooms,key=lambda r:(-r["width"]*r["length"],r["id"]))]
    seen=set(); attempts=[]; best=None; baseline=None
    for order in orders:
        key=tuple(r["id"] for r in order)
        if key in seen: continue
        seen.add(key)
        args=deepcopy(request); args["rooms"]=deepcopy(order)
        result=generate_floorplan(**args)
        try:
            metrics,issues=_diagnose(result)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            metrics,issues=None,[f"Cannot verify drawing diagnostics: {exc}"]
        attempt=dict(status=result.get("status"),metrics=metrics,issues=issues,output_files=result.get("output_files",{}))
        attempts.append(attempt)
        if metrics is None: continue
        candidate=dict(result=result,metrics=metrics,issues=issues)
        if len(attempts)==1: baseline=candidate
        if best is None or (all(metrics[k]<=best["metrics"][k] for k in metrics) and any(metrics[k]<best["metrics"][k] for k in metrics)):
            best=candidate
        if not any(metrics.values()): break
    if best is None:
        status="no_valid_candidate"
    elif not any(best["metrics"].values()):
        status="diagnostics_clear"
    elif baseline is not None and best is not baseline:
        status="improved_requires_review"
    else:
        status="unresolved_requires_review"
    return dict(success=best is not None,status=status,baseline=baseline,recommended=best,attempts=attempts,
                requires_review=best is None or bool(any(best["metrics"].values())),
                limitations=["Regenerates from approved requirements, not an existing edited DXF.",
                             "At most three room-order attempts; no guaranteed diversity or defect-specific geometry repair.",
                             "No candidate accepted if a tracked defect count increases relative to the current best.",
                             "Clear diagnostics do not certify architectural compliance or visual quality."])
