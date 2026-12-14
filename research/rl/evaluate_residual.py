"""Chấm pilot PPO theo cặp trên các subset D3/D4 đã khóa."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import time

import numpy as np
import yaml
from smart_buildings import evaluate
from smart_buildings.smart_control.utils.scenario_generator import SimulationTracker

from residual_env import ResidualPolicy
from residual_policy import ResidualActor, SharedResidualNetwork
from train_residual_ppo import allocate_budget, verify_config
from validate_residual_wrapper import STARTER, factory_for

from evaluate_iteration2 import FULL_STEPS, SPLIT, check_runtime, read_json, run_lock, sha256
from run_hybrid import atomic_json, validate_episode
from structural_policy_gate import compare

BASE = "base_zero"


def pilot_gate(per_policy, protocol, group, selected_d3=None):
    seed_ids = sorted(set(per_policy) - {BASE})
    if len(seed_ids) != 3 or BASE not in per_policy:
        raise ValueError("Gate pilot cần ba seed và một controller nền.")
    details = {
        seed: compare(per_policy[seed], per_policy[BASE], protocol, group=group)
        for seed in seed_ids
    }
    consistent = all(
        result["candidate"]["mean"] < result["reference"]["mean"]
        and result["gates"]["p90"] and result["gates"]["worst"]
        for result in details.values()
    )
    if group == "D3":
        best = min(seed_ids, key=lambda seed: (details[seed]["candidate"]["mean"], seed))
    elif group == "D4" and selected_d3 in seed_ids:
        best = selected_d3
    else:
        raise ValueError("Chỉ đánh giá D4 trên seed đã chọn từ gate D3.")
    passed = consistent and details[best]["pass"]
    return {
        "status": "PASS" if passed else "STOP", "group": group,
        "selected_seed_policy": best if passed else None,
        "every_seed_improves_and_respects_tails": consistent, "seed_comparisons": details,
    }


def evaluate_one(directory, scenario, config_path, lock, weights, identity):
    directory.mkdir(parents=True, exist_ok=True)
    status_path = directory / "status.json"
    policy = "pilot"
    output = directory / policy
    if status_path.exists():
        row = read_json(status_path)
        errors = validate_episode(output, policy, FULL_STEPS)[1]
        if row["identity"] != identity or errors or any(sha256(output / n) != h for n, h in row["artifacts"].items()):
            raise ValueError(f"Kết quả cũ không còn khớp: {directory}")
        return row
    started = time.perf_counter()
    env = None
    cwd = Path.cwd()
    try:
        os.chdir(STARTER)
        env = evaluate.load_hybrid_environment(config_path)
        env.metrics_path = None
        env._metrics_path = None
        env._occupancy_normalization_constant = 125.0
        meta = evaluate.create_building_meta_data(env, config_path.parent)
        spec = env.action_spec()
        model = None if weights is None else SharedResidualNetwork.load(weights)
        base = factory_for(lock["policy_id"], lock["policy"], meta, spec)()
        actor = None if model is None else ResidualActor(meta, model)
        wrapped = ResidualPolicy(base, spec, actor=actor, limit=.10 if model is None else model.limit)
        tracker = SimulationTracker(env, 280, 310, capture_snapshots=False)
        measured = evaluate.run_policy(env, tracker, wrapped, FULL_STEPS)
        if measured["num_steps"] != FULL_STEPS:
            raise ValueError("Lượt đánh giá pilot chưa đủ 8.640 bước.")
        evaluate.save_data(tracker, directory, policy)
    finally:
        if env is not None:
            env.close()
        os.chdir(cwd)
    summary, errors = validate_episode(output, policy, FULL_STEPS)
    if errors or summary is None:
        raise ValueError(f"Artifact rollout không hợp lệ: {errors}")
    result = {
        "identity": identity, "scenario": scenario, "steps": FULL_STEPS,
        "score": abs(float(summary["total_reward"])) / FULL_STEPS,
        "mean_reward_components": {
            key: value / FULL_STEPS for key, value in summary.items() if key.startswith("total_normalized_")
        },
        "wall_seconds": time.perf_counter() - started,
        "artifacts": {name: sha256(output / name) for name in (
            "summary.json", "timeseries.csv", "reward_components.csv", "ahu_log.csv"
        )},
    }
    atomic_json(status_path, result)
    return result


def read_pilot_baselines(args):
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    expected = allocate_budget(cfg["max_transitions"], cfg["seeds"])
    training = read_json(args.training_manifest)
    lock = read_json(args.locked_base)
    sources = training["identity"]
    if (
        sources["split_sha256"] != sha256(SPLIT)
        or sources["config_sha256"] != sha256(args.config)
        or sources["locked_base_sha256"] != sha256(args.locked_base)
        or training["transitions"] != cfg["max_transitions"]
        or {row["seed"]: row["transitions"] for row in training["seeds"]} != expected
        or len(training["seeds"]) != 3
    ):
        raise ValueError("Checkpoint phải đến từ đúng pilot ba seed và base đã khóa.")
    for name, checksum in sources["source_sha256"].items():
        if Path(name).name != name or sha256(Path(__file__).with_name(name)) != checksum:
            raise ValueError(f"Source PPO đã đổi từ lúc train: {name}")
    weights = {BASE: None}
    for row in training["seeds"]:
        model = Path(row["weights"])
        if sha256(model) != row["weight_sha256"]:
            raise ValueError(f"Checksum checkpoint không khớp: {model}")
        weights[f"seed_{row['seed']}"] = model
    return lock, weights


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=("D3", "D4"), required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--training-manifest", type=Path, required=True)
    parser.add_argument("--locked-base", type=Path, required=True)
    parser.add_argument("--scenario-root", type=Path, required=True)
    parser.add_argument("--scenario-receipt", type=Path, required=True)
    parser.add_argument("--d3-results", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    check_runtime()
    lock, models = read_pilot_baselines(args)
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    split_hash = sha256(SPLIT)
    if split_hash != SPLIT.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Checksum split đã đổi.")
    receipt = read_json(args.scenario_receipt)
    pairs = split["splits"][args.group]["r7_subset"]
    expected_count = 2 if args.group == "D3" else 3
    if receipt["split_sha256"] != split_hash or receipt["group"] != args.group or (
        len(set(pairs)) != expected_count or not set(pairs) <= set(receipt["scenarios"])
    ):
        raise ValueError("Receipt kịch bản không khớp subset pilot đã khóa.")
    prior = None
    common_identity = {
        "training_manifest_sha256": sha256(args.training_manifest), "split_sha256": split_hash,
        "locked_base_sha256": sha256(args.locked_base), "receipt_sha256": sha256(args.scenario_receipt),
        "evaluator_sha256": sha256(Path(__file__)),
    }
    if args.group == "D4":
        if args.d3_results is None:
            parser.error("D4 cần kết quả gate D3.")
        prior = read_json(args.d3_results)
        if prior["common_identity"]["training_manifest_sha256"] != common_identity["training_manifest_sha256"] or (
            prior["gate"]["group"] != "D3" or prior["gate"]["status"] != "PASS"
        ):
            raise ValueError("D4 chưa được mở hoặc checkpoint khác kết quả D3.")

    output = args.output.resolve()
    with run_lock(output / "run.lock"):
        rows = {name: {} for name in models}
        for pair in pairs:
            config = verify_config(args.scenario_root.resolve(), receipt, pair)
            for name, model in models.items():
                policy_identity = {
                    **common_identity, "scenario": pair, "policy": name,
                    "weight_sha256": sha256(model) if model is not None else None,
                    "config_sha256": sha256(config),
                }
                rows[name][pair] = evaluate_one(output / name / pair, pair, config, lock, model, policy_identity)
                print(f"{args.group} {name} {pair}: {rows[name][pair]['score']:.6f}", flush=True)
        scoreboard = {name: {pair: row["score"] for pair, row in values.items()} for name, values in rows.items()}
        gate = pilot_gate(
            scoreboard, split["protocol"], args.group,
            None if prior is None else prior["gate"]["selected_seed_policy"],
        )
        atomic_json(output / "results.json", {"common_identity": common_identity, "episodes": rows, "gate": gate})
        print(f"Gate pilot {args.group}: {gate['status']}.", flush=True)


if __name__ == "__main__":
    main()
