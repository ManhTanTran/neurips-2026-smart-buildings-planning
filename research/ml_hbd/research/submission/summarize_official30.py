"""Summarize verified 30-scenario official_30 evaluation vs shipped baselines."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = REPO_ROOT / "starter-kit" / "baseline_returns.json"
MANIFEST_PATH = REPO_ROOT / "experiments" / "phase7" / "official_30" / "hbd_value_v3_manifest.json"
OUT_PATH = REPO_ROOT / "experiments" / "phase7" / "official_30_summary.json"


def _greedy_makespan_s(durations_s: list[float], num_workers: int) -> float:
    loads = [0.0] * max(1, num_workers)
    for d in sorted(durations_s, reverse=True):
        idx = min(range(len(loads)), key=lambda i: loads[i])
        loads[idx] += float(d)
    return max(loads) if loads else 0.0


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    baselines_raw = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]

    assert len(scenarios) == 30, f"Expected 30 scenarios, found {len(scenarios)}"
    for row in scenarios:
        assert int(row["total_steps"]) == 8640, f"{row['scenario']} had steps={row['total_steps']}"

    by_building: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_station: dict[str, list[dict[str, Any]]] = defaultdict(list)
    per_scenario: list[dict[str, Any]] = []

    baseline_names = ("pid_water", "fixed_setpoint", "pid", "bang_bang")
    baseline_scores: dict[str, list[float]] = {b: [] for b in baseline_names}

    for row in sorted(scenarios, key=lambda r: r["scenario"]):
        scen = str(row["scenario"])
        bldg, weather = scen.split("/", 1)
        station = weather.rsplit("_", 1)[0]
        b_map = baselines_raw[scen]
        pid_w_mae = abs(float(b_map["pid_water"])) / 8640.0
        for b in baseline_names:
            baseline_scores[b].append(abs(float(b_map[b])) / 8640.0)

        mae = float(row["mae_to_0"])
        ws = row["weighted_sums"]
        entry = {
            "scenario": scen,
            "building": bldg,
            "weather": weather,
            "station": station,
            "nz": int(row["num_zone_temp_features"]),
            "na": int(row["num_ahus"]),
            "total_steps": int(row["total_steps"]),
            "total_reward": float(row["total_reward"]),
            "mae_to_0": mae,
            "pid_water_mae_to_0": pid_w_mae,
            "delta_vs_pid_water_pct": float(100.0 * (mae - pid_w_mae) / pid_w_mae),
            "comfort_0.6": float(ws["comfort_0.6"]),
            "energy_0.2": float(ws["energy_0.2"]),
            "carbon_0.2": float(ws["carbon_0.2"]),
            "guarded_steps": int(row["guarded_steps"]),
            "sense_dead": bool(row["sense_dead"]),
            "policy_ms_per_step": float(row["policy_ms_per_step"]),
            "env_ms_per_step": float(row["env_ms_per_step"]),
            "wall_time_s": float(row["wall_time_s"]),
        }
        per_scenario.append(entry)
        by_building[bldg].append(entry)
        by_station[station].append(entry)

    mean_mae = float(np.mean([r["mae_to_0"] for r in per_scenario]))
    b_means = {b: float(np.mean(vals)) for b, vals in baseline_scores.items()}

    walls = [r["wall_time_s"] for r in per_scenario]
    sum_wall_s = float(sum(walls))
    greedy_2w_min = _greedy_makespan_s(walls, 2) / 60.0
    greedy_3w_min = _greedy_makespan_s(walls, 3) / 60.0
    sum_1cpu_min = sum_wall_s / 60.0
    pol_only_min = float(sum(r["policy_ms_per_step"] * 8640.0 / 60000.0 for r in per_scenario))

    summary = {
        "policy_name": str(manifest["policy_name"]),
        "policy_spec": str(manifest["policy_spec"]),
        "occupancy_seed": int(manifest["occupancy_seed"]),
        "steps_per_scenario": int(manifest["steps"]),
        "num_scenarios": len(per_scenario),
        "total_control_steps": int(sum(r["total_steps"] for r in per_scenario)),
        "aggregate": {
            "mae_to_0": mean_mae,
            "total_reward_sum": float(sum(r["total_reward"] for r in per_scenario)),
            "mean_comfort_0.6": float(np.mean([r["comfort_0.6"] for r in per_scenario])),
            "mean_energy_0.2": float(np.mean([r["energy_0.2"] for r in per_scenario])),
            "mean_carbon_0.2": float(np.mean([r["carbon_0.2"] for r in per_scenario])),
            "total_guarded_steps": int(sum(r["guarded_steps"] for r in per_scenario)),
            "any_sense_dead": bool(any(r["sense_dead"] for r in per_scenario)),
            "mean_policy_ms_per_step": float(np.mean([r["policy_ms_per_step"] for r in per_scenario])),
            "max_policy_ms_per_step": float(np.max([r["policy_ms_per_step"] for r in per_scenario])),
            "mean_env_ms_per_step": float(np.mean([r["env_ms_per_step"] for r in per_scenario])),
        },
        "baseline_comparison": {
            b: {
                "mae_to_0": b_means[b],
                "delta_hbd_value_v3_pct": float(100.0 * (mean_mae - b_means[b]) / b_means[b]),
            }
            for b in baseline_names
        },
        "by_building": {
            b: {
                "nz": rows[0]["nz"],
                "na": rows[0]["na"],
                "mean_mae_to_0": float(np.mean([r["mae_to_0"] for r in rows])),
                "pid_water_mae_to_0": float(np.mean([r["pid_water_mae_to_0"] for r in rows])),
                "mean_policy_ms_per_step": float(np.mean([r["policy_ms_per_step"] for r in rows])),
                "mean_env_ms_per_step": float(np.mean([r["env_ms_per_step"] for r in rows])),
            }
            for b, rows in sorted(by_building.items())
        },
        "by_station": {
            st: {
                "mean_mae_to_0": float(np.mean([r["mae_to_0"] for r in rows])),
                "pid_water_mae_to_0": float(np.mean([r["pid_water_mae_to_0"] for r in rows])),
                "mean_comfort_0.6": float(np.mean([r["comfort_0.6"] for r in rows])),
                "mean_energy_0.2": float(np.mean([r["energy_0.2"] for r in rows])),
                "mean_carbon_0.2": float(np.mean([r["carbon_0.2"] for r in rows])),
            }
            for st, rows in sorted(by_station.items())
        },
        "runtime_profile": {
            "actual_3workers_wall_s": float(manifest["total_wall_time_s"]),
            "actual_3workers_wall_min": float(manifest["total_wall_time_s"] / 60.0),
            "sum_worker_time_min": float(sum_1cpu_min),
            "projected_1cpu_min": float(sum_1cpu_min),
            "projected_2workers_lpt_min": float(greedy_2w_min),
            "projected_3workers_lpt_min": float(greedy_3w_min),
            "policy_only_total_min": float(pol_only_min),
            "policy_overhead_pct": float(100.0 * pol_only_min / max(sum_1cpu_min, 1e-9)),
            "kaggle_budget_min": 540.0,
            "headroom_1cpu_min": float(540.0 - sum_1cpu_min),
            "headroom_2workers_min": float(540.0 - greedy_2w_min),
        },
        "per_scenario": per_scenario,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=" * 90)
    print(
        f"OFFICIAL_30 ({len(per_scenario)} scenarios x 8,640 steps): "
        f"hbd_value_v3 MAE-to-0 = {mean_mae:.6f} "
        f"(vs pid_water {b_means['pid_water']:.6f}: {summary['baseline_comparison']['pid_water']['delta_hbd_value_v3_pct']:+.2f}%)"
    )
    print(
        f"Safety: guarded={summary['aggregate']['total_guarded_steps']} "
        f"sense_dead={summary['aggregate']['any_sense_dead']} | "
        f"Policy={summary['aggregate']['mean_policy_ms_per_step']:.2f} ms/step (max={summary['aggregate']['max_policy_ms_per_step']:.2f})"
    )
    print(
        f"Runtime: actual_3w={summary['runtime_profile']['actual_3workers_wall_min']:.1f}m | "
        f"1-CPU={sum_1cpu_min:.1f}m (headroom {summary['runtime_profile']['headroom_1cpu_min']:+.1f}m) | "
        f"2-workers={greedy_2w_min:.1f}m | policy-only={pol_only_min:.1f}m ({summary['runtime_profile']['policy_overhead_pct']:.2f}%)"
    )
    print("-" * 90)
    for st, info in summary["by_station"].items():
        print(f"  station={st:10s} hbd_value_v3={info['mean_mae_to_0']:.6f} pid_water={info['pid_water_mae_to_0']:.6f}")
    print("-" * 90)
    for b, info in summary["by_building"].items():
        print(f"  building={b:16s} nz={info['nz']:2d} na={info['na']} hbd_value_v3={info['mean_mae_to_0']:.6f} pol={info['mean_policy_ms_per_step']:.2f}ms")
    print("=" * 90)
    print(f"Saved -> {OUT_PATH}")


if __name__ == "__main__":
    main()
