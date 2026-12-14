"""Controlled apples-to-apples observer ablation on dev_fast_5 (building_train_8).

Runs HeatBalanceDispatchPolicy once per scenario (1440 steps, seed 72001) and feeds
the exact same transitions into three observers in parallel:
  1. Original ZoneObserver (HeatBalanceDispatchPolicy built-in observer)
  2. AdaptiveRLSObserver (no ML prior, HBD cold start)
  3. AdaptiveRLSObserver + strict held-out fold_building_train_8 Geometry ML Prior

Logs 1-step MAE, Day 1 (first 24h) MAE, 05-07h morning ramp MAE, corner-zone MAE,
mode-change MAE, and open-loop h=6 (30m) & h=12 (1h) MAE to:
  experiments/phase3/observer_ablation.json
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
import pandas as pd
import pytz

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.baselines.hbd_policy import HeatBalanceDispatchPolicy
from research.eval_runner import _set_occupancy_seed
from research.features.geometry import extract_building_geometry
from research.policies.hbd_rls_policy import AdaptiveRLSObserver, GeometryPriorModel

DEV_FAST_5 = [
    ("building_train_8", "atlanta_1"),
    ("building_train_8", "denver_6"),
    ("building_train_8", "fairbanks_8"),
    ("building_train_8", "phoenix_4"),
    ("building_train_8", "singapore_7"),
]


class _ShadowHBD(HeatBalanceDispatchPolicy):
    """Exact HeatBalanceDispatchPolicy logging internal 1-step prediction & readings."""

    def __init__(self, meta):
        super().__init__(meta)
        self.trace_readings: list[np.ndarray] = []
        self.trace_oats: list[np.ndarray] = []
        self.trace_counts: list[float] = []
        self.trace_records: list[tuple[np.ndarray, np.ndarray, np.ndarray, bool]] = []
        self.orig_1step_errors: list[np.ndarray] = []
        self.orig_snapshots: list[dict[str, np.ndarray]] = []
        self.trace_local_hours: list[float] = []

    def _observe(self, reading):
        super()._observe(reading)
        if self.innovation is not None:
            # Recover unclipped error using current state or keep clipped? innovation is clipped to [-3, 3].
            self.orig_1step_errors.append(self.innovation.copy())
            self.orig_snapshots.append({
                "temp": reading.copy(),
                "mass": self.mass.copy(),
                "gain": self.gain.copy(),
                "load": self.load.copy(),
                "mode_step": self.mode_step.copy(),
                "coupling": self.coupling.copy(),
            })

    def _decide(self, obs):
        obs_arr = np.asarray(obs, dtype=float).reshape(-1)
        reading = self._zone_temperatures(obs_arr)
        outside_ahu = np.array(
            [
                self._kelvin(obs_arr[c], "outside_air_temperature_sensor", 290.0) if c is not None else 290.0
                for c in self.outside_col
            ],
            dtype=float,
        )
        outside_zone = outside_ahu[self.zone_ahu]
        raw_occ = float(obs_arr[self.count_col]) if (self.count_col is not None and not self.sense_dead) else 0.0
        occ_val = raw_occ if (np.isfinite(raw_occ) and raw_occ >= 0.0) else 0.0
        action = super()._decide(obs_arr)
        self.trace_readings.append(reading.copy())
        self.trace_oats.append(outside_zone.copy())
        self.trace_counts.append(occ_val)
        rec = self.applied[-1]
        self.trace_records.append((rec[0].copy(), rec[1].copy(), rec[2].copy(), bool(rec[3])))
        return action


def _local_hour(env) -> float:
    ts = pd.Timestamp(env.building.current_timestamp)
    tz_name = env.building.simulator._hvac.schedule._time_zone
    tz = pytz.timezone(tz_name) if isinstance(tz_name, str) else tz_name
    if ts.tzinfo is None:
        dt = ts.tz_localize(tz, nonexistent="shift_forward", ambiguous=True)
    else:
        dt = ts.tz_convert(tz)
    return float(dt.hour + dt.minute / 60.0)


def _rollout_open_loop_orig(
    snap: dict[str, np.ndarray],
    records: list[tuple[np.ndarray, np.ndarray, np.ndarray, bool]],
    start_idx: int,
    horizon: int,
) -> np.ndarray:
    t = snap["temp"].copy()
    m = snap["mass"].copy()
    g = snap["gain"]
    c = snap["coupling"]
    for s in range(horizon):
        cond, sup, coil, now_flag = records[start_idx + s]
        m = m + 0.022 * (t - m)
        load = snap["load"] + (snap["mode_step"] if now_flag else 0.0)
        t = (t + g * (coil + cond * sup + c * m + load)) / (1.0 + g * (cond + c))
    return t


def _rollout_open_loop_rls(
    obs_state: dict[str, np.ndarray],
    nbr_weights: np.ndarray,
    records: list[tuple[np.ndarray, np.ndarray, np.ndarray, bool]],
    oats: list[np.ndarray],
    start_idx: int,
    horizon: int,
) -> np.ndarray:
    t = obs_state["temp"].copy()
    m = obs_state["mass"].copy()
    g = obs_state["gain"]
    u_ext = obs_state["u_ext"]
    k_mass = obs_state["k_mass"]
    u_int = obs_state["u_int"]
    tie = u_ext + k_mass + u_int
    for s in range(horizon):
        cond, sup, coil, now_flag = records[start_idx + s]
        oat = oats[start_idx + s]
        m = m + 0.022 * (t - m)
        load = obs_state["load"] + (obs_state["mode_step"] if now_flag else 0.0)
        pull = load + k_mass * m + u_ext * oat + u_int * (nbr_weights @ t)
        t = (t + g * (coil + cond * sup + pull)) / (1.0 + g * (cond + tie))
    return t


def _eval_scenario_worker(args: tuple[str, str, int, int, str]) -> dict[str, Any]:
    building, scenario, steps, seed, prior_path_str = args
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    scenario_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / scenario
    cfg_path = scenario_dir / "config.gin"
    t0 = time.perf_counter()
    prev_cwd = os.getcwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env = load_hybrid_environment(cfg_path)
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        obs, _ = env.reset()
        _set_occupancy_seed(env, seed)
    finally:
        os.chdir(prev_cwd)

    meta = create_building_meta_data(env, scenario_dir)
    geom = extract_building_geometry(meta)
    policy = _ShadowHBD(meta)
    local_hours: list[float] = []
    for _ in range(steps):
        local_hours.append(_local_hour(env))
        action = policy.get_action(obs)
        obs, _, terminated, truncated, _ = env.step(action)
        if terminated or truncated:
            break

    prior_preds = GeometryPriorModel.from_json(Path(prior_path_str)).predict(geom)
    obs_noprior = AdaptiveRLSObserver(
        geom.area_m2, geom.ext_wall_length_m, geom.int_wall_length_m, geom.neighbor_weights, prior_preds=None
    )
    obs_prior = AdaptiveRLSObserver(
        geom.area_m2, geom.ext_wall_length_m, geom.int_wall_length_m, geom.neighbor_weights, prior_preds=prior_preds
    )

    n = len(policy.trace_readings)
    corner_mask = geom.is_corner > 0.5
    readings = policy.trace_readings
    records = policy.trace_records
    oats = policy.trace_oats
    counts = policy.trace_counts

    # Collect per-step metrics for all 3 observers starting at k=2 (matching _ShadowHBD.orig_1step_errors).
    errs = {"original": [], "rls_noprior": [], "rls_prior": []}
    hours_list = []
    changed_list = []
    h6_errs = {"original": [], "rls_noprior": [], "rls_prior": []}
    h12_errs = {"original": [], "rls_noprior": [], "rls_prior": []}

    for k in range(n):
        r = readings[k]
        if k < 2:
            obs_noprior.observe(r, np.zeros(geom.area_m2.size), r, np.zeros(geom.area_m2.size), True, r, False)
            obs_prior.observe(r, np.zeros(geom.area_m2.size), r, np.zeros(geom.area_m2.size), True, r, False)
            continue

        cond, sup, coil, now_flag = records[k - 2]
        oat_prev = oats[k - 2]
        occ_prev = counts[k - 2]
        changed = k >= 3 and records[k - 3][3] != now_flag

        # Evaluate 1-step error BEFORE observe? Note observe returns exact innovation = reading - predicted!
        in_np, _ = obs_noprior.observe(r, cond, sup, coil, now_flag, oat_prev, changed, occ_count=occ_prev)
        in_pr, _ = obs_prior.observe(r, cond, sup, coil, now_flag, oat_prev, changed, occ_count=occ_prev)

        orig_idx = k - 2
        errs["original"].append(policy.orig_1step_errors[orig_idx])
        errs["rls_noprior"].append(in_np)
        errs["rls_prior"].append(in_pr)
        hours_list.append(local_hours[k - 2])
        changed_list.append(changed)

        # Open-loop multi-step check every 6 steps when future trajectory is available.
        # At k, `r` is T_{k-1}, `records[k-1]` moves T_{k-1} -> T_k (`readings[k+1]`).
        if (k - 2) % 6 == 0 and k + 12 < n:
            true_h6 = readings[k + 6]
            true_h12 = readings[k + 12]
            orig_snap = policy.orig_snapshots[orig_idx]

            def _rls_snap(o: AdaptiveRLSObserver) -> dict[str, np.ndarray]:
                ue, km, ui = o.conductances()
                return {
                    "temp": r.copy(),
                    "mass": o.mass.copy(),
                    "gain": o.gain.copy(),
                    "load": o.load.copy(),
                    "mode_step": o.mode_step.copy(),
                    "u_ext": ue,
                    "k_mass": km,
                    "u_int": ui,
                }

            np_snap = _rls_snap(obs_noprior)
            pr_snap = _rls_snap(obs_prior)

            h6_errs["original"].append(np.abs(_rollout_open_loop_orig(orig_snap, records, k - 1, 6) - true_h6))
            h12_errs["original"].append(np.abs(_rollout_open_loop_orig(orig_snap, records, k - 1, 12) - true_h12))
            h6_errs["rls_noprior"].append(np.abs(_rollout_open_loop_rls(np_snap, geom.neighbor_weights, records, oats, k - 1, 6) - true_h6))
            h12_errs["rls_noprior"].append(np.abs(_rollout_open_loop_rls(np_snap, geom.neighbor_weights, records, oats, k - 1, 12) - true_h12))
            h6_errs["rls_prior"].append(np.abs(_rollout_open_loop_rls(pr_snap, geom.neighbor_weights, records, oats, k - 1, 6) - true_h6))
            h12_errs["rls_prior"].append(np.abs(_rollout_open_loop_rls(pr_snap, geom.neighbor_weights, records, oats, k - 1, 12) - true_h12))

    hours_arr = np.array(hours_list)
    chg_arr = np.array(changed_list, dtype=bool)
    day1_mask = np.arange(hours_arr.size) < 288
    ramp_mask = (hours_arr >= 5.0) & (hours_arr < 7.0)

    metrics: dict[str, Any] = {}
    for name in ("original", "rls_noprior", "rls_prior"):
        e_abs = np.abs(np.stack(errs[name], axis=0))  # (T, nz)
        e_h6 = np.stack(h6_errs[name], axis=0)
        e_h12 = np.stack(h12_errs[name], axis=0)
        metrics[name] = {
            "mae_1step_k": round(float(np.mean(e_abs)), 6),
            "mae_day1_k": round(float(np.mean(e_abs[day1_mask])), 6),
            "mae_05_07h_k": round(float(np.mean(e_abs[ramp_mask])), 6) if np.any(ramp_mask) else None,
            "mae_corner_k": round(float(np.mean(e_abs[:, corner_mask])), 6) if np.any(corner_mask) else None,
            "mae_mode_change_k": round(float(np.mean(e_abs[chg_arr])), 6) if np.any(chg_arr) else None,
            "mae_h6_30m_k": round(float(np.mean(e_h6)), 6),
            "mae_h12_1h_k": round(float(np.mean(e_h12)), 6),
        }

    return {
        "scenario": scenario,
        "building": building,
        "nz": int(geom.area_m2.size),
        "n_corner": int(np.sum(corner_mask)),
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "final_beta_noprior": [round(float(v), 4) for v in obs_noprior.beta],
        "final_beta_prior": [round(float(v), 4) for v in obs_prior.beta],
        "metrics": metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate AdaptiveRLSObserver vs Original ZoneObserver.")
    parser.add_argument("--steps", type=int, default=1440)
    parser.add_argument("--seed", type=int, default=72001)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--prior-path",
        type=Path,
        default=REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "experiments" / "phase3" / "observer_ablation.json",
    )
    args = parser.parse_args()

    t_start = time.perf_counter()
    tasks = [(b, s, args.steps, args.seed, str(args.prior_path)) for b, s in DEV_FAST_5]
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(_eval_scenario_worker, t) for t in tasks]
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            m_o = res["metrics"]["original"]
            m_np = res["metrics"]["rls_noprior"]
            m_pr = res["metrics"]["rls_prior"]
            print(
                f"[obs] {res['scenario']:12s} | 1step: {m_o['mae_1step_k']:.5f} -> np={m_np['mae_1step_k']:.5f} -> prior={m_pr['mae_1step_k']:.5f} K | "
                f"h12: {m_o['mae_h12_1h_k']:.4f} -> np={m_np['mae_h12_1h_k']:.4f} -> prior={m_pr['mae_h12_1h_k']:.4f} K "
                f"({res['elapsed_s']}s)",
                flush=True,
            )

    results.sort(key=lambda r: r["scenario"])
    agg: dict[str, dict[str, float]] = {}
    keys = ["mae_1step_k", "mae_day1_k", "mae_05_07h_k", "mae_corner_k", "mae_mode_change_k", "mae_h6_30m_k", "mae_h12_1h_k"]
    for obs_name in ("original", "rls_noprior", "rls_prior"):
        agg[obs_name] = {
            k: round(float(np.mean([r["metrics"][obs_name][k] for r in results if r["metrics"][obs_name][k] is not None])), 6)
            for k in keys
        }

    print("\n[SUMMARY 5-scenario mean MAE (K)]")
    for obs_name in ("original", "rls_noprior", "rls_prior"):
        a = agg[obs_name]
        print(
            f"  {obs_name:12s} | 1step={a['mae_1step_k']:.5f} | day1={a['mae_day1_k']:.5f} | "
            f"05-07h={a['mae_05_07h_k']:.5f} | corner={a['mae_corner_k']:.5f} | "
            f"h6={a['mae_h6_30m_k']:.4f} | h12={a['mae_h12_1h_k']:.4f}"
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "steps": args.steps,
        "seed": args.seed,
        "prior_path": str(args.prior_path),
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "aggregate": agg,
        "scenarios": results,
    }
    with args.out.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Saved observer ablation to {args.out}")


if __name__ == "__main__":
    main()
