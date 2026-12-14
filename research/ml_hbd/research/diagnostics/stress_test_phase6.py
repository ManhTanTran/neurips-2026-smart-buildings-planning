"""Phase 6 Stress Testing, Fault Injection, Mega-Scale Profiling & Kaggle 9h Projection."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys
import time
import tracemalloc
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.policies.hbd_value_policy import HBDValueDeployPolicy
from smart_buildings.evaluate import (
    create_building_meta_data,
    initialize_policy,
    load_hybrid_environment,
    validate_action,
)


def _set_occupancy_seed(env, seed: int) -> None:
    occ = env.building.occupancy
    occ._random_state = np.random.RandomState(seed)
    occ._zone_occupants = {}
    occ._occupancy_cache_key = None
    occ._occupancy_cache = {}


def run_fault_injections(seed: int = 73001, steps: int = 144) -> dict[str, Any]:
    """Run 3 deterministic fault-injection stress rollouts on competition-scale OOD building."""
    scen_dir = REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / "ood_0502" / "minneapolis_1"
    cfg_path = scen_dir / "config.gin"
    results: dict[str, Any] = {}

    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)

        # 1. 5% NaN injection on zone temps & OAT sensors
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)
        obs, _ = env.reset()
        rng = np.random.RandomState(seed)
        oat_cols = [c for c in policy.outside_col if c is not None]
        temp_cols = policy.temp_col.tolist()
        nans_injected = 0
        max_abs_cont = 0.0
        for _ in range(steps):
            corrupted = np.asarray(obs, dtype=np.float64).copy()
            for col in temp_cols + oat_cols:
                if rng.rand() < 0.05:
                    corrupted[col] = np.nan
                    nans_injected += 1
            act = policy.get_action(corrupted)
            validate_action(act, spec)
            assert np.all(np.isfinite(act["continuous_action"]))
            max_abs_cont = max(max_abs_cont, float(np.max(np.abs(act["continuous_action"]))))
            assert max_abs_cont <= 1.0001
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
        results["nan_temp_oat_5pct"] = {
            "passed": True,
            "steps": steps,
            "nans_injected": int(nans_injected),
            "max_abs_continuous_action": float(max_abs_cont),
        }

        # 2. Corrupt occupancy count sensor [NaN, -5.0, 3.7] on steps 10..20
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)
        assert policy.count_col is not None
        obs, _ = env.reset()
        corrupt_vals = [np.nan, -5.0, 3.7]
        latched_step = None
        for k in range(steps):
            obs_in = np.asarray(obs, dtype=np.float64).copy()
            if 10 <= k < 20:
                obs_in[policy.count_col] = corrupt_vals[(k - 10) % len(corrupt_vals)]
            act = policy.get_action(obs_in)
            validate_action(act, spec)
            if policy.sense_dead and latched_step is None:
                latched_step = k
            if k >= 15:
                assert policy.sense_dead is True
                assert not np.any(policy.released)
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
        assert policy.sense_dead is True
        results["corrupt_occupancy_sensor"] = {
            "passed": True,
            "steps": steps,
            "latched_dead_at_step": int(latched_step) if latched_step is not None else -1,
            "released_after_fault": int(np.sum(policy.released)),
        }

        # 3. Missing zone_map / floor_plan graceful fallback
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        meta = create_building_meta_data(env, scen_dir)
        meta_no_map = copy.deepcopy(meta)
        meta_no_map.pop("zone_map", None)
        meta_no_map.pop("floor_plan", None)
        spec = env.action_spec()
        policy = initialize_policy(HBDValueDeployPolicy, meta_no_map, spec)
        obs, _ = env.reset()
        for _ in range(steps):
            act = policy.get_action(obs)
            validate_action(act, spec)
            assert np.all(np.isfinite(act["continuous_action"]))
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
        results["missing_zone_map_fallback"] = {
            "passed": True,
            "steps": steps,
            "nz": int(policy.nz),
            "na": int(policy.na),
        }
    finally:
        os.chdir(orig_cwd)

    return results


def _profile_one_scenario(scen_dir: Path, steps: int, warmup: int = 5, seed: int = 73001) -> dict[str, Any]:
    """Profile policy latency (mean, p95, p99 ms/step), env latency, and tracemalloc peak Python MB."""
    orig_cwd = Path.cwd()
    tracemalloc.start()
    try:
        os.chdir(STARTER_KIT_DIR)
        cfg_path = scen_dir / "config.gin"
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)

        obs, _ = env.reset()
        pol_ms: list[float] = []
        env_ms: list[float] = []
        tot_ms: list[float] = []
        for idx in range(warmup + steps):
            tp0 = time.perf_counter()
            act = policy.get_action(obs)
            validate_action(act, spec)
            tp1 = time.perf_counter()
            obs, _, terminated, truncated, _ = env.step(act)
            te1 = time.perf_counter()
            if idx >= warmup:
                pm = (tp1 - tp0) * 1000.0
                em = (te1 - tp1) * 1000.0
                pol_ms.append(pm)
                env_ms.append(em)
                tot_ms.append(pm + em)
            if terminated or truncated:
                break
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        os.chdir(orig_cwd)

    pol_arr = np.asarray(pol_ms, dtype=np.float64)
    env_arr = np.asarray(env_ms, dtype=np.float64)
    tot_arr = np.asarray(tot_ms, dtype=np.float64)
    return {
        "scenario": f"{scen_dir.parent.name}/{scen_dir.name}",
        "nz": int(policy.nz),
        "na": int(policy.na),
        "steps_profiled": int(len(pol_arr)),
        "policy_ms_mean": float(np.mean(pol_arr)),
        "policy_ms_p95": float(np.percentile(pol_arr, 95)),
        "policy_ms_p99": float(np.percentile(pol_arr, 99)),
        "env_ms_mean": float(np.mean(env_arr)),
        "total_ms_mean": float(np.mean(tot_arr)),
        "policy_overhead_pct": float(100.0 * np.mean(pol_arr) / max(np.mean(tot_arr), 1e-9)),
        "peak_python_mb": float(peak_bytes / (1024.0 * 1024.0)),
    }


def main() -> None:
    out_path = REPO_ROOT / "experiments" / "phase6" / "stress_test_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print("1/3 Running 3 deterministic fault-injection stress rollouts (144 steps each)...")
    faults = run_fault_injections(seed=73001, steps=144)
    for k, v in faults.items():
        print(f"    {k:28s} passed={v['passed']} details={v}")

    print("\n2/3 Profiling HBDValueDeployPolicy across 4 competition-scale OOD buildings (144 steps)...")
    comp_targets = [
        REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / "ood_0502" / "minneapolis_1",
        REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / "ood_0503" / "minneapolis_4",
        REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / "ood_0504" / "minneapolis_7",
        REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / "ood_0505" / "atlanta_4",
    ]
    comp_profiles: list[dict[str, Any]] = []
    for scen_dir in comp_targets:
        row = _profile_one_scenario(scen_dir, steps=144, warmup=5)
        comp_profiles.append(row)
        print(
            f"    {row['scenario']:26s} nz={row['nz']:3d} na={row['na']:2d} "
            f"pol[mean={row['policy_ms_mean']:.2f} p95={row['policy_ms_p95']:.2f} p99={row['policy_ms_p99']:.2f}ms] "
            f"env={row['env_ms_mean']:.1f}ms ovh={row['policy_overhead_pct']:.2f}% RAM={row['peak_python_mb']:.1f}MB"
        )

    print("\n3/3 Profiling mega-scale OOD buildings (36 steps) & Kaggle 9h (540-min) projections...")
    mega_targets = [
        REPO_ROOT / "experiments" / "ood_scenarios" / "scenarios" / "building_0500" / "minneapolis_1",
        REPO_ROOT / "experiments" / "ood_scenarios" / "scenarios" / "building_0501" / "minneapolis_4",
    ]
    mega_profiles: list[dict[str, Any]] = []
    for scen_dir in mega_targets:
        row = _profile_one_scenario(scen_dir, steps=36, warmup=3)
        mega_profiles.append(row)
        print(
            f"    {row['scenario']:26s} nz={row['nz']:3d} na={row['na']:2d} "
            f"pol[mean={row['policy_ms_mean']:.2f} p95={row['policy_ms_p95']:.2f} p99={row['policy_ms_p99']:.2f}ms] "
            f"env={row['env_ms_mean']:.1f}ms ovh={row['policy_overhead_pct']:.2f}% RAM={row['peak_python_mb']:.1f}MB"
        )

    mean_tot_ms = float(np.mean([r["total_ms_mean"] for r in comp_profiles]))
    mean_pol_ms = float(np.mean([r["policy_ms_mean"] for r in comp_profiles]))
    per_scen_8640_min = mean_tot_ms * 8640.0 / 60000.0
    policy_only_8640_min = mean_pol_ms * 8640.0 / 60000.0
    kaggle_projection = {
        "competition_mean_total_ms_per_step": mean_tot_ms,
        "competition_mean_policy_ms_per_step": mean_pol_ms,
        "policy_overhead_pct_of_step": float(100.0 * mean_pol_ms / max(mean_tot_ms, 1e-9)),
        "per_scenario_8640_min_1cpu": float(per_scen_8640_min),
        "per_scenario_policy_only_min": float(policy_only_8640_min),
        "scenarios_30_1cpu_min": float(30.0 * per_scen_8640_min),
        "scenarios_30_2workers_min": float(15.0 * per_scen_8640_min),
        "scenarios_60_1cpu_min": float(60.0 * per_scen_8640_min),
        "scenarios_60_2workers_min": float(30.0 * per_scen_8640_min),
        "kaggle_budget_min": 540.0,
        "scenarios_30_1cpu_headroom_min": float(540.0 - 30.0 * per_scen_8640_min),
        "scenarios_60_2workers_headroom_min": float(540.0 - 30.0 * per_scen_8640_min),
    }
    print(
        f"\n    Kaggle 9h (540m) projection (avg {mean_tot_ms:.1f} ms/step, pol {mean_pol_ms:.2f} ms/step = "
        f"{kaggle_projection['policy_overhead_pct_of_step']:.2f}%): "
        f"30 scens (1-CPU)={kaggle_projection['scenarios_30_1cpu_min']:.1f}m, "
        f"30 scens (2-workers)={kaggle_projection['scenarios_30_2workers_min']:.1f}m, "
        f"60 scens (2-workers)={kaggle_projection['scenarios_60_2workers_min']:.1f}m"
    )

    payload = {
        "fault_injections": faults,
        "competition_scale_profiles": comp_profiles,
        "mega_scale_profiles": mega_profiles,
        "kaggle_9h_projection": kaggle_projection,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved stress test & profiling results -> {out_path}")


if __name__ == "__main__":
    main()
