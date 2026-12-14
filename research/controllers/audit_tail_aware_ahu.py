"""Xác minh R3.3 trên quan sát P6 đã ghi, không bước simulator."""

import argparse
import os
from pathlib import Path
import sys

import numpy as np
import yaml
from smart_buildings import evaluate
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy

from evaluate_iteration2 import FULL_STEPS, P5, ROOT, SCENARIOS, STARTER, check_runtime, read_json, sha256
from run_hybrid import atomic_json
from structural_policy_entrypoint import checked_action
from tail_aware_ahu import METHODS, TailAwareHybridPolicy

TRACES = ROOT / "experiments/model/dynamics-p6-v1/transitions"
CASES = ("building_train_8/denver_6", "building_train_2/denver_8")


def replay(scenario, config):
    trace_path = TRACES / (scenario + ".npz")
    receipt = read_json(trace_path.with_suffix(".json"))
    trace_hash = sha256(trace_path)
    if receipt["scenario"] != scenario or receipt["policy"] != "hybrid_p5_selected" or (
        receipt["steps"] != FULL_STEPS or receipt["dataset_sha256"] != trace_hash
    ):
        raise ValueError(f"Trace P5 không khớp receipt: {scenario}")
    directory = SCENARIOS / scenario
    env = evaluate.load_hybrid_environment(directory / "config.gin")
    try:
        metadata = evaluate.create_building_meta_data(env, directory)
        spec = env.action_spec()
    finally:
        env.close()
    if list(metadata["observation_field_names"]) != receipt["feature_names"]:
        raise ValueError(f"Schema observation đã đổi: {scenario}")

    base = HybridHVACPolicy(metadata, spec, config=config)
    variants = {name: TailAwareHybridPolicy(metadata, spec, config=config, method=name) for name in sorted(METHODS)}
    changes = dict.fromkeys(variants, 0)
    with np.load(trace_path, allow_pickle=False) as data:
        observations, continuous, discrete = data["obs"], data["continuous_action"], data["discrete_action"]
    if len(observations) != FULL_STEPS + 1 or len(continuous) != FULL_STEPS or len(discrete) != FULL_STEPS:
        raise ValueError(f"Trace thiếu bước: {scenario}")
    for step, obs in enumerate(observations[:-1]):
        original = checked_action(base.get_action(obs), spec)
        if not np.array_equal(original["discrete_action"], discrete[step]) or not np.array_equal(
            original["continuous_action"], continuous[step]
        ):
            raise ValueError(f"P5 không tái lập action đã ghi: {scenario}/{step}")
        for name, policy in variants.items():
            action = checked_action(policy.get_action(obs), spec)
            changes[name] += int(any(not np.array_equal(action[key], original[key]) for key in spec))
    if changes["mean"]:
        raise ValueError(f"Aggregator mean mới lệch action P5 tại {scenario}.")
    return {
        "scenario": scenario, "trace_sha256": trace_hash, "steps": FULL_STEPS,
        "zones": receipt["zone_count"], "ahus": receipt["ahu_count"],
        "changed_action_steps": changes,
        "capacity_weighted_fallback_ahu_steps": variants["capacity_weighted"]._ahu_aggregator.weighted_fallback_count,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    check_runtime()
    config = HybridControllerConfig(**yaml.safe_load(P5.read_text(encoding="utf-8"))["controller"])
    output = args.output.resolve()
    cases = []
    original = Path.cwd()
    os.chdir(STARTER)
    try:
        for scenario in CASES:
            cases.append(replay(scenario, config))
            print(f"Đã phát lại {FULL_STEPS:,} bước của {scenario}.", flush=True)
    finally:
        os.chdir(original)
    atomic_json(output, {
        "task": "R3.3", "mode": "offline_action_replay", "status": "PASS",
        "p5_yaml_sha256": sha256(P5), "cases": cases,
    })


if __name__ == "__main__":
    main()
