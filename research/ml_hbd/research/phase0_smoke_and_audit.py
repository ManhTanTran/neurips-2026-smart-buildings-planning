"""Phase 0 verification script:
1. 6-building metadata, zone_map / _floor_areas(), flow_col, and occupancy normalization audit.
2. Exact marginal reward conversion audit from SetpointEnergyCarbonRegretFunction.
3. Paired 288-step (1-day) smoke test comparing PIDWaterResetPolicy vs HeatBalanceDispatchPolicy.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.baselines.hbd_policy import HeatBalanceDispatchPolicy
from smart_buildings.baselines.pid_plus import PIDWaterResetPolicy
from smart_buildings.evaluate import (
    create_building_meta_data,
    load_hybrid_environment,
    validate_action,
)
from smart_buildings.smart_control.reward.energy_scale import (
    C_ELECTRICITY_PER_AHU,
    C_NATURAL_GAS_PER_AHU,
)

REPRESENTATIVE_SCENARIOS = [
    ("building_train_1", "atlanta_2"),
    ("building_train_2", "atlanta_3"),
    ("building_train_4", "atlanta_5"),
    ("building_train_5", "atlanta_6"),
    ("building_train_7", "atlanta_8"),
    ("building_train_8", "atlanta_1"),
]

SMOKE_SCENARIOS = [
    ("building_train_8", "atlanta_1"),
    ("building_train_8", "phoenix_4"),
]

OCCUPANCY_SEED = 72001
SMOKE_STEPS = 288

HOUR_BUCKETS = [
    ("00-05h", 0, 5),
    ("05-07h", 5, 7),
    ("07-12h", 7, 12),
    ("12-17h", 12, 17),
    ("17-19h", 17, 19),
    ("19-24h", 19, 24),
]


def _set_occupancy_seed(env, seed: int) -> None:
    occ = env.building.occupancy
    occ._random_state = np.random.RandomState(seed)
    occ._zone_occupants = {}
    occ._occupancy_cache_key = None
    occ._occupancy_cache = {}


def audit_six_buildings() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for building_name, weather_name in REPRESENTATIVE_SCENARIOS:
        scen_dir = Path("smart_buildings/training_scenarios") / building_name / weather_name
        cfg_path = scen_dir / "config.gin"
        env = load_hybrid_environment(cfg_path)
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()

        hbd = HeatBalanceDispatchPolicy(meta, spec)

        # True floor areas from simulator room_dict
        bldg = env.building.simulator.building
        cv_area_m2 = (float(bldg.cv_size_cm) / 100.0) ** 2
        sim_areas = {
            name: len(coords) * cv_area_m2
            for name, coords in bldg.room_dict.items()
            if name not in ("exterior_space", "interior_wall")
        }
        true_area_vec = np.array(
            [sim_areas[z.replace("VAV_", "room_")] for z in hbd.zones],
            dtype=float,
        )
        hbd_area_vec = np.asarray(hbd.area, dtype=float)
        area_diff = np.abs(hbd_area_vec - true_area_vec)
        all_fallback_120 = bool(np.allclose(hbd_area_vec, 120.0))

        # Check zone_map connected components directly
        zm = np.asarray(meta["zone_map"])
        zm_unique = [int(x) for x in np.unique(zm)]

        # Check flow_col normalization and initial observation values
        obs_default, _ = env.reset()
        flow_col_names = [f"{z}_supply_air_flowrate_setpoint" for z in hbd.zones]
        in_obs_norm = [
            "supply_air_flowrate_setpoint" in meta["observation_normalization_metadata"]
        ]
        flow_obs_vals = obs_default[hbd.flow_col]

        # Check num_occupants under occupancy_normalization_constant = 0.0 vs 125.0
        occ_col = meta["observation_field_names"].index("num_occupants")
        env.occupancy_normalization_constant = 0.0
        occ_obs_0 = float(env._get_observation()[occ_col])
        env.occupancy_normalization_constant = 125.0
        occ_obs_125 = float(env._get_observation()[occ_col])
        env.occupancy_normalization_constant = 0.0

        # Check whether HBD _sense() marks sense_dead under 125.0
        hbd_test_125 = HeatBalanceDispatchPolicy(meta, spec)
        obs_125_vec = obs_default.copy()
        obs_125_vec[occ_col] = occ_obs_125
        hbd_test_125._sense(obs_125_vec)

        hbd_test_0 = HeatBalanceDispatchPolicy(meta, spec)
        obs_0_vec = obs_default.copy()
        obs_0_vec[occ_col] = occ_obs_0
        hbd_test_0._sense(obs_0_vec)

        records.append(
            {
                "scenario": f"{building_name}/{weather_name}",
                "V": int(hbd.nz),
                "K": int(hbd.na),
                "num_floors": int(meta["num_floors"]),
                "obs_dim": int(len(meta["observation_field_names"])),
                "n_continuous": int(meta["n_continuous_action"]),
                "n_discrete": int(meta["n_discrete_action"]),
                "expected_continuous": int(3 * hbd.na + 2 + 2 * hbd.nz),
                "expected_discrete": int(hbd.na + 1),
                "zone_map_shape": list(zm.shape),
                "zone_map_unique": zm_unique,
                "true_area_min_m2": float(true_area_vec.min()),
                "true_area_max_m2": float(true_area_vec.max()),
                "true_area_mean_m2": float(true_area_vec.mean()),
                "hbd_area_min_m2": float(hbd_area_vec.min()),
                "hbd_area_max_m2": float(hbd_area_vec.max()),
                "hbd_area_all_120_fallback": all_fallback_120,
                "hbd_area_max_abs_err_m2": float(area_diff.max()),
                "hbd_area_mean_abs_err_m2": float(area_diff.mean()),
                "flow_col_in_obs_norm": in_obs_norm[0],
                "flow_obs_min": float(flow_obs_vals.min()),
                "flow_obs_max": float(flow_obs_vals.max()),
                "occ_obs_at_norm_0": occ_obs_0,
                "occ_obs_at_norm_125": occ_obs_125,
                "hbd_sense_dead_at_norm_0": bool(hbd_test_0.sense_dead),
                "hbd_sense_dead_at_norm_125": bool(hbd_test_125.sense_dead),
            }
        )
        del env
    return records


def audit_reward_conversion() -> dict[str, Any]:
    cfg_path = Path("smart_buildings/training_scenarios/building_train_8/atlanta_1/config.gin")
    env = load_hybrid_environment(cfg_path)
    rf = env.reward_function
    elec_model = rf._electricity_energy_cost
    gas_model = rf._natural_gas_energy_cost
    dt = 300.0
    w_p = float(rf._productivity_weight)
    w_e = float(rf._energy_cost_weight)
    w_c = float(rf._carbon_emission_weight)
    w_sum = w_p + w_e + w_c
    p_max_usd_hr = float(rf._max_productivity_personhour_usd)
    dev_ref = float(rf._productivity_deviation_ref)

    def marginal_losses_for_k(k_ahu: int, ts_start: pd.Timestamp) -> dict[str, float]:
        ts_end = ts_start + pd.Timedelta(seconds=dt)
        e_den = C_ELECTRICITY_PER_AHU * k_ahu
        g_den = C_NATURAL_GAS_PER_AHU * k_ahu

        max_e_cost = elec_model.cost(ts_start, ts_end, e_den)
        max_g_cost = gas_model.cost(ts_start, ts_end, g_den)
        max_e_carb = elec_model.carbon(ts_start, ts_end, e_den)
        max_g_carb = gas_model.carbon(ts_start, ts_end, g_den)

        # Marginal reward loss per 1 W electricity and 1 W gas
        e_cost_per_w = elec_model.cost(ts_start, ts_end, 1.0)
        g_cost_per_w = gas_model.cost(ts_start, ts_end, 1.0)
        e_carb_per_w = elec_model.carbon(ts_start, ts_end, 1.0)
        g_carb_per_w = gas_model.carbon(ts_start, ts_end, 1.0)

        loss_per_w_elec = (
            w_e * (e_cost_per_w / (max_e_cost + max_g_cost))
            + w_c * (e_carb_per_w / (max_e_carb + max_g_carb))
        ) / w_sum
        loss_per_w_gas = (
            w_e * (g_cost_per_w / (max_e_cost + max_g_cost))
            + w_c * (g_carb_per_w / (max_e_carb + max_g_carb))
        ) / w_sum

        return {
            "loss_per_w_elec": float(loss_per_w_elec),
            "loss_per_w_gas": float(loss_per_w_gas),
            "electric_weight_in_gas_w": float(loss_per_w_elec / loss_per_w_gas),
        }

    # Sweep hours on a weekday in Jan (2023-01-23, Mon) and Jul (2023-07-17, Mon) and Weekend Jan (2023-01-22, Sun)
    weekday_jan_weights = [
        marginal_losses_for_k(3, pd.Timestamp(f"2023-01-23 {h:02d}:00"))["electric_weight_in_gas_w"]
        for h in range(24)
    ]
    weekday_jul_weights = [
        marginal_losses_for_k(3, pd.Timestamp(f"2023-07-17 {h:02d}:00"))["electric_weight_in_gas_w"]
        for h in range(24)
    ]
    weekend_jan_weights = [
        marginal_losses_for_k(3, pd.Timestamp(f"2023-01-22 {h:02d}:00"))["electric_weight_in_gas_w"]
        for h in range(24)
    ]

    # Marginal comfort value (1 zone-K deviation within 5 K) in equivalent gas Watts
    # Note: for N_total occupants and 1 zone having occ_z people, 1 K deviation loses
    # (w_p / w_sum) * (occ_z / N_total) * (1 / dev_ref)
    comfort_equiv_table = []
    sample_ts = pd.Timestamp("2023-01-23 10:00")
    sample_loss_gas_k3 = marginal_losses_for_k(3, sample_ts)["loss_per_w_gas"]
    for k_ahu, v_zones in [(3, 30), (4, 36), (4, 39), (6, 54), (8, 79), (9, 85)]:
        g_loss = marginal_losses_for_k(k_ahu, sample_ts)["loss_per_w_gas"]
        for total_occ, label in [(2 * v_zones, "full_2_per_zone"), (10, "late_10_occ"), (2, "last_2_occ")]:
            # Assume 2 occupants in the deviating zone (capped at total_occ)
            occ_z = min(2.0, float(total_occ))
            comfort_loss_per_zone_k = (w_p / w_sum) * (occ_z / total_occ) * (1.0 / dev_ref)
            equiv_gas_w = comfort_loss_per_zone_k / g_loss
            comfort_equiv_table.append(
                {
                    "K": k_ahu,
                    "V": v_zones,
                    "regime": label,
                    "total_occ": total_occ,
                    "zone_occ": occ_z,
                    "equiv_gas_w_per_zone_k": float(equiv_gas_w),
                    "ratio_to_hbd_30000": float(equiv_gas_w / 30000.0),
                }
            )

    del env
    return {
        "weights": {"productivity": w_p, "energy": w_e, "carbon": w_c},
        "productivity_deviation_ref_k": dev_ref,
        "max_productivity_personhour_usd": p_max_usd_hr,
        "electric_weight_weekday_jan_min_max": [float(min(weekday_jan_weights)), float(max(weekday_jan_weights))],
        "electric_weight_weekday_jul_min_max": [float(min(weekday_jul_weights)), float(max(weekday_jul_weights))],
        "electric_weight_weekend_jan_min_max": [float(min(weekend_jan_weights)), float(max(weekend_jan_weights))],
        "sample_loss_per_w_gas_k3_jan10": float(sample_loss_gas_k3),
        "comfort_equiv_gas_w_examples": comfort_equiv_table,
    }


def _bucket_for_hour(hour: int) -> str:
    for label, lo, hi in HOUR_BUCKETS:
        if lo <= hour < hi:
            return label
    return "19-24h"


def run_paired_smoke(building_name: str, weather_name: str, num_steps: int = SMOKE_STEPS) -> dict[str, Any]:
    scen_dir = Path("smart_buildings/training_scenarios") / building_name / weather_name
    cfg_path = scen_dir / "config.gin"

    results: dict[str, Any] = {}
    occ_traces: dict[str, list[float]] = {}

    for policy_key, policy_cls in [("pid_water", PIDWaterResetPolicy), ("hbd", HeatBalanceDispatchPolicy)]:
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, OCCUPANCY_SEED)

        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = policy_cls(meta, spec)

        t_start = time.perf_counter()
        obs, _ = env.reset()

        rewards: list[float] = []
        prod_regret_w: list[float] = []
        energy_cost_w: list[float] = []
        carbon_w: list[float] = []
        occ_trace: list[float] = []
        hourly_loss: dict[str, float] = {label: 0.0 for label, _, _ in HOUR_BUCKETS}
        policy_times: list[float] = []
        env_times: list[float] = []

        for _ in range(num_steps):
            ts_before = env.building.current_timestamp
            local_ts = env.current_local_timestamp
            hour = int(local_ts.hour)

            tp0 = time.perf_counter()
            raw_act = policy.get_action(obs)
            act = validate_action(raw_act, spec)
            tp1 = time.perf_counter()
            policy_times.append(tp1 - tp0)

            cont = act["continuous_action"]
            disc = act["discrete_action"]
            assert cont.dtype == np.float32 and np.all(np.isfinite(cont))
            assert np.all(cont >= -1.0001) and np.all(cont <= 1.0001)
            assert disc.dtype == np.int32 and np.all(np.isin(disc, [0, 1]))

            te0 = time.perf_counter()
            obs, reward, terminated, truncated, _ = env.step(act)
            te1 = time.perf_counter()
            env_times.append(te1 - te0)

            # Query reward_response for component breakdown (read-only on current step)
            _, rr = env.get_reward_info_and_response()
            r_val = float(reward)
            rewards.append(r_val)
            prod_regret_w.append(0.6 * float(rr.normalized_productivity_regret))
            energy_cost_w.append(-0.2 * float(rr.normalized_energy_cost))
            carbon_w.append(-0.2 * float(rr.normalized_carbon_emission))
            occ_trace.append(float(rr.total_occupancy))
            hourly_loss[_bucket_for_hour(hour)] += abs(r_val)

            if terminated or truncated:
                break

        wall_s = time.perf_counter() - t_start
        total_r = float(np.sum(rewards))
        total_abs_r = float(np.sum(np.abs(rewards)))
        mean_r = float(np.mean(rewards))

        rec: dict[str, Any] = {
            "steps": len(rewards),
            "total_reward": total_r,
            "mean_reward": mean_r,
            "smoke_mae_to_0": float(abs(mean_r)),
            "components_sum": {
                "comfort_0.6": float(np.sum(prod_regret_w)),
                "energy_0.2": float(np.sum(energy_cost_w)),
                "carbon_0.2": float(np.sum(carbon_w)),
            },
            "hourly_abs_reward": hourly_loss,
            "hourly_share_pct": {
                k: (100.0 * v / total_abs_r if total_abs_r > 0 else 0.0)
                for k, v in hourly_loss.items()
            },
            "wall_time_s": float(wall_s),
            "policy_ms_per_step": float(1000.0 * np.mean(policy_times)),
            "env_ms_per_step": float(1000.0 * np.mean(env_times)),
        }
        if policy_key == "hbd":
            rec["hbd_stats"] = {k: float(v) if isinstance(v, (int, float, np.floating)) else v for k, v in policy.stats.items()}
            rec["hbd_guarded_steps"] = int(policy.stats.get("guarded_steps", 0))
            rec["hbd_sense_dead"] = bool(policy.sense_dead)
            assert rec["hbd_guarded_steps"] == 0, f"HBD had guarded steps: {rec['hbd_guarded_steps']}"

        results[policy_key] = rec
        occ_traces[policy_key] = occ_trace
        del env

    # Verify identical occupancy trajectory across paired policies
    max_occ_diff = float(np.max(np.abs(np.array(occ_traces["pid_water"]) - np.array(occ_traces["hbd"]))))
    assert max_occ_diff < 1e-6, f"Occupancy trajectory mismatch: {max_occ_diff}"

    delta_pct = (
        100.0 * (results["hbd"]["smoke_mae_to_0"] - results["pid_water"]["smoke_mae_to_0"])
        / results["pid_water"]["smoke_mae_to_0"]
    )
    return {
        "scenario": f"{building_name}/{weather_name}",
        "occupancy_seed": OCCUPANCY_SEED,
        "occupancy_max_diff": max_occ_diff,
        "hbd_vs_pid_water_pct": float(delta_pct),
        "policies": results,
    }


def main() -> None:
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        print("=== 1. Auditing 6 training buildings ===")
        six_b = audit_six_buildings()
        for r in six_b:
            print(
                f"  {r['scenario']:26s} V={r['V']:2d} K={r['K']} floors={r['num_floors']} "
                f"obs={r['obs_dim']} cont={r['n_continuous']} disc={r['n_discrete']} "
                f"area_err_max={r['hbd_area_max_abs_err_m2']:.3f}m2 fallback={r['hbd_area_all_120_fallback']} "
                f"flow_norm={r['flow_col_in_obs_norm']} sense_dead(0/125)={r['hbd_sense_dead_at_norm_0']}/{r['hbd_sense_dead_at_norm_125']}"
            )

        print("\n=== 2. Auditing reward conversion rates ===")
        reward_audit = audit_reward_conversion()
        print("  Weekday Jan ELECTRIC_WEIGHT range:", reward_audit["electric_weight_weekday_jan_min_max"])
        print("  Weekday Jul ELECTRIC_WEIGHT range:", reward_audit["electric_weight_weekday_jul_min_max"])
        print("  Weekend Jan ELECTRIC_WEIGHT range:", reward_audit["electric_weight_weekend_jan_min_max"])

        print("\n=== 3. Running paired 288-step smoke tests ===")
        smoke_runs = []
        for b_name, w_name in SMOKE_SCENARIOS:
            res = run_paired_smoke(b_name, w_name, SMOKE_STEPS)
            smoke_runs.append(res)
            p_pid = res["policies"]["pid_water"]
            p_hbd = res["policies"]["hbd"]
            print(
                f"  {res['scenario']:26s} | pid_water={p_pid['smoke_mae_to_0']:.6f} ({p_pid['wall_time_s']:.1f}s) "
                f"| hbd={p_hbd['smoke_mae_to_0']:.6f} ({p_hbd['wall_time_s']:.1f}s) "
                f"| diff={res['hbd_vs_pid_water_pct']:+.2f}% | guarded={p_hbd['hbd_guarded_steps']}"
            )
    finally:
        os.chdir(orig_cwd)

    out_dir = REPO_ROOT / "experiments" / "phase0"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "smoke_summary.json"
    payload = {
        "six_buildings": six_b,
        "reward_audit": reward_audit,
        "smoke_runs": smoke_runs,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved audit JSON to {out_path}")


if __name__ == "__main__":
    main()
