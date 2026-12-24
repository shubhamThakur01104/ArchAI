"""Run the fixed residential benchmark directly, without an AI agent."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    os.chdir(ROOT)
    from tools.floorplan_generator import generate_floorplan
    brief = dict(
        plot_width=30, plot_length=40,
        rooms=[
            dict(id="living", type="living_room", width=14, length=12),
            dict(id="master", type="master_bedroom", width=12, length=12),
            dict(id="second", type="bedroom", width=11, length=10),
            dict(id="kitchen", type="kitchen", width=8, length=9),
            dict(id="dining", type="dining_room", width=8, length=8),
            dict(id="bathroom", type="bathroom", width=6, length=8, bathroom_role="common"),
        ],
        required_adjacencies=[],
        forbidden_adjacencies=[dict(source="kitchen", target="bathroom")],
        entrance_room_id="living", entrance_boundary="south",
        conceptual_design_mode=True,
        setbacks=dict(north=0, south=0, east=0, west=0),
        vastu_mode="off",
    )
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
    print(f"Commit: {commit}\n30 x 40 ft south-facing benchmark; running once...", flush=True)
    start = time.perf_counter()
    result = generate_floorplan(**brief)
    elapsed = time.perf_counter() - start
    report = dict(commit=commit, working_tree_status=dirty, python=sys.version,
                  parameters=brief, elapsed_seconds=elapsed, result=result)
    directory = ROOT / "output" / "manual_benchmarks"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{stamp}_{commit[:7]}.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps(dict(status=result.get("status"), success=result.get("success"),
                          elapsed_seconds=elapsed, error=result.get("error"),
                          dxf_path=(result.get("output_files") or {}).get("dxf_path"),
                          validation=result.get("validation")), indent=2, default=str))
    print(f"Full report: {path}", flush=True)
    return 0 if result.get("success") else 1

if __name__ == "__main__":
    raise SystemExit(main())
