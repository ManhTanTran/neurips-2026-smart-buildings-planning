"""Đối chiếu bảng baseline D0 hoặc khóa controller nền sau gate D3."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from analyze_iteration2_failures import schedule_from_config, startup_mask
from evaluate_iteration2 import FULL_STEPS, P5, ROOT, SPLIT, read_json, sha256
from run_hybrid import atomic_json

BASE = "hybrid_p5_selected"
PID = "pid_water"
PI = "reference_zone_pi"
OFF = "zone_pi_offhours"
POLICIES = {BASE, PID, PI, OFF}
COMPONENTS = (
    "total_normalized_productivity_regret", "total_normalized_energy_cost",
    "total_normalized_carbon_emission",
)


def load_run(path, expected_pairs, allowed_policies):
    manifest_path = path / "manifest.json"
    manifest = read_json(manifest_path)
    records = read_json(path / "results.json")["episodes"]
    if set(manifest["policies"]) != allowed_policies or set(manifest["scenarios"]) != set(expected_pairs):
        raise ValueError("Manifest chưa có đúng các controller và cặp đã khóa.")
    if manifest["kind"] != "scored" or manifest["steps"] != FULL_STEPS:
        raise ValueError("Chỉ tổng hợp các lượt chấm đủ 8.640 bước.")
    keyed = {}
    expected_hash = sha256(manifest_path)
    for row in records:
        key = row["policy_id"], row["scenario"]
        if key in keyed or row["steps"] != FULL_STEPS or row["status"] != "validated":
            raise ValueError(f"Lượt trùng hoặc chưa hợp lệ: {key}")
        if row["manifest_sha256"] != expected_hash or not math.isfinite(row["total_reward"]):
            raise ValueError(f"Lượt sai manifest hoặc reward: {key}")
        keyed[key] = row
    if set(keyed) != {(policy, pair) for pair in expected_pairs for policy in allowed_policies}:
        raise ValueError("Thiếu cặp đối chứng hoặc có cặp ngoài manifest.")
    return manifest, keyed


def mean_components(rows):
    result = {key: float(np.mean([float(row[key]) for row in rows]) / FULL_STEPS) for key in COMPONENTS}
    if not all(map(math.isfinite, result.values())):
        raise ValueError("Thành phần reward chứa số không hữu hạn.")
    return result


def historical_d0(expected_pairs):
    p2 = ROOT / "reports/baselines/baseline-reference-30x8640-v1-summary/episode_results.csv"
    p5 = ROOT / "experiments/tuning/hybrid-p5-v1/finalist_results.json"
    with p2.open(encoding="utf-8-sig", newline="") as stream:
        pid_rows = [
            row for row in csv.DictReader(stream)
            if row["policy"] == PID and int(row["total_steps"]) == FULL_STEPS
        ]
    pid = {row["scenario_key"]: abs(float(row["total_reward"]) / FULL_STEPS) for row in pid_rows}
    locked = yaml.safe_load(P5.read_text(encoding="utf-8"))
    finalist, = [x for x in read_json(p5)["finalists"] if x["trial_id"] == locked["selected_trial_id"]]
    hybrid = {
        row["scenario"]: abs(float(row["total_reward"]) / FULL_STEPS)
        for row in finalist["scenario_results"]
        if row["status"] == "validated" and row["steps"] == FULL_STEPS
    }
    if (set(pid) != set(expected_pairs) or set(hybrid) != set(expected_pairs)
            or len(pid_rows) != len(expected_pairs) or len(finalist["scenario_results"]) != len(expected_pairs)):
        raise ValueError("Thiếu kết quả lịch sử trên 30 cặp public.")
    sources = {str(p.relative_to(ROOT)): sha256(p) for p in (p2, p5, P5)}
    summaries = []
    for row in finalist["scenario_results"]:
        path = ROOT / row["output_dir"] / "summary.json"
        summary = read_json(path)
        if summary["total_steps"] != FULL_STEPS or summary["total_reward"] != row["total_reward"]:
            raise ValueError(f"Summary P5 không khớp kết quả lịch sử: {path}")
        sources[str(path.relative_to(ROOT))] = sha256(path)
        summaries.append(summary)
    evidence = {
        BASE: {
            "source": "historical_public", "mean_components_per_step": mean_components(summaries),
            "total_wall_seconds": sum(row["wall_seconds"] for row in finalist["scenario_results"]),
        },
        PID: {
            "source": "historical_public", "mean_components_per_step": mean_components(pid_rows),
            "total_seconds_from_historical_per_step_timing": sum(float(row["seconds_per_step"]) * FULL_STEPS for row in pid_rows),
        },
    }
    return {BASE: hybrid, PID: pid}, sources, evidence


def metrics(scores):
    values = list(scores.values())
    return {
        "mean": float(np.mean(values)), "median": float(np.median(values)),
        "p90": float(np.quantile(values, .9)), "worst": max(values),
    }


def grouped_interval(deltas, seed=2):
    groups = defaultdict(list)
    for pair, delta in deltas.items():
        groups[pair.split("/")[0]].append(delta)
    if len(groups) < 2:
        return None
    rng = np.random.default_rng(seed)
    vectors = list(groups.values())
    samples = [
        float(np.mean([value for idx in row for value in vectors[idx]]))
        for row in rng.integers(0, len(vectors), size=(3000, len(vectors)))
    ]
    return [float(value) for value in np.quantile(samples, [.025, .975])]


def paired(scores, base):
    if set(scores) != set(base):
        raise ValueError("Thiếu cặp để đối chiếu.")
    delta = {pair: scores[pair] - base[pair] for pair in sorted(base)}
    return {
        "deltas": delta, "mean_delta": float(np.mean(list(delta.values()))),
        "building_cluster_bootstrap_95": grouped_interval(delta),
    }


def startup_loss(row, directory, scenario_root, manifest_pair):
    folder = directory / row["output_dir"]
    path = folder / "timeseries.csv"
    if sha256(path) != row["artifact_sha256"]["timeseries.csv"]:
        raise ValueError(f"Trace đã đổi: {path}")
    frame = pd.read_csv(path, usecols=["timestamp", "reward"])
    timestamps = pd.to_datetime(frame["timestamp"], utc=True)
    config = scenario_root / manifest_pair / "config.gin"
    schedule = schedule_from_config(config)
    comfort = np.array([schedule.is_comfort_mode(t) for t in timestamps])
    mask = startup_mask(comfort)
    score = frame["reward"].to_numpy()
    if len(frame) != FULL_STEPS or not math.isclose(float(score.sum()), row["total_reward"], rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError(f"Trace không khớp reward manifest: {path}")
    return float(-score[mask].mean()) if mask.any() else None


def offhours_diagnostics(rows, directory):
    per_scenario = {}
    totals = Counter()
    for pair, row in rows.items():
        path = directory / row["attempt"] / "action_telemetry.json"
        if sha256(path) != row["action_telemetry_sha256"]:
            raise ValueError(f"Telemetry setback không khớp checksum: {pair}")
        telemetry = read_json(path)
        counts = telemetry["rule_counts"]
        if (telemetry["steps"] != row["steps"] or not counts
                or any(type(value) is not int or value < 0 for value in counts.values())
                or sum(counts.values()) != row["steps"]):
            raise ValueError(f"Số bước theo lý do setback không khớp: {pair}")
        per_scenario[pair] = counts
        totals.update(counts)
    steps = sum(totals.values())
    return {"per_scenario": per_scenario, "counts": dict(totals), "total_steps": steps,
            "setback_fraction": totals["setback"] / steps}


def offhours_startup_comparison(startup):
    pi_values, off_values = startup[PI], startup[OFF]
    if set(pi_values) != set(off_values):
        raise ValueError("Thiếu cặp ghép để so startup của hai bản PI.")
    valid = [pair for pair in pi_values if pi_values[pair] is not None and off_values[pair] is not None]
    pi_p90 = float(np.quantile([pi_values[pair] for pair in valid], .9)) if valid else None
    off_p90 = float(np.quantile([off_values[pair] for pair in valid], .9)) if valid else None
    return {"pair_count": len(valid), "p90_pi": pi_p90, "p90_offhours": off_p90,
            "max_relative_regression": .10, "pass": bool(valid) and off_p90 <= 1.10 * pi_p90}


def decide(scores, protocol, startup):
    if set(scores) != POLICIES:
        raise ValueError("Cần đủ bốn controller cho gate D3.")
    all_metrics = {policy: metrics(values) for policy, values in scores.items()}
    base = all_metrics[BASE]
    decisions = {}
    for policy in sorted(POLICIES - {BASE}):
        current = all_metrics[policy]
        gates = {
            "mean": current["mean"] <= base["mean"] * (1 - protocol["primary_min_relative_improvement"]),
            "p90": current["p90"] <= base["p90"] * (1 + protocol["p90_max_relative_regression"]),
            "worst": current["worst"] <= base["worst"] * (1 + protocol["worst_max_relative_regression"]),
        }
        if policy == OFF:
            gates["startup_p90_vs_pi"] = offhours_startup_comparison(startup)["pass"]
        decisions[policy] = gates
    passed = [policy for policy, gates in decisions.items() if all(gates.values())]
    selected = min(passed, key=lambda policy: (all_metrics[policy]["mean"], policy)) if passed else BASE
    return all_metrics, decisions, selected


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=("D0", "D3"), required=True)
    parser.add_argument("--run", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    if sha256(SPLIT) != SPLIT.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Checksum split không khớp.")
    pairs = split["historical_pairs"]["D0"] if args.group == "D0" else split["splits"]["D3"]["r2_subset"]
    startup = {}
    scores, sources, evidence = historical_d0(pairs) if args.group == "D0" else ({}, {}, {})
    if args.group == "D3" and len(args.run) != 1:
        parser.error("D3 cần một manifest chung chứa đủ bốn controller.")
    for path in args.run:
        frozen = read_json(path / "manifest.json")
        allowed = set(frozen["policies"])
        if args.group == "D0" and (len(allowed) != 1 or not allowed <= {PI, OFF} or allowed.intersection(scores)):
            raise ValueError("D0 cần một run cho mỗi biến thể PI.")
        if args.group == "D3" and allowed != POLICIES:
            raise ValueError("Run D3 không chứa đủ bốn controller.")
        manifest, records = load_run(path, pairs, allowed)
        sources[str(path / "manifest.json")] = sha256(path / "manifest.json")
        sources[str(path / "results.json")] = sha256(path / "results.json")
        scenario_root = Path(manifest["scenario_root"])
        for policy in sorted(allowed):
            rows = {pair: records[(policy, pair)] for pair in pairs}
            startup[policy] = {
                pair: startup_loss(row, path, scenario_root, pair) for pair, row in rows.items()
            }
            scores[policy] = {pair: abs(row["total_reward"] / FULL_STEPS) for pair, row in rows.items()}
            evidence[policy] = {
                "config": manifest["policies"][policy],
                "mean_components_per_step": mean_components([row["components"] for row in rows.values()]),
                "total_wall_seconds": sum(row["wall_seconds"] for row in rows.values()),
            }
            if policy == OFF:
                evidence[policy]["setback_diagnostics"] = offhours_diagnostics(rows, path)
    report = {
        "group": args.group, "split_sha256": sha256(SPLIT), "pair_count": len(pairs),
        "input_sha256": sources, "metrics": {p: metrics(v) for p, v in scores.items()},
        "per_scenario": scores, "paired_vs_p5": {p: paired(v, scores[BASE]) for p, v in scores.items() if p != BASE},
        "paired_vs_pid_water": {p: paired(scores[p], scores[PID]) for p in (PI, OFF) if p in scores},
        "evidence": evidence, "startup_per_scenario": startup,
    }
    if {OFF, PI} <= scores.keys():
        report["paired_offhours_vs_pi"] = paired(scores[OFF], scores[PI])
        report["startup_offhours_vs_pi"] = offhours_startup_comparison(startup)
    if args.group == "D3":
        _, report["gates"], report["selected_policy"] = decide(scores, split["protocol"], startup)
        report["selected_source_sha256"] = manifest["source_sha256"]
    atomic_json(args.output, report)
    print(f"Đã tổng hợp {len(scores)} controller trên {len(pairs)} cặp {args.group}.")


if __name__ == "__main__":
    main()
