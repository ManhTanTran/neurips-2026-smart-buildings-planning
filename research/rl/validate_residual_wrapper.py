"""Đối chiếu zero residual với action và trace evaluator đã lưu."""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from smart_buildings import evaluate
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy
from smart_buildings.smart_control.utils.scenario_generator import SimulationTracker

from residual_env import ResidualEnv, ZeroResidualMismatch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research/controllers"))
from evaluate_iteration2 import STARTER, check_runtime, read_json, resolve_policy, run_lock, sha256
from reference_zone_pi import ReferenceZonePIPolicy, ZonePIConfig
from run_hybrid import atomic_json, validate_episode
from zone_pi_offhours import ZonePIOffhoursPolicy

FULL_STEPS = 8640
ATOL = 1e-7


class TrackerBackend:
    def __init__(self, tracker):
        self.tracker = tracker

    def reset(self):
        self.tracker.reset()
        return self.tracker.last_obs, {}

    def step(self, action):
        return self.tracker.step(action)


def factory_for(policy_id, definition, meta, spec):
    if definition != resolve_policy(policy_id):
        raise ValueError("Cấu hình base ở worktree khác manifest được đánh giá.")
    config = dict(definition["config"] or {})
    if policy_id == "pid_water":
        return lambda: evaluate.initialize_policy(evaluate.POLICY_MAP["pid_water"], meta, spec)
    if policy_id == "hybrid_p5_selected":
        return lambda: HybridHVACPolicy(meta, spec, config=HybridControllerConfig(**config))
    if policy_id == "reference_zone_pi":
        return lambda: ReferenceZonePIPolicy(meta, spec, config=ZonePIConfig(**config))
    if policy_id == "zone_pi_offhours":
        margin = config.pop("eco_margin_k")
        return lambda: ZonePIOffhoursPolicy(meta, spec, config=ZonePIConfig(**config), eco_margin_k=margin)
    raise ValueError(f"Base chưa được adapter đăng ký: {policy_id}")


def compare_trace(base, candidate):
    raw, replay = pd.read_csv(base), pd.read_csv(candidate)
    if list(raw.columns) != list(replay.columns) or len(raw) != FULL_STEPS or len(replay) != FULL_STEPS:
        raise ZeroResidualMismatch("Hai trace phải có cùng schema và đủ 8.640 bước.")
    if not pd.to_datetime(raw["timestamp"], utc=True).equals(pd.to_datetime(replay["timestamp"], utc=True)):
        raise ZeroResidualMismatch("Timestamp lệch giữa trace gốc và zero residual.")
    columns = [column for column in raw.columns if column != "timestamp"]
    delta = np.abs(raw[columns].to_numpy() - replay[columns].to_numpy())
    if not np.isfinite(delta).all() or float(delta.max()) > ATOL:
        raise ZeroResidualMismatch(f"Trajectory zero residual không khớp, max delta={delta.max()}.")
    return float(delta.max())


def verify_case_sources(config, policy_id, manifest):
    expected = manifest["source_sha256"]
    sources = {config}
    sources.update(
        (STARTER / name).resolve()
        for name in re.findall(r"""['"]([^'"]+\.(?:npy|csv))['"]""", config.read_text(encoding="utf-8"))
    )
    if policy_id == "hybrid_p5_selected":
        sources.update(STARTER / "smart_buildings/baselines" / name for name in ("hybrid_policy.py", "policy_features.py"))
    if policy_id in {"reference_zone_pi", "zone_pi_offhours"}:
        sources.add(ROOT / "research/controllers/reference_zone_pi.py")
    if policy_id == "zone_pi_offhours":
        sources.add(ROOT / "research/controllers/zone_pi_offhours.py")
    for path in sources:
        if sha256(path) != expected.get(path.as_posix()):
            raise ValueError(f"Source hoặc dữ liệu gốc không khớp: {path}")


