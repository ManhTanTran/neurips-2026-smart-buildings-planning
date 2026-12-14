"""Collect diverse HVAC thermal transitions and perform per-zone constrained ID.

Runs 12 diverse 576-step episodes (2 climates x 6 training buildings) using a safe
bounded exploratory variant of HeatBalanceDispatchPolicy, saves compressed transition
arrays to experiments/phase3/transitions/<scenario>.npz, and fits per-zone physical
parameters via bounded linear least squares (scipy.optimize.lsq_linear) to produce
experiments/phase3/thermal_id_dataset.json (323 zones x 23 features x 5 targets).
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
from scipy.optimize import least_squares

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.baselines.hbd_policy import HeatBalanceDispatchPolicy
from research.eval_runner import _set_occupancy_seed
from research.features.geometry import FEATURE_NAMES, extract_building_geometry

DEFAULT_SEED = 72001
DEFAULT_STEPS = 576

# 2 extreme climates (Fairbanks cold heating + Phoenix hot cooling) x 6 buildings = 12 episodes.
DEFAULT_EPISODES: list[tuple[str, str]] = [
    ("building_train_1", "fairbanks_1"),
    ("building_train_1", "phoenix_5"),
    ("building_train_2", "fairbanks_2"),
    ("building_train_2", "phoenix_6"),
    ("building_train_4", "fairbanks_4"),
    ("building_train_4", "phoenix_8"),
    ("building_train_5", "fairbanks_5"),
    ("building_train_5", "phoenix_1"),
    ("building_train_7", "fairbanks_7"),
    ("building_train_7", "phoenix_3"),
    ("building_train_8", "fairbanks_8"),
    ("building_train_8", "phoenix_4"),
]


class ExploratoryHBDPolicy(HeatBalanceDispatchPolicy):
    """HBD variant that applies small bounded spatial/temporal target dithering (~25% steps).

    Perturbations modify target comfort bounds prior to _dispatch, preserving exact
    physical feasibility and recording exact (conductance, supply, delivered) in self.applied.
    """

    def __init__(self, building_meta_data, seed: int = DEFAULT_SEED):
        super().__init__(building_meta_data)
        self._exp_rng = np.random.RandomState(seed)
        self._dither = np.zeros(self.nz, dtype=float)
        self._active_dither = False
        self.trace_oats: list[np.ndarray] = []
        self.trace_counts: list[float] = []
        self.trace_readings: list[np.ndarray] = []
        self.trace_hours: list[float] = []
        self.trace_records: list[tuple[np.ndarray, np.ndarray, np.ndarray, bool]] = []

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        # Re-sample spatial checkerboard-like dither every 6 steps (30 min).
        if self.k % 6 == 0:
            self._active_dither = self._exp_rng.rand() < 0.30
            if self._active_dither:
                # +/- 1.2 K across zones excites inter-zone heat transfer and VAV flow.
                self._dither = self._exp_rng.choice([-1.2, 0.0, 1.2], size=self.nz, p=[0.4, 0.2, 0.4])
            else:
                self._dither = np.zeros(self.nz, dtype=float)
        if self._active_dither and engaged:
            low = np.clip(low + self._dither, 289.0, 300.0)
            high = np.clip(high + self._dither, low + 0.3, 302.0)
        return low, high, now, engaged

    def _decide(self, obs):
        obs_arr = np.asarray(obs, dtype=float).reshape(-1)
        reading = self._zone_temperatures(obs_arr)
        hour, _ = self._clock(obs_arr)
        outside_ahu = np.array(
            [
                self._kelvin(obs_arr[c], "outside_air_temperature_sensor", 290.0) if c is not None else 290.0
                for c in self.outside_col
            ],
            dtype=float,
        )
        outside_zone = outside_ahu[self.zone_ahu]
        count = float(obs_arr[self.count_col]) if self.count_col is not None else 0.0
        if not np.isfinite(count):
            count = 0.0

        action = super()._decide(obs_arr)

        # Record step inputs and the exact HVAC command dispatched at this step.
        self.trace_readings.append(reading.copy())
        self.trace_oats.append(outside_zone.copy())
        self.trace_counts.append(count)
        self.trace_hours.append(float(hour))
        rec = self.applied[-1]  # (conductance, supply, delivered, now_flag, mass_now)
        self.trace_records.append(
            (rec[0].copy(), rec[1].copy(), rec[2].copy(), bool(rec[3]))
        )
        return action


def _collect_episode_worker(args: tuple[str, str, int, int, str]) -> dict[str, Any]:
    building_name, scenario_name, steps, seed, trans_dir_str = args
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    scenario_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building_name / scenario_name
    cfg_path = scenario_dir / "config.gin"
    trans_dir = Path(trans_dir_str)
    trans_dir.mkdir(parents=True, exist_ok=True)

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
    ep_seed = seed + sum(ord(c) for c in scenario_name)
    policy = ExploratoryHBDPolicy(meta, seed=ep_seed)

    # Run steps + 2 trailing steps so every transition up to steps-1 has its delayed reading.
    total_steps = steps + 2
    for _ in range(total_steps):
        action = policy.get_action(obs)
        obs, _, terminated, truncated, _ = env.step(action)
        if terminated or truncated:
            break

    # Align delayed observations: reading[k] is T_{k-1}; action at k-2 moves reading[k-1] -> reading[k].
    n_readings = len(policy.trace_readings)
    n_trans = min(steps, max(0, n_readings - 2))
    nz = geom.area_m2.size

    T_prev = np.stack([policy.trace_readings[k - 1] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    T_next = np.stack([policy.trace_readings[k] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    conductance = np.stack([policy.trace_records[k - 2][0] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    supply = np.stack([policy.trace_records[k - 2][1] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    delivered = np.stack([policy.trace_records[k - 2][2] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    now_flag = np.array([policy.trace_records[k - 2][3] for k in range(2, 2 + n_trans)], dtype=np.bool_)
    oat_zone = np.stack([policy.trace_oats[k - 2] for k in range(2, 2 + n_trans)], axis=0).astype(np.float32)
    occ_count = np.array([policy.trace_counts[k - 2] for k in range(2, 2 + n_trans)], dtype=np.float32)
    hours = np.array([policy.trace_hours[k - 2] for k in range(2, 2 + n_trans)], dtype=np.float32)

    out_npz = trans_dir / f"{building_name}__{scenario_name}.npz"
    np.savez_compressed(
        out_npz,
        building=building_name,
        scenario=scenario_name,
        zones=np.array(geom.zones),
        T_prev=T_prev,
        T_next=T_next,
        conductance=conductance,
        supply=supply,
        delivered=delivered,
        now_flag=now_flag,
        oat_zone=oat_zone,
        occ_count=occ_count,
        hours=hours,
        area_m2=geom.area_m2.astype(np.float32),
        ext_wall_length_m=geom.ext_wall_length_m.astype(np.float32),
        int_wall_length_m=geom.int_wall_length_m.astype(np.float32),
        neighbor_weights=geom.neighbor_weights.astype(np.float32),
        zone_features=geom.zone_features.astype(np.float32),
        zone_ahu=geom.zone_ahu.astype(np.int32),
    )

    elapsed = time.perf_counter() - t0
    return {
        "building": building_name,
        "scenario": scenario_name,
        "nz": nz,
        "n_trans": n_trans,
        "guarded_steps": int(policy.stats.get("guarded_steps", 0)),
        "npz_path": str(out_npz),
        "elapsed_s": round(elapsed, 2),
    }


def _simulate_mass_trajectory(T_prev: np.ndarray, mass_rate: float = 0.022) -> np.ndarray:
    """Compute slow thermal mass EMA state aligned with T_prev[t] across an episode."""
    T_mass = np.empty_like(T_prev, dtype=np.float64)
    m = T_prev[0].astype(np.float64).copy()
    for t in range(T_prev.shape[0]):
        m = m + mass_rate * (T_prev[t] - m)
        T_mass[t] = m
    return T_mass


def fit_building_zones(building_name: str, npz_paths: list[Path]) -> list[dict[str, Any]]:
    """Pool multi-climate episodes for one building and fit constrained per-zone parameters."""
    episodes = [np.load(p, allow_pickle=False) for p in npz_paths]
    ref = episodes[0]
    zones = [str(z) for z in ref["zones"]]
    area_m2 = ref["area_m2"].astype(np.float64)
    ext_len = ref["ext_wall_length_m"].astype(np.float64)
    int_len = ref["int_wall_length_m"].astype(np.float64)
    nbr_w = ref["neighbor_weights"].astype(np.float64)
    zone_feats = ref["zone_features"].astype(np.float64)
    nz = len(zones)

    # Stack episodes keeping per-episode T_mass trajectory continuous within each episode.
    T_prev_list, T_next_list, T_mass_list, T_nbr_list = [], [], [], []
    cond_list, sup_list, deliv_list, now_list, oat_list, occ_list = [], [], [], [], [], []
    for ep in episodes:
        tp = ep["T_prev"].astype(np.float64)
        tn = ep["T_next"].astype(np.float64)
        T_prev_list.append(tp)
        T_next_list.append(tn)
        T_mass_list.append(_simulate_mass_trajectory(tp, mass_rate=0.022))
        T_nbr_list.append(tp @ nbr_w.T)
        cond_list.append(ep["conductance"].astype(np.float64))
        sup_list.append(ep["supply"].astype(np.float64))
        deliv_list.append(ep["delivered"].astype(np.float64))
        now_list.append(ep["now_flag"].astype(np.float64))
        oat_list.append(ep["oat_zone"].astype(np.float64))
        occ_list.append(ep["occ_count"].astype(np.float64))

    T_prev = np.concatenate(T_prev_list, axis=0)
    T_next = np.concatenate(T_next_list, axis=0)
    T_mass = np.concatenate(T_mass_list, axis=0)
    T_nbr = np.concatenate(T_nbr_list, axis=0)
    cond = np.concatenate(cond_list, axis=0)
    sup = np.concatenate(sup_list, axis=0)
    deliv = np.concatenate(deliv_list, axis=0)
    now_arr = np.concatenate(now_list, axis=0)
    oat = np.concatenate(oat_list, axis=0)
    occ_total = np.concatenate(occ_list, axis=0)

    # Share of building occupancy per zone weighted by area share.
    area_share = area_m2 / max(float(area_m2.sum()), 1e-6)

    records: list[dict[str, Any]] = []
    for z in range(nz):
        az = float(area_m2[z])
        ez = float(ext_len[z])
        iz = float(int_len[z])
        g0 = 300.0 / (3620.0 * az)

        tp_z = T_prev[:, z]
        tn_z = T_next[:, z]
        tm_z = T_mass[:, z]
        tnbr_z = T_nbr[:, z]
        cond_z = cond[:, z]
        sup_z = sup[:, z]
        deliv_z = deliv[:, z]
        oat_z = oat[:, z]
        occ_z = occ_total * area_share[z]
        anchor_w = float(np.sqrt(tp_z.size * 0.005))

        def _resid(p: np.ndarray) -> np.ndarray:
            cap, ue_m, ui_m, km_a, qm_a = p
            g = 300.0 / (cap * az)
            ue = ue_m * ez if ez > 0.5 else 0.0
            ui = ui_m * iz if iz > 0.5 else 0.0
            km = km_a * az
            tie = ue + ui + km
            pull = ue * oat_z + ui * tnbr_z + km * tm_z + 2.0 * az + qm_a * az * now_arr + 70.0 * occ_z
            pred = (tp_z + g * (deliv_z + cond_z * sup_z + pull)) / (1.0 + g * (cond_z + tie))
            r_fit = pred - tn_z
            r_anchor = anchor_w * np.array([(cap - 3620.0) / 1500.0, (qm_a - 8.0) / 2.0], dtype=np.float64)
            return np.concatenate([r_fit, r_anchor])

        p0 = np.array([
            3620.0,
            4.5 if ez > 0.5 else 0.0,
            4.5 if iz > 0.5 else 0.0,
            8.0,
            8.0,
        ], dtype=np.float64)
        lb = np.array([
            3200.0,
            0.5 if ez > 0.5 else 0.0,
            0.5 if iz > 0.5 else 0.0,
            3.0,
            6.0,
        ], dtype=np.float64)
        ub = np.array([
            4800.0,
            18.0 if ez > 0.5 else 1e-6,
            18.0 if iz > 0.5 else 1e-6,
            25.0,
            10.0,
        ], dtype=np.float64)
        res = least_squares(_resid, p0, bounds=(lb, ub), loss="soft_l1", f_scale=0.08)
        cap_j_per_m2k, ue_m_hat, ui_m_hat, k_mass_per_m2, q_mode_w_per_m2 = [float(v) for v in res.x]

        g_hat = 300.0 / (cap_j_per_m2k * az)
        u_ext = (ue_m_hat * ez) if ez > 0.5 else 0.0
        u_int = (ui_m_hat * iz) if iz > 0.5 else 0.0
        k_mass = k_mass_per_m2 * az
        q_base = 2.0 * az
        q_mode = q_mode_w_per_m2 * az
        q_occ = 70.0

        tie_hat = u_ext + u_int + k_mass
        pull_hat = u_ext * oat_z + u_int * tnbr_z + k_mass * tm_z + q_base + q_mode * now_arr + q_occ * occ_z
        pred_hat = (tp_z + g_hat * (deliv_z + cond_z * sup_z + pull_hat)) / (1.0 + g_hat * (cond_z + tie_hat))
        fit_err = tn_z - pred_hat
        rmse = float(np.sqrt(np.mean(fit_err ** 2)))
        mae = float(np.mean(np.abs(fit_err)))

        # Compare against nominal HBD implicit 1-step (without online load adaptation).
        k_nom = 8.0 * az
        q_nom = 2.0 * az + 8.0 * az * now_arr
        pred_nom = (tp_z + g0 * (deliv_z + cond_z * sup_z + k_nom * tm_z + q_nom)) / (
            1.0 + g0 * (cond_z + k_nom)
        )
        nom_mae = float(np.mean(np.abs(tn_z - pred_nom)))

        u_ext_per_m = ue_m_hat if ez > 0.5 else None
        u_int_per_m = ui_m_hat if iz > 0.5 else None

        records.append({
            "building": building_name,
            "zone": zones[z],
            "zone_idx": z,
            "features": {name: float(zone_feats[z, i]) for i, name in enumerate(FEATURE_NAMES)},
            "targets": {
                "cap_j_per_m2k": float(cap_j_per_m2k),
                "u_ext_per_m": float(u_ext_per_m) if u_ext_per_m is not None else None,
                "u_int_per_m": float(u_int_per_m) if u_int_per_m is not None else None,
                "k_mass_per_m2": float(k_mass_per_m2),
                "q_mode_w_per_m2": float(q_mode_w_per_m2),
            },
            "raw_params": {
                "gain": g_hat,
                "gain0": g0,
                "u_ext_wk": u_ext,
                "u_int_wk": u_int,
                "k_mass_wk": k_mass,
                "q_base_w": q_base,
                "q_mode_w": q_mode,
                "q_occ_w": q_occ,
            },
            "fit_diagnostics": {
                "n_samples": int(tp_z.size),
                "id_1step_mae_k": round(mae, 6),
                "id_1step_rmse_k": round(rmse, 6),
                "nominal_static_mae_k": round(nom_mae, 6),
            },
        })
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect thermal transitions and fit per-zone physical ID dataset.")
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "experiments" / "phase3")
    parser.add_argument("--skip-collect", action="store_true", help="Reuse existing .npz files in transitions/")
    args = parser.parse_args()

    out_dir = args.out_dir
    trans_dir = out_dir / "transitions"
    out_dir.mkdir(parents=True, exist_ok=True)
    trans_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.perf_counter()
    episode_logs: list[dict[str, Any]] = []

    if not args.skip_collect:
        tasks = [(b, s, args.steps, args.seed, str(trans_dir)) for b, s in DEFAULT_EPISODES]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(_collect_episode_worker, t) for t in tasks]
            for fut in as_completed(futs):
                res = fut.result()
                episode_logs.append(res)
                print(
                    f"[collect] {res['building']}/{res['scenario']} | "
                    f"nz={res['nz']} trans={res['n_trans']} guarded={res['guarded_steps']} "
                    f"({res['elapsed_s']}s)",
                    flush=True,
                )
        episode_logs.sort(key=lambda r: (r["building"], r["scenario"]))

    # Fit constrained ID per building pooling its 2 climate episodes.
    by_building: dict[str, list[Path]] = {}
    for b, s in DEFAULT_EPISODES:
        p = trans_dir / f"{b}__{s}.npz"
        if not p.exists():
            raise FileNotFoundError(f"Missing transition file: {p}")
        by_building.setdefault(b, []).append(p)

    all_records: list[dict[str, Any]] = []
    building_summaries: dict[str, dict[str, Any]] = {}
    for b, paths in sorted(by_building.items()):
        recs = fit_building_zones(b, paths)
        all_records.extend(recs)
        caps = [r["targets"]["cap_j_per_m2k"] for r in recs]
        uexts = [r["targets"]["u_ext_per_m"] for r in recs if r["targets"]["u_ext_per_m"] is not None]
        uints = [r["targets"]["u_int_per_m"] for r in recs if r["targets"]["u_int_per_m"] is not None]
        kmass = [r["targets"]["k_mass_per_m2"] for r in recs]
        qmode = [r["targets"]["q_mode_w_per_m2"] for r in recs]
        id_mae = float(np.mean([r["fit_diagnostics"]["id_1step_mae_k"] for r in recs]))
        nom_mae = float(np.mean([r["fit_diagnostics"]["nominal_static_mae_k"] for r in recs]))
        building_summaries[b] = {
            "nz": len(recs),
            "cap_j_per_m2k_mean": round(float(np.mean(caps)), 1),
            "u_ext_per_m_mean": round(float(np.mean(uexts)), 3) if uexts else None,
            "u_int_per_m_mean": round(float(np.mean(uints)), 3) if uints else None,
            "k_mass_per_m2_mean": round(float(np.mean(kmass)), 3),
            "q_mode_w_per_m2_mean": round(float(np.mean(qmode)), 3),
            "id_1step_mae_k": round(id_mae, 6),
            "nominal_static_mae_k": round(nom_mae, 6),
        }
        print(
            f"[fit] {b}: nz={len(recs)} cap={building_summaries[b]['cap_j_per_m2k_mean']} "
            f"u_ext/m={building_summaries[b]['u_ext_per_m_mean']} "
            f"u_int/m={building_summaries[b]['u_int_per_m_mean']} "
            f"k_mass/m2={building_summaries[b]['k_mass_per_m2_mean']} "
            f"q_mode/m2={building_summaries[b]['q_mode_w_per_m2_mean']} | "
            f"MAE {nom_mae:.5f} -> {id_mae:.5f} K",
            flush=True,
        )

    dataset = {
        "version": "phase3_thermal_id_v1",
        "seed": args.seed,
        "steps_per_episode": args.steps,
        "episodes": episode_logs,
        "feature_names": list(FEATURE_NAMES),
        "target_names": [
            "cap_j_per_m2k",
            "u_ext_per_m",
            "u_int_per_m",
            "k_mass_per_m2",
            "q_mode_w_per_m2",
        ],
        "n_zones_total": len(all_records),
        "building_summaries": building_summaries,
        "zones": all_records,
    }
    out_json = out_dir / "thermal_id_dataset.json"
    with out_json.open("w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=2)
    print(f"Saved {len(all_records)} zone records to {out_json} in {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()
