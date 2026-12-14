"""Reusable parallel evaluation harness for Smart Buildings policies.

Features:
- Resolves scenario suites from configs/validation_folds.yaml (dev_fast_5, dev_full_5, official_30) or custom lists.
- Uses a fixed non-public occupancy seed (default 72001) across paired runs.
- Logs weighted reward components (0.6 comfort, 0.2 energy, 0.2 carbon) and 6 hourly buckets.
- Writes score_leaderboard.py-compatible summary.json + breakdown.json per scenario and a run manifest.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

HOUR_BUCKETS = [
    ("00-05h", 0, 5),
    ("05-07h", 5, 7),
    ("07-12h", 7, 12),
    ("12-17h", 12, 17),
    ("17-19h", 17, 19),
    ("19-24h", 19, 24),
]


def _bucket_for_hour(hour: int) -> str:
    for label, lo, hi in HOUR_BUCKETS:
        if lo <= hour < hi:
            return label
    return "19-24h"


def _load_class(spec_str: str):
    if ":" not in spec_str:
        raise ValueError(f"Expected 'module:ClassName', got {spec_str!r}")
    mod_name, cls_name = spec_str.split(":", 1)
    mod = importlib.import_module(mod_name)
    return getattr(mod, cls_name)


def _set_occupancy_seed(env, seed: int) -> None:
    occ = env.building.occupancy
    occ._random_state = np.random.RandomState(seed)
    occ._zone_occupants = {}
    occ._occupancy_cache_key = None
    occ._occupancy_cache = {}


def _git_head(repo_dir: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out
    except Exception:
        return "unknown"


def _eval_one_worker(task: dict[str, Any]) -> dict[str, Any]:
    building = task["building"]
    weather = task["weather"]
    policy_spec = task["policy_spec"]
    policy_name = task["policy_name"]
    num_steps = int(task["steps"])
    seed = int(task["seed"])
    out_dir = Path(task["out_dir"])
    scenarios_base = Path(task["scenarios_base"])

    # Ensure imports resolve inside spawned worker
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(STARTER_KIT_DIR) not in sys.path:
        sys.path.insert(0, str(STARTER_KIT_DIR))

    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )

    policy_cls = _load_class(policy_spec)
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = scenarios_base / building / weather
        cfg_path = scen_dir / "config.gin"
        if not cfg_path.exists():
            raise FileNotFoundError(f"Missing {cfg_path}")

        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)

        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(policy_cls, meta, spec)

        t_start = time.perf_counter()
        obs, _ = env.reset()

        total_reward = 0.0
        comfort_w_sum = 0.0
        energy_w_sum = 0.0
        carbon_w_sum = 0.0
        norm_prod_sum = 0.0
        norm_energy_sum = 0.0
        norm_carbon_sum = 0.0
        occ_sum = 0.0
        occ_nonzero_steps = 0
        zone_temp_means: list[float] = []
        policy_times: list[float] = []
        env_times: list[float] = []
        hourly = {
            label: {
                "steps": 0,
                "abs_reward": 0.0,
                "comfort_0.6": 0.0,
                "energy_0.2": 0.0,
                "carbon_0.2": 0.0,
            }
            for label, _, _ in HOUR_BUCKETS
        }

        actual_steps = 0
        for _ in range(num_steps):
            sim_ts = env.building.current_timestamp
            if sim_ts.tz is None:
                local_ts = sim_ts.tz_localize(
                    env.time_zone, nonexistent="shift_forward", ambiguous=True
                )
            else:
                local_ts = sim_ts.tz_convert(env.time_zone)
            hour = int(local_ts.hour)
            bucket = _bucket_for_hour(hour)

            tp0 = time.perf_counter()
            raw_act = policy.get_action(obs)
            act = validate_action(raw_act, spec)
            tp1 = time.perf_counter()
            policy_times.append(tp1 - tp0)

            cont = act["continuous_action"]
            disc = act["discrete_action"]
            if not np.all(np.isfinite(cont)) or np.any(cont < -1.0001) or np.any(cont > 1.0001):
                raise ValueError(f"Invalid continuous action bounds in {building}/{weather}")
            if not np.all(np.isin(disc, [0, 1])):
                raise ValueError(f"Invalid discrete action values in {building}/{weather}")

            te0 = time.perf_counter()
            obs, reward, terminated, truncated, _ = env.step(act)
            te1 = time.perf_counter()
            env_times.append(te1 - te0)

            ri, rr = env.get_reward_info_and_response()
            r_val = float(reward)
            if abs(float(rr.agent_reward_value) - r_val) > 1e-5:
                raise AssertionError(
                    f"Reward mismatch at step {actual_steps}: env={r_val} vs rr={rr.agent_reward_value}"
                )

            w_p = float(rr.productivity_weight)
            w_e = float(rr.energy_cost_weight)
            w_c = float(rr.carbon_emission_weight)
            w_tot = w_p + w_e + w_c
            c_term = (w_p / w_tot) * float(rr.normalized_productivity_regret)
            e_term = -(w_e / w_tot) * float(rr.normalized_energy_cost)
            carb_term = -(w_c / w_tot) * float(rr.normalized_carbon_emission)

            total_reward += r_val
            comfort_w_sum += c_term
            energy_w_sum += e_term
            carbon_w_sum += carb_term
            norm_prod_sum += float(rr.normalized_productivity_regret)
            norm_energy_sum += float(rr.normalized_energy_cost)
            norm_carbon_sum += float(rr.normalized_carbon_emission)

            step_occ = float(rr.total_occupancy)
            occ_sum += step_occ
            if step_occ > 0.0:
                occ_nonzero_steps += 1
            if ri.zone_reward_infos:
                zone_temp_means.append(
                    float(np.mean([z.zone_air_temperature for z in ri.zone_reward_infos.values()]))
                )

            hb = hourly[bucket]
            hb["steps"] += 1
            hb["abs_reward"] += abs(r_val)
            hb["comfort_0.6"] += c_term
            hb["energy_0.2"] += e_term
            hb["carbon_0.2"] += carb_term

            actual_steps += 1
            if terminated or truncated:
                break

        wall_s = time.perf_counter() - t_start
        total_abs = abs(total_reward)
        for label, hb in hourly.items():
            hb["share_pct"] = (100.0 * hb["abs_reward"] / total_abs) if total_abs > 0 else 0.0

        policy_stats: dict[str, Any] = {}
        if hasattr(policy, "stats") and isinstance(policy.stats, dict):
            policy_stats = {
                k: float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v
                for k, v in policy.stats.items()
            }
        guarded_steps = int(policy_stats.get("guarded_steps", 0))
        sense_dead = bool(getattr(policy, "sense_dead", False))

        summary = {
            "policy": policy_name,
            "scenario": f"{building}/{weather}",
            "occupancy_seed": seed,
            "total_reward": float(total_reward),
            "total_steps": int(actual_steps),
            "avg_reward": float(total_reward / max(actual_steps, 1)),
            "mae_to_0": float(abs(total_reward) / max(actual_steps, 1)),
            "avg_occupancy": float(occ_sum / max(actual_steps, 1)),
            "total_occupancy_sum": float(occ_sum),
            "occ_nonzero_steps": int(occ_nonzero_steps),
            "avg_zone_temp": float(np.mean(zone_temp_means)) if zone_temp_means else 0.0,
            "productivity_weight": 0.6,
            "energy_weight": 0.2,
            "carbon_weight": 0.2,
            "total_normalized_productivity_regret": float(norm_prod_sum),
            "total_normalized_energy_cost": float(norm_energy_sum),
            "total_normalized_carbon_emission": float(norm_carbon_sum),
            "weighted_sums": {
                "comfort_0.6": float(comfort_w_sum),
                "energy_0.2": float(energy_w_sum),
                "carbon_0.2": float(carbon_w_sum),
            },
            "seconds_per_step": float(np.mean(env_times)) if env_times else 0.0,
            "policy_ms_per_step": float(1000.0 * np.mean(policy_times)) if policy_times else 0.0,
            "env_ms_per_step": float(1000.0 * np.mean(env_times)) if env_times else 0.0,
            "wall_time_s": float(wall_s),
            "n_discrete_action": int(meta["n_discrete_action"]),
            "n_continuous_action": int(meta["n_continuous_action"]),
            "num_zone_temp_features": len(meta["zone_temp_indices"]),
            "num_ahus": len(meta["ahu_zone_assignments"]),
            "guarded_steps": guarded_steps,
            "sense_dead": sense_dead,
        }

        breakdown = {
            "summary": summary,
            "hourly": hourly,
            "policy_stats": policy_stats,
        }

        pol_dir = out_dir / building / weather / policy_name
        pol_dir.mkdir(parents=True, exist_ok=True)
        (pol_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        (pol_dir / "breakdown.json").write_text(json.dumps(breakdown, indent=2), encoding="utf-8")
        del env
        return summary
    finally:
        os.chdir(orig_cwd)


def resolve_suite(
    folds_file: Path,
    suite: str,
    custom_scenarios: list[str] | None,
    steps_override: int | None,
) -> tuple[list[tuple[str, str]], int]:
    folds = yaml.safe_load(folds_file.read_text(encoding="utf-8"))
    if suite == "official_30":
        pairs = [(str(x["building"]), str(x["weather"])) for x in folds["official_30"]]
        steps = steps_override or 8640
    elif suite in ("dev_fast_5", "dev_full_5"):
        cfg = folds[suite]
        pairs = [(str(x["building"]), str(x["weather"])) for x in cfg["scenarios"]]
        steps = steps_override or int(cfg["steps"])
    elif suite == "custom":
        if not custom_scenarios:
            raise ValueError("--scenarios is required when --suite custom")
        pairs = []
        for s in custom_scenarios:
            b, w = s.split("/", 1)
            pairs.append((b, w))
        steps = steps_override or 8640
    else:
        raise ValueError(f"Unsupported suite: {suite}")
    return pairs, steps


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--policy", required=True, help="module:ClassName")
    ap.add_argument("--policy-name", default=None, help="Output policy directory key")
    ap.add_argument("--suite", default="dev_fast_5", choices=["dev_fast_5", "dev_full_5", "official_30", "custom"])
    ap.add_argument("--scenarios", nargs="*", default=None, help="building/weather list for --suite custom")
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--seed", type=int, default=72001)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--folds-file", type=Path, default=REPO_ROOT / "configs" / "validation_folds.yaml")
    ap.add_argument("--scenarios-base", default="smart_buildings/training_scenarios")
    args = ap.parse_args()

    if args.seed == 17321:
        raise ValueError("Seed 17321 is excluded by anti-leakage protocol.")

    policy_cls = _load_class(args.policy)
    raw_name = getattr(policy_cls, "name", policy_cls.__name__)
    policy_name = args.policy_name or (raw_name if isinstance(raw_name, str) else policy_cls.__name__)

    pairs, steps = resolve_suite(args.folds_file, args.suite, args.scenarios, args.steps)
    out_dir = args.out_dir if args.out_dir.is_absolute() else (REPO_ROOT / args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    tasks = [
        {
            "building": b,
            "weather": w,
            "policy_spec": args.policy,
            "policy_name": policy_name,
            "steps": steps,
            "seed": args.seed,
            "out_dir": str(out_dir),
            "scenarios_base": args.scenarios_base,
        }
        for b, w in pairs
    ]

    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    max_workers = max(1, min(args.workers, len(tasks)))
    if max_workers == 1:
        for t in tasks:
            res = _eval_one_worker(t)
            results.append(res)
            print(
                f"  done {res['scenario']:28s} steps={res['total_steps']} "
                f"mae={res['mae_to_0']:.5f} wall={res['wall_time_s']:.1f}s "
                f"policy={res['policy_ms_per_step']:.2f}ms/step",
                flush=True,
            )
    else:
        with ProcessPoolExecutor(max_workers=max_workers) as pool:
            futs = {pool.submit(_eval_one_worker, t): f"{t['building']}/{t['weather']}" for t in tasks}
            for fut in as_completed(futs):
                res = fut.result()
                results.append(res)
                print(
                    f"  done {res['scenario']:28s} steps={res['total_steps']} "
                    f"mae={res['mae_to_0']:.5f} wall={res['wall_time_s']:.1f}s "
                    f"policy={res['policy_ms_per_step']:.2f}ms/step",
                    flush=True,
                )

    results.sort(key=lambda r: r["scenario"])
    total_wall = time.perf_counter() - t0
    agg_mae = float(np.mean([r["mae_to_0"] for r in results]))

    manifest = {
        "policy_name": policy_name,
        "policy_spec": args.policy,
        "suite": args.suite,
        "steps": steps,
        "occupancy_seed": args.seed,
        "workers": max_workers,
        "utc_timestamp": datetime.now(timezone.utc).isoformat(),
        "workspace_commit": _git_head(REPO_ROOT),
        "starter_kit_commit": _git_head(STARTER_KIT_DIR),
        "python_version": sys.version,
        "aggregate_mae_to_0": agg_mae,
        "total_wall_time_s": float(total_wall),
        "scenarios": results,
    }
    manifest_path = out_dir / f"{policy_name}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\n[{policy_name}] suite={args.suite} steps={steps} seed={args.seed} -> MAE-to-0 = {agg_mae:.5f} (wall={total_wall:.1f}s)")
    print(f"Manifest saved: {manifest_path}")


if __name__ == "__main__":
    main()
