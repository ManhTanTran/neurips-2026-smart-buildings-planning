"""Điều phối kiểm định residual bằng controller đã khóa tại R2.6."""

import argparse
import csv
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "research/controllers"))

from continue_iteration2_rule_studies import initial_lock
from continue_iteration2_r2 import GENERATED, REPORTS, RUNS
from evaluate_iteration2 import read_json, run_lock, sha256
from r5_cold_cohort import freeze_cold_cohorts
from run_hybrid import atomic_json

CONFIG = ROOT / "configs/research_iteration_2/r7-ppo-pilot.yaml"
FINAL_GATE = REPORTS / "r7_4/final_gate.json"


def command(script, *args):
    subprocess.run([sys.executable, str(HERE / script), *map(str, args)], cwd=ROOT, check=True)


def select_zero_cases(rows, temperature_by_strip):
    ordered = sorted(rows, key=lambda row: (row["zones"], row["ahus"], row["scenario"]))
    small = (ordered[0]["zones"], ordered[0]["ahus"])
    large = (ordered[-1]["zones"], ordered[-1]["ahus"])
    if small == large:
        raise ValueError("Cần ít nhất hai topology từ đối chứng R2.5.")
    def select(shape, prefer_warm):
        return min(
            (row for row in ordered if (row["zones"], row["ahus"]) == shape),
            key=lambda row: (
                (-1 if prefer_warm else 1) * temperature_by_strip[row["scenario"].split("/")[1]], row["scenario"],
            ),
        )
    return [select(small, True), select(large, False)]


def audited_zero_inputs(lock_path, baseline_run):
    locked = read_json(lock_path)
    saved = baseline_run / "results.json"
    candidates = []
    for row in read_json(saved)["episodes"]:
        if row["policy_id"] != locked["policy_id"] or row["status"] != "validated":
            continue
        folder = baseline_run / row["output_dir"]
        summary, trace = folder / "summary.json", folder / "timeseries.csv"
        for path in (summary, trace):
            if sha256(path) != row["artifact_sha256"][path.name]:
                raise ValueError(f"Trace đối chứng R7.1 đã thay đổi: {path}")
        with trace.open(encoding="utf-8", newline="") as stream:
            zone_count = sum(bool(re.fullmatch(r"zone_\d+_temp", name)) for name in next(csv.reader(stream)))
        ahus = read_json(summary)["num_ahus"]
        if zone_count < 1 or ahus < 1:
            raise ValueError(f"Không đọc được topology đối chứng: {folder}")
        candidates.append({"scenario": row["scenario"], "zones": zone_count, "ahus": ahus,
                           "trace_sha256": row["artifact_sha256"][trace.name]})
    strips = freeze_cold_cohorts()["groups"]["D3"]["all_strips"]
    cases = select_zero_cases(candidates, {name: row["outdoor_mean_c"] for name, row in strips.items()})
    return {
        "task": "R7.1", "locked_base_sha256": sha256(lock_path), "policy_id": locked["policy_id"],
        "comparison_manifest_sha256": locked["manifest_sha256"], "comparison_results_sha256": sha256(saved),
        "cases": cases,
    }


def zero_check(lock_path):
    comparison = RUNS / "r2-d3-baseline-matrix"
    result_dir = RUNS / "r7-zero-residual"
    plan = audited_zero_inputs(lock_path, comparison)
    output = REPORTS / "r7_1/case_plan.json"
    if output.exists() and read_json(output) != plan:
        raise ValueError("Kịch bản zero residual đã khóa khác đầu vào lần này.")
    if not output.exists():
        atomic_json(output, plan)
    command("validate_residual_wrapper.py", "--locked-base", lock_path, "--comparison-run", comparison,
            "--scenarios", *(x["scenario"] for x in plan["cases"]), "--output", result_dir)
    path = result_dir / "results.json"
    atomic_json(REPORTS / "r7_1/results.json", read_json(path))
    return path


def record_final_gate(result):
    if FINAL_GATE.exists() and read_json(FINAL_GATE) != result:
        raise ValueError("Gate R7 đã có kết luận khác.")
    if not FINAL_GATE.exists():
        atomic_json(FINAL_GATE, result)
    gate = result["gate"]
    summary = ["# R7 — Kết luận pilot PPO", "", f"**{gate['status']}** tại gate `{gate['group']}`.", ""]
    if gate["group"] == "zero_residual":
        summary.extend([f"PPO dừng trước huấn luyện. Ca `{result['failed_scenario']}`: {result['reason']}", ""])
    else:
        summary.extend(["| Seed | Mean | Mean controller nền | P90 | Worst |", "|---|---:|---:|---:|---:|"])
        for name, score in gate["seed_comparisons"].items():
            item = score["candidate"]
            summary.append(f"| `{name}` | {item['mean']:.5f} | {score['reference']['mean']:.5f} | {item['p90']:.5f} | {item['worst']:.5f} |")
        summary.extend(["", "Pilot dùng ba seed và 100.000 transition. Kết quả theo cặp và từng thành phần reward ở [gate](final_gate.json).", ""])
    FINAL_GATE.with_name("benchmark.md").write_text("\n".join(summary), encoding="utf-8")
    print(f"Kết luận R7 tại {result['gate']['group']}: {result['gate']['status']}.", flush=True)


def evaluate_pilot(group, lock, training, prior=None):
    destination = RUNS / f"r7-pilot-{group.lower()}"
    needs_prior = [] if prior is None else ["--d3-results", prior]
    command(
        "evaluate_residual.py", "--group", group, "--config", CONFIG, "--training-manifest", training,
        "--locked-base", lock, "--scenario-root", GENERATED / "scenarios",
        "--scenario-receipt", GENERATED / f"scenario_receipt_{group.lower()}_pairs.json",
        "--output", destination, *needs_prior,
    )
    path = destination / "results.json"
    result = read_json(path)
    atomic_json(REPORTS / ("r7_3/d3_results.json" if group == "D3" else "r7_4/d4_results.json"), result)
    return path, result


def run_pilot(lock, zero):
    receipt = read_json(zero)
    if receipt["status"] == "STOP":
        record_final_gate(receipt)
        return
    if receipt["status"] != "PASS":
        raise ValueError("R7.1 chưa có gate cuối.")
    subprocess.run([
        sys.executable, "-m", "pytest", str(HERE / "test_residual_policy.py"), str(HERE / "test_residual_env.py"),
        str(HERE / "test_ppo_numpy.py"), "-q", "--disable-warnings",
    ], cwd=ROOT, check=True)
    destination = RUNS / "r7-pilot-training"
    command(
        "train_residual_ppo.py", "--config", CONFIG, "--locked-base", lock, "--zero-check", zero,
        "--scenario-root", GENERATED / "scenarios", "--scenario-receipt", GENERATED / "scenario_receipt_d2_pairs.json",
        "--output", destination, "--max-transitions", 100_000,
    )
    training = destination / "training_results.json"
    d3_path, result = evaluate_pilot("D3", lock, training)
    if result["gate"]["status"] == "PASS":
        _, result = evaluate_pilot("D4", lock, training, d3_path)
    record_final_gate(result)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zero-only", action="store_true")
    args = parser.parse_args()
    with run_lock(RUNS / "r7-continuation.lock"):
        lock, _ = initial_lock()
        path = zero_check(lock)
        print(f"Kết luận R7.1: {read_json(path)['status']}.", flush=True)
        if not args.zero_only:
            run_pilot(lock, path)


if __name__ == "__main__":
    main()
