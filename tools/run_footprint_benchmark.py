"""Repeat the frozen Phase A footprint cases without changing solver objectives."""
import argparse
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = ("760_2bhk", "standard_2bhk", "standard_1bhk", "standard_3bhk")
METRICS = ("rooms_to_bbox_pct", "enclosed_void_sqft", "footprint_corners", "total_seconds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", "-n", type=int, default=5)
    parser.add_argument("--workers", choices=("1", "default"), default="default")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    if args.workers == "1":
        os.environ["CP_SOLVER_WORKERS"] = "1"
    else:
        os.environ.pop("CP_SOLVER_WORKERS", None)
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from tools.floorplan_generator import generate_floorplan

    print(f"Workers={args.workers}; runs per case={args.runs}", flush=True)
    summaries = []
    failed = False
    for case in CASES:
        path = ROOT / "tests" / "benchmarks" / (case + ".json")
        samples, coordinates = [], []
        for run in range(1, args.runs + 1):
            print(f"RUN {case} {run}/{args.runs}", flush=True)
            try:
                inputs = json.loads(path.read_text(encoding="utf-8"))
                start = time.perf_counter()
                result = generate_floorplan(**inputs)
                elapsed = time.perf_counter() - start
                if not result.get("success"):
                    raise RuntimeError(str(result.get("error") or result.get("status")))
                report_path = Path(result["output_files"]["report_path"])
                report = json.loads(report_path.read_text(encoding="utf-8"))
                composition = report["spatial_composition"]
                sample = {key: float(composition[key]) for key in METRICS[:-1]}
                sample["total_seconds"] = elapsed
                signature = tuple(sorted(
                    (r["id"], r["x"], r["z"], r["width"], r["length"])
                    for r in result["rooms"]
                ))
                if not signature:
                    raise ValueError("Empty room coordinate set")
                samples.append(sample)
                coordinates.append(signature)
                print(json.dumps({"case": case, "run": run, **sample,
                                  "report": str(report_path),
                                  "coordinates": signature}), flush=True)
            except Exception as exc:
                failed = True
                print(f"FAILED {case} run {run}: {type(exc).__name__}: {exc}", flush=True)
        identical = ("YES" if len(set(coordinates)) == 1 else "NO") if len(samples) == args.runs else "INCOMPLETE"
        summaries.append((case, samples, identical))

    print("\nAll metric cells: median / min / max")
    print("| Case | Successful | Fill (%) | Void (ft2) | Corners | Total (s) | Identical coordinates |")
    print("|---|---|---|---|---|---|---|")
    for case, samples, identical in summaries:
        cells = []
        for key in METRICS:
            values = [s[key] for s in samples]
            cells.append(" / ".join(f"{v:.3f}" for v in
                         (statistics.median(values), min(values), max(values))) if values else "N/A")
        print("| " + " | ".join([case, f"{len(samples)}/{args.runs}", *cells, identical]) + " |")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
