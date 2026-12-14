"""Đối chiếu ba lượt khôi phục PID Water cho R2.2."""

import argparse
import csv
import math
import sys
from pathlib import Path

from evaluate_iteration2 import FULL_STEPS, PIN, ROOT, read_json, sha256
from run_hybrid import atomic_json, validate_episode
from summarize_iteration2_baselines import load_run

CASES = (
    "building_train_1/fairbanks_1",
    "building_train_8/fairbanks_8",
    "building_0500/minneapolis_1",
)
PID = "pid_water"
P2 = ROOT / "reports/baselines/baseline-reference-30x8640-v1-summary/episode_results.csv"
P5 = ROOT / "reports/research_iteration_2/r1_1/coverage.json"


def reconcile(run):
    manifest, records = load_run(run, CASES, {PID})
    if manifest["starter_kit_commit"] != PIN:
        raise ValueError("Commit starter kit sai trong manifest.")
    with P2.open(encoding="utf-8-sig", newline="") as stream:
        historical = {
            row["scenario_key"]: float(row["total_reward"])
            for row in csv.DictReader(stream)
            if row["policy"] == PID and int(row["total_steps"]) == FULL_STEPS
        }
    p5 = {
        row["scenario"]: row["score"]
        for row in read_json(P5)
        if row["policy"] == "hybrid_p5_selected" and row["coverage"] == "trace"
    }
    episodes = []
    for case in CASES:
        row = records[PID, case]
        folder = run / row["output_dir"]
        summary, errors = validate_episode(folder, PID, FULL_STEPS)
        if errors or summary is None or summary["total_reward"] != row["total_reward"]:
            raise ValueError(f"Trace hoặc reward không khớp tại {case}: {errors}")
        for name, digest in row["artifact_sha256"].items():
            if sha256(folder / name) != digest:
                raise ValueError(f"SHA-256 thay đổi tại {folder / name}.")
        reward = row["total_reward"]
        score = abs(reward / FULL_STEPS)
        prior = historical.get(case)
        episodes.append({
            "scenario": case, "steps": FULL_STEPS, "reward": reward, "score": score,
            "historic_reward": prior, "reward_delta_vs_p2": None if prior is None else reward - prior,
            "p5_score": p5[case], "score_delta_vs_p5": score - p5[case],
            "wall_seconds": row["wall_seconds"], "artifact_sha256": row["artifact_sha256"],
            "output_dir": str(folder),
        })
    reproduced = all(
        math.isclose(row["reward_delta_vs_p2"], 0, abs_tol=1e-5)
        for row in episodes if row["historic_reward"] is not None
    )
    return {
        "task": "R2.2", "decision": "PASS" if reproduced else "REVIEW",
        "full_trace_count": len(episodes), "episodes": episodes,
        "source_sha256": {str(p): sha256(p) for p in (run / "manifest.json", run / "results.json", P2, P5)},
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = reconcile(args.run)
    atomic_json(args.output, result)
    print(f"R2.2 {result['decision']}, đã kiểm {result['full_trace_count']} lượt.")


if __name__ == "__main__":
    main()