def validate_case(scenario, row, baseline_run, manifest, policy_id, destination):
    baseline = baseline_run / row["output_dir"]
    key = manifest["policies"][policy_id]["key"]
    prior_summary, errors = validate_episode(baseline, key, FULL_STEPS)
    if prior_summary is None or errors:
        raise ValueError(f"Trace gốc chưa hợp lệ cho {scenario}: {errors}")
    for name, expected in row["artifact_sha256"].items():
        if sha256(baseline / name) != expected:
            raise ValueError(f"SHA-256 trace gốc không khớp: {baseline / name}")
    scenario_dir = Path(manifest["scenario_root"]) / scenario
    config = scenario_dir / "config.gin"
    verify_case_sources(config, policy_id, manifest)
    started = time.perf_counter()
    old_cwd = Path.cwd()
    env = None
    try:
        os.chdir(STARTER)
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        env._metrics_path = None
        env._occupancy_normalization_constant = 125.0
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, scenario_dir)
        base = factory_for(policy_id, manifest["policies"][policy_id], meta, spec)
        tracker = SimulationTracker(env, 280, 310, capture_snapshots=False)
        wrapper = ResidualEnv(TrackerBackend(tracker), spec, base, equivalence=True)
        wrapper.reset()
        zero = np.zeros(wrapper.contract.shape, dtype=np.float32)
        for _ in range(FULL_STEPS):
            _, _, terminated, truncated, _ = wrapper.step(zero)
            if terminated or truncated:
                break
        if wrapper.steps != FULL_STEPS:
            raise ZeroResidualMismatch(f"Zero residual kết thúc sớm: {wrapper.steps}/{FULL_STEPS}.")
        evaluate.save_data(tracker, destination, key)
        replay = destination / key
        summary, errors = validate_episode(replay, key, FULL_STEPS)
        if summary is None or errors:
            raise ValueError(f"Trace zero residual chưa hợp lệ: {errors}")
        delta = compare_trace(baseline / "timeseries.csv", replay / "timeseries.csv")
        reward_delta = abs(prior_summary["total_reward"] - summary["total_reward"])
        if reward_delta > ATOL:
            raise ZeroResidualMismatch(f"Reward tổng đổi sau wrapper: {reward_delta}.")
        return {
            "scenario": scenario, "status": "PASS", "steps": wrapper.steps,
            "zones": len(meta["zone_temp_indices"]), "ahus": len(meta["ahu_zone_assignments"]),
            "action_sha256": wrapper.action_digest.hexdigest(),
            "baseline_trace_sha256": row["artifact_sha256"]["timeseries.csv"],
            "replayed_trace_sha256": sha256(replay / "timeseries.csv"),
            "max_trace_delta": delta, "total_reward_delta": reward_delta,
            "wall_seconds": time.perf_counter() - started,
        }
    finally:
        if env is not None:
            env.close()
        os.chdir(old_cwd)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locked-base", type=Path, required=True)
    parser.add_argument("--comparison-run", type=Path, required=True)
    parser.add_argument("--scenarios", nargs=2, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(set(args.scenarios)) != 2:
        parser.error("Cần hai scenario khác nhau.")
    check_runtime()
    locked = read_json(args.locked_base)
    pid = locked["policy_id"]
    run = args.comparison_run.resolve()
    source_manifest = run / "manifest.json"
    manifest = read_json(source_manifest)
    source_hash = sha256(source_manifest)
    if manifest["policies"].get(pid) != locked["policy"] or manifest["steps"] != FULL_STEPS:
        raise ValueError("Đối chứng không dùng đúng cấu hình base đã khóa.")
    if locked["manifest_sha256"] != source_hash:
        raise ValueError("Manifest đối chứng không khớp controller R2.6.")
    all_rows = read_json(run / "results.json")["episodes"]
    rows = {r["scenario"]: r for r in all_rows if r["policy_id"] == pid and r["status"] == "validated"}
    dest = args.output.resolve()
    comparison_spec = {
        "comparison_manifest_sha256": source_hash,
        "locked_base_sha256": sha256(args.locked_base),
        "wrapper_sha256": sha256(Path(__file__).with_name("residual_env.py")),
        "validator_sha256": sha256(Path(__file__)),
        "scenarios": list(args.scenarios),
    }
    with run_lock(dest / "run.lock"):
        final = dest / "results.json"
        if final.is_file():
            saved = read_json(final)
            if any(saved.get(key) != value for key, value in comparison_spec.items()):
                raise ValueError("Kết quả R7.1 đã khóa cho đầu vào khác.")
            if saved["status"] == "STOP":
                print(f"R7.1 đã dừng tại {saved['failed_scenario']}.", flush=True)
                return
        cases = []
        for scenario in args.scenarios:
            row = rows[scenario]
            if row["manifest_sha256"] != source_hash:
                raise ValueError(f"Manifest của trace không khớp: {scenario}")
            folder = dest / scenario
            per_case = folder / "equivalence.json"
            if per_case.is_file():
                row_report = read_json(per_case)
                replay = folder / manifest["policies"][pid]["key"] / "timeseries.csv"
                if (
                    row_report["inputs"] != comparison_spec or row_report["status"] != "PASS"
                    or sha256(replay) != row_report["replayed_trace_sha256"]
                ):
                    raise ValueError(f"Kết quả đã lưu không khớp: {scenario}")
                verify_case_sources(Path(manifest["scenario_root"]) / scenario / "config.gin", pid, manifest)
            else:
                try:
                    row_report = validate_case(scenario, row, run, manifest, pid, folder)
                except ZeroResidualMismatch as exc:
                    atomic_json(final, {
                        "status": "STOP", "gate": {"group": "zero_residual", "status": "STOP"},
                        "policy_id": pid, **comparison_spec, "cases": cases,
                        "failed_scenario": scenario, "reason": str(exc),
                    })
                    print(f"Dừng R7.1 tại {scenario}: {exc}", flush=True)
                    return
                row_report["inputs"] = comparison_spec
                atomic_json(per_case, row_report)
            cases.append(row_report)
            print(f"Zero residual đúng action và reward: {scenario}.", flush=True)
        distinct = len({(row["zones"], row["ahus"]) for row in cases}) == 2
        if not distinct:
            raise ValueError("Hai ca zero residual phải có hai topology khác nhau.")
        atomic_json(final, {
            "status": "PASS", "policy_id": pid, **comparison_spec, "cases": cases,
        })


if __name__ == "__main__":
    main()
