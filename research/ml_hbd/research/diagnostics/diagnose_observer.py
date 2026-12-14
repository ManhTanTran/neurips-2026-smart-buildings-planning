"""Phase 2 diagnostic for HBD's original ZoneObserver.

Measures 1-step and multi-step (h=1, 3, 6, 12) prediction errors across 7
scenarios (5 climates on building_train_8 + heavy-mass/high-U contrast buildings),
decomposes errors by Day 1 vs Days 2-5, hour bucket, and zone exterior exposure,
and computes residual correlations with missing physics (OAT-T, dOAT, T_nbr-T).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.baselines.hbd_policy import HeatBalanceDispatchPolicy
from research.features.geometry import extract_building_geometry

DIAG_SCENARIOS = [
    ("building_train_8", "atlanta_1"),
    ("building_train_8", "denver_6"),
    ("building_train_8", "fairbanks_8"),
    ("building_train_8", "phoenix_4"),
    ("building_train_8", "singapore_7"),
    ("building_train_1", "fairbanks_1"),
    ("building_train_7", "phoenix_3"),
]

HOUR_BUCKETS = [
    ("00-05h", 0, 5),
    ("05-07h", 5, 7),
    ("07-12h", 7, 12),
    ("12-17h", 12, 17),
    ("17-19h", 17, 19),
    ("19-24h", 19, 24),
]

HORIZONS = (1, 3, 6, 12)


def _bucket_for_hour(hour: int) -> str:
    for label, lo, hi in HOUR_BUCKETS:
        if lo <= hour < hi:
            return label
    return "19-24h"


def _set_occupancy_seed(env, seed: int) -> None:
    occ = env.building.occupancy
    occ._random_state = np.random.RandomState(seed)
    occ._zone_occupants = {}
    occ._occupancy_cache_key = None
    occ._occupancy_cache = {}


def _err_metrics(arr: np.ndarray) -> dict[str, float]:
    if arr.size == 0:
        return {"n": 0, "mae": 0.0, "rmse": 0.0, "bias": 0.0, "p95_abs": 0.0}
    abs_arr = np.abs(arr)
    return {
        "n": int(arr.size),
        "mae": float(np.mean(abs_arr)),
        "rmse": float(np.sqrt(np.mean(arr * arr))),
        "bias": float(np.mean(arr)),
        "p95_abs": float(np.percentile(abs_arr, 95)),
    }


def _safe_corr(x: np.ndarray, y: np.ndarray) -> float:
    x_f = x.ravel()
    y_f = y.ravel()
    if x_f.size < 3:
        return 0.0
    sx = float(np.std(x_f))
    sy = float(np.std(y_f))
    if sx < 1e-12 or sy < 1e-12:
        return 0.0
    return float(np.corrcoef(x_f, y_f)[0, 1])


def _diagnose_one(task: dict[str, Any]) -> dict[str, Any]:
    building = task["building"]
    weather = task["weather"]
    num_steps = int(task["steps"])
    seed = int(task["seed"])

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(STARTER_KIT_DIR) not in sys.path:
        sys.path.insert(0, str(STARTER_KIT_DIR))

    from smart_buildings.evaluate import (
        create_building_meta_data,
        load_hybrid_environment,
        validate_action,
    )

    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = Path("smart_buildings/training_scenarios") / building / weather
        env = load_hybrid_environment(scen_dir / "config.gin")
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)

        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        geom = extract_building_geometry(meta)
        hbd = HeatBalanceDispatchPolicy(meta, spec)

        t0 = time.perf_counter()
        obs, _ = env.reset()

        nz = hbd.nz
        readings = np.zeros((num_steps, nz), dtype=np.float64)
        innovations = np.full((num_steps, nz), np.nan, dtype=np.float64)
        oats = np.zeros(num_steps, dtype=np.float64)
        hours = np.zeros(num_steps, dtype=np.int32)
        loads_hist = np.zeros((num_steps, nz), dtype=np.float64)
        gains_hist = np.zeros((num_steps, nz), dtype=np.float64)
        mode_step_hist = np.zeros((num_steps, nz), dtype=np.float64)
        mass_hist = np.zeros((num_steps, nz), dtype=np.float64)
        applied_records: list[tuple[np.ndarray, np.ndarray, np.ndarray, bool, np.ndarray]] = []

        for k in range(num_steps):
            sim_ts = env.building.current_timestamp
            if sim_ts.tz is None:
                local_ts = sim_ts.tz_localize(
                    env.time_zone, nonexistent="shift_forward", ambiguous=True
                )
            else:
                local_ts = sim_ts.tz_convert(env.time_zone)
            hours[k] = int(local_ts.hour)

            obs_arr = np.asarray(obs, dtype=float).reshape(-1)
            oat_vals = [
                hbd._kelvin(obs_arr[c], "outside_air_temperature_sensor", 290.0)
                if c is not None
                else 290.0
                for c in hbd.outside_col
            ]
            oats[k] = float(np.mean(oat_vals))

            raw_act = hbd.get_action(obs)
            act = validate_action(raw_act, spec)

            readings[k] = hbd.seen.copy()
            if hbd.innovation is not None:
                innovations[k] = hbd.innovation.copy()
            loads_hist[k] = hbd.load.copy()
            gains_hist[k] = hbd.gain.copy()
            mode_step_hist[k] = hbd.mode_step.copy()
            mass_hist[k] = hbd.mass.copy()
            # applied[-1] is (conductance, supply, delivered, now_flag, mass_now)
            c_rec, s_rec, q_rec, m_rec, mn_rec = hbd.applied[-1]
            applied_records.append(
                (c_rec.copy(), s_rec.copy(), q_rec.copy(), bool(m_rec), mn_rec.copy())
            )

            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break

        wall_s = time.perf_counter() - t0
        assert int(hbd.stats.get("guarded_steps", 0)) == 0

        # 1-step error array for k >= 2 (note: innovation at k corresponds to T_{k-1} - T_hat_{k-1})
        valid_mask = np.arange(num_steps) >= 2
        err_1step = innovations[valid_mask]  # (num_steps - 2, nz)

        # Verify self-consistency: 1-step prediction from state at k equals innovation[k+1]
        for test_k in (10, 100, 500):
            if test_k + 1 < num_steps:
                rec = applied_records[test_k - 1]
                tot_load = loads_hist[test_k] + (mode_step_hist[test_k] if rec[3] else 0.0)
                g_k = gains_hist[test_k]
                pred_next = (
                    readings[test_k]
                    + g_k * (rec[2] + rec[0] * rec[1] + hbd.coupling * rec[4] + tot_load)
                ) / (1.0 + g_k * (rec[0] + hbd.coupling))
                check_err = np.clip(readings[test_k + 1] - pred_next, -3.0, 3.0)
                assert np.allclose(check_err, innovations[test_k + 1], atol=1e-9), (
                    f"1-step formula mismatch at k={test_k}: max diff {np.max(np.abs(check_err - innovations[test_k + 1]))}"
                )

        # Split Day 1 (k < 288) vs Days 2..5 (k >= 288)
        day1_err = innovations[2:288]
        days2_5_err = innovations[288:]

        # Hour bucket breakdown (attribute innovation at step k to the step k-1 that produced reading[k])
        hourly_err: dict[str, dict[str, float]] = {}
        k_indices = np.arange(2, num_steps)
        prod_hours = hours[k_indices - 1]
        for label, lo, hi in HOUR_BUCKETS:
            h_mask = (prod_hours >= lo) & (prod_hours < hi)
            hourly_err[label] = _err_metrics(err_1step[h_mask])

        # Mode-change steps vs steady steps
        modes = np.array([rec[3] for rec in applied_records], dtype=bool)
        # Step k-2 -> k-1 produced reading[k] via applied_records[k-2]
        mode_changed = np.zeros(num_steps, dtype=bool)
        for k in range(3, num_steps):
            mode_changed[k] = applied_records[k - 3][3] != applied_records[k - 2][3]
        mode_change_err = _err_metrics(innovations[mode_changed])
        steady_err = _err_metrics(innovations[(np.arange(num_steps) >= 3) & (~mode_changed)])

        # Exposure breakdown using BuildingGeometry
        exposure_err: dict[str, dict[str, float]] = {}
        for exp_name, z_mask in [
            ("interior", geom.is_interior),
            ("perimeter_1side", (~geom.is_interior) & (~geom.is_corner)),
            ("corner_2plus", geom.is_corner),
        ]:
            if np.any(z_mask):
                exposure_err[exp_name] = {
                    "n_zones": int(np.sum(z_mask)),
                    **_err_metrics(err_1step[:, z_mask]),
                }
            else:
                exposure_err[exp_name] = {"n_zones": 0, **_err_metrics(np.array([]))}

        # Multi-step open-loop rollout error (h = 1, 3, 6, 12) with stride 6
        max_h = max(HORIZONS)
        anchor_ks = list(range(12, num_steps - max_h, 6))
        multistep_errs: dict[int, list[np.ndarray]] = {h: [] for h in HORIZONS}
        coupling = hbd.coupling
        gain_arr = gains_hist
        for ak in anchor_ks:
            t_sim = readings[ak].copy()
            m_sim = mass_hist[ak].copy()
            g_ak = gain_arr[ak]
            l_ak = loads_hist[ak]
            ms_ak = mode_step_hist[ak]
            for h in range(1, max_h + 1):
                c_r, s_r, q_r, mode_r, _ = applied_records[ak - 1 + h - 1]
                mass_now = m_sim + hbd.MASS_RATE * (t_sim - m_sim)
                tot_l = l_ak + (ms_ak if mode_r else 0.0)
                t_sim = (
                    t_sim + g_ak * (q_r + c_r * s_r + coupling * mass_now + tot_l)
                ) / (1.0 + g_ak * (c_r + coupling))
                m_sim = m_sim + hbd.MASS_RATE * (t_sim - m_sim)
                if h in multistep_errs:
                    multistep_errs[h].append(readings[ak + h] - t_sim)

        multistep_summary = {
            f"h_{h}": _err_metrics(np.stack(multistep_errs[h], axis=0))
            for h in HORIZONS
        }

        # Residual correlations with missing physics (k >= 14 so oat_delta_1h is valid)
        corr_ks = np.arange(14, num_steps)
        # innovation[k] corresponds to step m = k - 2 advancing T_{k-2} -> T_{k-1}
        m_idx = corr_ks - 2
        res = innovations[corr_ks]  # (T, nz)
        t_base = readings[corr_ks - 1]  # T_{k-2}
        oat_gap = oats[m_idx][:, None] - t_base
        oat_delta_1h = (oats[m_idx] - oats[m_idx - 12])[:, None] * np.ones((1, nz))
        nbr_mean = t_base @ geom.neighbor_weights.T
        nbr_gap = np.where(geom.neighbor_degree[None, :] > 0, nbr_mean - t_base, 0.0)
        ext_x_oat_gap = geom.ext_ratio_inv_m[None, :] * oat_gap
        mass_gap = mass_hist[corr_ks - 1] - t_base

        correlations = {
            "corr_err_vs_oat_gap": _safe_corr(res, oat_gap),
            "corr_err_vs_ext_x_oat_gap": _safe_corr(res, ext_x_oat_gap),
            "corr_err_vs_oat_delta_1h": _safe_corr(res, oat_delta_1h),
            "corr_err_vs_nbr_gap": _safe_corr(res, nbr_gap),
            "corr_err_vs_mass_gap": _safe_corr(res, mass_gap),
            "corr_abs_err_vs_abs_oat_gap": _safe_corr(np.abs(res), np.abs(oat_gap)),
            "corr_abs_err_vs_abs_ext_x_oat_gap": _safe_corr(np.abs(res), np.abs(ext_x_oat_gap)),
        }

        del env
        return {
            "scenario": f"{building}/{weather}",
            "nz": int(nz),
            "na": int(hbd.na),
            "steps": int(num_steps),
            "wall_time_s": float(wall_s),
            "geometry_fallback": bool(geom.used_fallback),
            "overall_1step": _err_metrics(err_1step),
            "day1_1step": _err_metrics(day1_err),
            "days2_5_1step": _err_metrics(days2_5_err),
            "mode_change_1step": mode_change_err,
            "steady_1step": steady_err,
            "hourly_1step": hourly_err,
            "exposure_1step": exposure_err,
            "multistep": multistep_summary,
            "residual_correlations": correlations,
            "hbd_stats": {
                k: float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v
                for k, v in hbd.stats.items()
            },
        }
    finally:
        os.chdir(orig_cwd)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--steps", type=int, default=1440)
    ap.add_argument("--seed", type=int, default=72001)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()

    if args.seed == 17321:
        raise ValueError("Seed 17321 is excluded.")

    tasks = [
        {"building": b, "weather": w, "steps": args.steps, "seed": args.seed}
        for b, w in DIAG_SCENARIOS
    ]
    results: list[dict[str, Any]] = []
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=max(1, min(args.workers, len(tasks)))) as pool:
        futs = {pool.submit(_diagnose_one, t): t for t in tasks}
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            print(
                f"  done {res['scenario']:28s} | 1step_MAE={res['overall_1step']['mae']:.4f}K "
                f"(Day1={res['day1_1step']['mae']:.4f}K -> D2-5={res['days2_5_1step']['mae']:.4f}K) "
                f"| h6_MAE={res['multistep']['h_6']['mae']:.4f}K "
                f"| h12_MAE={res['multistep']['h_12']['mae']:.4f}K "
                f"| wall={res['wall_time_s']:.1f}s",
                flush=True,
            )

    results.sort(key=lambda r: r["scenario"])
    out_dir = REPO_ROOT / "experiments" / "phase2"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "observer_diagnosis.json"
    payload = {
        "steps": args.steps,
        "occupancy_seed": args.seed,
        "total_wall_time_s": float(time.perf_counter() - t0),
        "scenarios": results,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved diagnosis JSON to {out_path}")


if __name__ == "__main__":
    main()
