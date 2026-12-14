"""Collect FVI value and causal counterfactual shadow-price datasets for Phase 5.

Supports:
  --split train5          : 25 official scenarios (buildings 1,2,4,5,7; strictly excludes b8)
  --split train5_dagger15 : 15 climate-balanced scenarios from train5 for DAgger-FVI Round 1
  --split b8_only         : 5 scenarios of building_train_8 (deployment fit only AFTER gate)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import os
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.policies.hbd_aligned_policy import AlignedCostModel, HBDAlignedPolicy
from research.value.features import (
    OATRollingTracker,
    VALUE_FEATURE_NAMES,
    build_zone_value_features,
    extract_geom_context,
)

TRAIN_BUILDINGS = (
    "building_train_1",
    "building_train_2",
    "building_train_4",
    "building_train_5",
    "building_train_7",
)
CLIMATE_PREFIXES = ("atlanta", "denver", "fairbanks", "phoenix", "singapore")


def _load_scenarios(split: str) -> list[tuple[str, str]]:
    folds_path = REPO_ROOT / "configs" / "validation_folds.yaml"
    with folds_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    official = [(str(item["building"]), str(item["weather"])) for item in cfg["official_30"]]

    if split == "train5":
        return [(b, w) for b, w in official if b in TRAIN_BUILDINGS]
    if split == "b8_only":
        return [(b, w) for b, w in official if b == "building_train_8"]
    if split == "train5_dagger15":
        by_b: dict[str, dict[str, str]] = {b: {} for b in TRAIN_BUILDINGS}
        for b, w in official:
            if b in by_b:
                clim = next(c for c in CLIMATE_PREFIXES if w.startswith(c))
                by_b[b][clim] = w
        selected: list[tuple[str, str]] = []
        for b_idx, b in enumerate(TRAIN_BUILDINGS):
            for offset in range(3):
                clim = CLIMATE_PREFIXES[(b_idx + offset) % len(CLIMATE_PREFIXES)]
                selected.append((b, by_b[b][clim]))
        return selected
    raise ValueError(f"Unknown --split: {split!r}")


def _simulate_twin_cost_to_go(
    init_air: np.ndarray,
    init_mass: np.ndarray,
    fut_oat: np.ndarray,
    fut_nbr: np.ndarray,
    fut_now: np.ndarray,
    fut_we: np.ndarray,
    fut_cw: np.ndarray,
    fut_rel: np.ndarray,
    fut_load: np.ndarray,
    gain: np.ndarray,
    u_ext: np.ndarray,
    k_mass: np.ndarray,
    u_int: np.ndarray,
    area: np.ndarray,
    comfort_lo: float,
    comfort_hi: float,
    gamma: float = 0.97,
    alpha_m: float = 0.022,
) -> np.ndarray:
    """Vectorized 72-step 2-node RC forward twin rollout over (nz,) zones."""
    horizon = fut_oat.shape[0]
    air = init_air.astype(np.float64).copy()
    mass = init_mass.astype(np.float64).copy()
    tie = u_ext + k_mass + u_int
    stiffness = (1.0 + gain * tie) / np.maximum(gain, 1e-9)
    max_q_heat = 120.0 * area
    max_q_cool = 120.0 * area

    total = np.zeros_like(air, dtype=np.float64)
    disc = 1.0
    for h in range(horizon):
        now_h = bool(fut_now[h])
        rel_h = fut_rel[h]
        active_h = now_h & (~rel_h)
        lo_h = np.where(active_h, comfort_lo, comfort_lo - 12.0)
        hi_h = np.where(active_h, comfort_hi, comfort_hi + 10.0)

        oat_h = fut_oat[h]
        pull = fut_load[h] + k_mass * mass + u_ext * oat_h + u_int * fut_nbr[h]
        t_float = (air + gain * pull) / (1.0 + gain * tie)

        need_heat = np.maximum(lo_h - t_float, 0.0) * stiffness
        need_cool = np.maximum(t_float - hi_h, 0.0) * stiffness
        q_heat = np.minimum(need_heat, max_q_heat)
        q_cool = np.minimum(need_cool, max_q_cool)

        air_next = (air + gain * (pull + q_heat - q_cool)) / (1.0 + gain * tie)
        mass = mass + alpha_m * (air_next - mass)
        air = air_next

        we_h = float(fut_we[h])
        cw_h = float(fut_cw[h])
        free_econ = oat_h < (hi_h - 1.0)
        cool_factor = np.where(free_econ, 0.04 * we_h, (0.04 + 1.0 / 3.5) * we_h)
        heat_cost = (1.0 + 0.06 * we_h) * q_heat
        cool_cost = cool_factor * q_cool

        miss = np.maximum(lo_h - air, 0.0) + np.maximum(air - hi_h, 0.0)
        equiv_miss = AlignedCostModel.shortfall_equiv_k(miss)
        comf_cost = np.where(active_h, cw_h * equiv_miss, 0.0)

        step_cost = (heat_cost + cool_cost + comf_cost) / np.maximum(area, 1e-3)
        total += disc * step_cost
        disc *= gamma
    return total


def _build_exploration_policy_class(prior_path: Path, explore: bool, scen_seed: int):
    """Wrap HBDAlignedPolicy with building-specific LOBO prior & comfort-safe exploration."""

    class _CollectorPolicy(HBDAlignedPolicy):
        PRIOR_PATH = prior_path
        USE_ALIGNED_WEIGHTS = True
        USE_CONTINUOUS_DISPATCH = True
        USE_DEMAND_HWS = True

        def reset(self):
            super().reset()
            self._rng = np.random.RandomState(scen_seed)
            self._day_nudge_k = 0.0
            self._morning_flush = False
            self._last_nudge_day = -999

        def _targets(self, obs, estimate, hour, day):
            low, high, now, engaged = super()._targets(obs, estimate, hour, day)
            if not explore:
                return low, high, now, engaged

            day_idx = int(self.k // 288)
            if day_idx != self._last_nudge_day:
                self._last_nudge_day = day_idx
                if self._rng.rand() < 0.40:
                    self._day_nudge_k = float(self._rng.uniform(-0.8, 0.8))
                else:
                    self._day_nudge_k = 0.0
                self._morning_flush = bool(self._rng.rand() < 0.50)

            oat_mean = float(np.mean(self._outside_per_zone(obs)))
            if now and engaged and self._day_nudge_k != 0.0 and 6.0 <= hour < 14.0:
                not_rel = ~self.released
                if self._day_nudge_k < 0.0:
                    target_hi = np.maximum(low + 0.15, high + self._day_nudge_k)
                    high = np.where(not_rel, np.clip(target_hi, self.comfort[0] + 0.15, self.comfort[1] - 0.15), high)
                else:
                    target_lo = np.minimum(high - 0.15, low + self._day_nudge_k)
                    low = np.where(not_rel, np.clip(target_lo, self.comfort[0] + 0.15, self.comfort[1] - 0.15), low)
            elif not now and not engaged and self._morning_flush:
                wait = self._hours_to_start(hour, day)
                ema24 = self._oat_ema if self._oat_ema is not None else oat_mean
                if 0.0 < wait <= 3.0 and oat_mean < 294.5 and ema24 > 290.5:
                    lo_f = np.full(self.nz, self.comfort[0] + 0.30)
                    hi_f = np.full(self.nz, self.comfort[1] + self.SETBACK_WARM)
                    return lo_f, hi_f, now, True
            return low, high, now, engaged

    return _CollectorPolicy


def _load_policy_cls_with_prior(policy_spec: str, prior_path: Path, value_model_path: Path | None):
    import importlib

    mod_name, cls_name = policy_spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    base_cls = getattr(mod, cls_name)

    class _ConfiguredPolicy(base_cls):
        PRIOR_PATH = prior_path
        VALUE_MODEL_PATH = value_model_path

    return _ConfiguredPolicy


def _collect_one_scenario(task: dict[str, Any]) -> dict[str, Any]:
    building = task["building"]
    weather = task["weather"]
    steps = int(task["steps"])
    stride = int(task["stride"])
    horizon = int(task["horizon"])
    gamma = float(task["gamma"])
    seed = int(task["seed"])
    explore = bool(task["explore"])
    policy_spec = task["policy_spec"]
    value_model_path = Path(task["value_model"]) if task["value_model"] else None

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(STARTER_KIT_DIR) not in sys.path:
        sys.path.insert(0, str(STARTER_KIT_DIR))

    from research.eval_runner import _set_occupancy_seed
    from smart_buildings.evaluate import create_building_meta_data, initialize_policy, load_hybrid_environment

    prior_path = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / f"fold_{building}.json"
    if not prior_path.exists():
        raise FileNotFoundError(f"Missing LOBO prior for {building}: {prior_path}")

    scen_seed = seed + abs(hash(f"{building}/{weather}")) % 10000
    if policy_spec:
        pol_cls = _load_policy_cls_with_prior(policy_spec, prior_path, value_model_path)
    else:
        pol_cls = _build_exploration_policy_class(prior_path, explore=explore, scen_seed=scen_seed)

    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / weather
        env = load_hybrid_environment(scen_dir / "config.gin")
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(pol_cls, meta, spec)

        obs, _ = env.reset()
        tracker = OATRollingTracker()
        ext_ratio, corner = extract_geom_context(policy.geom, policy.nz)
        nz = policy.nz
        area = policy.area.astype(np.float64)

        X_all = np.zeros((steps, nz, len(VALUE_FEATURE_NAMES)), dtype=np.float32)
        c_all = np.zeros((steps, nz), dtype=np.float64)
        temp_all = np.zeros((steps, nz), dtype=np.float64)
        mass_all = np.zeros((steps, nz), dtype=np.float64)
        oat_all = np.zeros((steps, nz), dtype=np.float64)
        nbr_all = np.zeros((steps, nz), dtype=np.float64)
        now_all = np.zeros(steps, dtype=bool)
        we_all = np.zeros(steps, dtype=np.float64)
        cw_all = np.zeros(steps, dtype=np.float64)
        rel_all = np.zeros((steps, nz), dtype=bool)
        load_all = np.zeros((steps, nz), dtype=np.float64)
        gain_all = np.zeros((steps, nz), dtype=np.float64)
        u_ext_all = np.zeros((steps, nz), dtype=np.float64)
        k_mass_all = np.zeros((steps, nz), dtype=np.float64)
        u_int_all = np.zeros((steps, nz), dtype=np.float64)

        for k in range(steps):
            obs_arr = np.asarray(obs, dtype=np.float64).reshape(-1)
            oat_z = policy._outside_per_zone(obs_arr)
            ema24, trend6, swing24 = tracker.update(float(np.mean(oat_z)))

            act = policy.get_action(obs_arr)
            est = policy._current_estimate.copy() if policy._current_estimate is not None else policy._zone_temperatures(obs_arr)
            mass_now = policy.mass.copy() if policy.mass is not None else est.copy()
            gain = policy.observer.gain.copy()
            u_ext, k_mass, u_int = policy.observer.conductances()
            rel = policy.released.copy()
            now_flag = bool(policy._step_now)
            hour = float(policy._step_hour)
            day = policy._step_day
            wait = float(policy._hours_to_start(hour, day))

            X_step = build_zone_value_features(
                temp=est,
                mass=mass_now,
                comfort=policy.comfort,
                oat_z=oat_z,
                oat_ema24=ema24,
                oat_trend6=trend6,
                oat_swing24=swing24,
                now_flag=now_flag,
                wait_hours=wait,
                hour=hour,
                day=day,
                day_end=policy.day_end,
                n_ahus=policy.na,
                gain=gain,
                u_ext=u_ext,
                k_mass=k_mass,
                u_int=u_int,
                area=area,
                ext_perim_ratio=ext_ratio,
                is_corner=corner,
                released=rel,
                current_occ=policy._current_occ,
                peak_occ=policy.peak,
                elec_weight_now=policy._step_elec_weight,
            )

            next_obs, _, terminated, truncated, _ = env.step(act)
            _, rr = env.get_reward_info_and_response()
            next_temps = policy._zone_temperatures(np.asarray(next_obs, dtype=np.float64).reshape(-1))

            # Reconstruct exact per-zone realized cost in gas-W / m2
            cond, sup, deliv, _, _ = policy.applied[-1]
            water_t = float(policy._step_water)
            w_e = float(policy._step_elec_weight)
            c_w = float(policy._step_comfort_w)
            mixed = policy._step_hour  # unused; derive airflow/fan/chiller/pump cleanly from policy & action
            ahu_elec_z = np.zeros(nz, dtype=np.float64)
            for a_idx, group in enumerate(policy.members):
                if not group.size:
                    continue
                disc_on = bool(act["discrete_action"][a_idx] > 0)
                if not disc_on:
                    continue
                p_info = policy.act_norm.get(f"{policy.ahus[a_idx]}_supply_air_static_pressure_setpoint", {})
                p_lo = float(p_info.get("min_native_value", 0.0))
                p_hi = float(p_info.get("max_native_value", 2000.0))
                p_norm = float(act["continuous_action"][policy.pressure_slot[a_idx]])
                p_val = max(p_lo + (p_norm + 1.0) * 0.5 * (p_hi - p_lo), policy.PRESSURE_FLOOR)
                r_norm = float(act["continuous_action"][policy.recirc_slot[a_idx]])
                r_val = float(np.clip((r_norm + 1.0) * 0.5, 0.0, policy.RECIRCULATION_CAP))
                g_grp = cond[group]
                air_grp = g_grp.sum()
                t_back = float(np.sum(policy.last_flow[group] * est[group]) / max(np.sum(policy.last_flow[group]), 1e-9))
                t_mix = r_val * t_back + (1.0 - r_val) * float(oat_z[group[0]])
                fan_tot = air_grp / policy.AIR_WK * p_val / policy.FAN_EFFICIENCY * (2.0 - r_val)
                chil_tot = float(np.sum(g_grp * np.maximum(t_mix - sup[group], 0.0))) / policy.COOLING_COP
                share = g_grp / max(float(air_grp), 1e-9)
                ahu_elec_z[group] = (fan_tot + chil_tot) * share

            lift_z = np.maximum(water_t - sup, 1.0)
            want_z = deliv / (policy.COIL_WK * lift_z)
            p_bar = float(np.clip(np.max(want_z) ** 2 * 1.03, 0.0, 20.0)) if np.any(deliv > 1.0) else 0.0
            pump_tot = (float(np.sum(want_z)) * 0.108 / 3600.0) * (p_bar * 1.0e5) / policy.PUMP_EFFICIENCY
            pump_z = pump_tot * (want_z / max(float(np.sum(want_z)), 1e-9))

            active_z = now_flag & (~rel) & (float(rr.total_occupancy) > 0.0)
            lo_act = np.where(active_z, policy.comfort[0], policy.comfort[0] - 12.0)
            hi_act = np.where(active_z, policy.comfort[1], policy.comfort[1] + 10.0)
            miss_z = np.maximum(lo_act - next_temps, 0.0) + np.maximum(next_temps - hi_act, 0.0)
            comf_z = np.where(active_z, c_w * AlignedCostModel.shortfall_equiv_k(miss_z), 0.0)
            c_step_z = (w_e * (ahu_elec_z + pump_z) + deliv + comf_z) / np.maximum(area, 1e-3)

            X_all[k] = X_step.astype(np.float32)
            c_all[k] = c_step_z
            temp_all[k] = est
            mass_all[k] = mass_now
            oat_all[k] = oat_z
            nbr_all[k] = policy._nbr_weights @ est
            now_all[k] = now_flag
            we_all[k] = w_e
            cw_all[k] = c_w
            rel_all[k] = rel
            load_all[k] = policy.observer.load + (policy.observer.mode_step if now_flag else 0.0)
            gain_all[k] = gain
            u_ext_all[k] = u_ext
            k_mass_all[k] = k_mass
            u_int_all[k] = u_int

            obs = next_obs
            if terminated or truncated:
                break

        max_k = steps - horizon - 1
        sample_ks = np.arange(12, max_k, stride, dtype=np.int32)
        n_samp = sample_ks.size
        n_rows = n_samp * nz

        X_out = np.zeros((n_rows, len(VALUE_FEATURE_NAMES)), dtype=np.float32)
        next_X_out = np.zeros((n_rows, len(VALUE_FEATURE_NAMES)), dtype=np.float32)
        y_mc_out = np.zeros(n_rows, dtype=np.float32)
        c1_out = np.zeros(n_rows, dtype=np.float32)
        lam_cf_out = np.zeros(n_rows, dtype=np.float32)
        climate_name = next((c for c in CLIMATE_PREFIXES if weather.startswith(c)), weather)

        gammas = np.power(gamma, np.arange(horizon, dtype=np.float64))
        for i, k in enumerate(sample_ks):
            s = i * nz
            e = s + nz
            X_out[s:e] = X_all[k]
            next_X_out[s:e] = X_all[k + 1]
            c1_out[s:e] = c_all[k].astype(np.float32)
            y_mc_out[s:e] = (gammas @ c_all[k : k + horizon]).astype(np.float32)

            j_plus = _simulate_twin_cost_to_go(
                init_air=temp_all[k] + 0.5,
                init_mass=mass_all[k] + 0.022 * 0.5,
                fut_oat=oat_all[k : k + horizon],
                fut_nbr=nbr_all[k : k + horizon],
                fut_now=now_all[k : k + horizon],
                fut_we=we_all[k : k + horizon],
                fut_cw=cw_all[k : k + horizon],
                fut_rel=rel_all[k : k + horizon],
                fut_load=load_all[k : k + horizon],
                gain=gain_all[k],
                u_ext=u_ext_all[k],
                k_mass=k_mass_all[k],
                u_int=u_int_all[k],
                area=area,
                comfort_lo=float(policy.comfort[0]),
                comfort_hi=float(policy.comfort[1]),
                gamma=gamma,
            )
            j_minus = _simulate_twin_cost_to_go(
                init_air=temp_all[k] - 0.5,
                init_mass=mass_all[k] - 0.022 * 0.5,
                fut_oat=oat_all[k : k + horizon],
                fut_nbr=nbr_all[k : k + horizon],
                fut_now=now_all[k : k + horizon],
                fut_we=we_all[k : k + horizon],
                fut_cw=cw_all[k : k + horizon],
                fut_rel=rel_all[k : k + horizon],
                fut_load=load_all[k : k + horizon],
                gain=gain_all[k],
                u_ext=u_ext_all[k],
                k_mass=k_mass_all[k],
                u_int=u_int_all[k],
                area=area,
                comfort_lo=float(policy.comfort[0]),
                comfort_hi=float(policy.comfort[1]),
                gamma=gamma,
            )
            lam_cf_out[s:e] = (j_plus - j_minus).astype(np.float32)

        return {
            "building": building,
            "weather": weather,
            "climate": climate_name,
            "X": X_out,
            "next_X": next_X_out,
            "c_step": c1_out,
            "y_mc": y_mc_out,
            "lambda_cf": lam_cf_out,
            "guarded_steps": int(policy.stats.get("guarded_steps", 0)),
        }
    finally:
        os.chdir(orig_cwd)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["train5", "train5_dagger15", "b8_only"], required=True)
    parser.add_argument("--steps", type=int, default=864)
    parser.add_argument("--stride", type=int, default=3)
    parser.add_argument("--horizon", type=int, default=72)
    parser.add_argument("--gamma", type=float, default=0.97)
    parser.add_argument("--seed", type=int, default=72001)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--explore", action="store_true")
    parser.add_argument("--policy-spec", type=str, default="")
    parser.add_argument("--value-model", type=str, default="")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    scenarios = _load_scenarios(args.split)
    tasks = [
        {
            "building": b,
            "weather": w,
            "steps": args.steps,
            "stride": args.stride,
            "horizon": args.horizon,
            "gamma": args.gamma,
            "seed": args.seed,
            "explore": args.explore,
            "policy_spec": args.policy_spec,
            "value_model": args.value_model,
        }
        for b, w in scenarios
    ]

    t0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(_collect_one_scenario, t): t for t in tasks}
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            print(
                f"  collected {res['building']}/{res['weather']} "
                f"rows={res['X'].shape[0]} "
                f"y_mc_mean={float(np.mean(res['y_mc'])):7.1f} "
                f"lam_mean={float(np.mean(res['lambda_cf'])):+6.2f} "
                f"grd={res['guarded_steps']}",
                flush=True,
            )

    results.sort(key=lambda r: (r["building"], r["weather"]))
    X = np.vstack([r["X"] for r in results])
    next_X = np.vstack([r["next_X"] for r in results])
    c_step = np.concatenate([r["c_step"] for r in results])
    y_mc = np.concatenate([r["y_mc"] for r in results])
    lambda_cf = np.concatenate([r["lambda_cf"] for r in results])
    buildings = np.concatenate([np.full(r["X"].shape[0], r["building"]) for r in results])
    climates = np.concatenate([np.full(r["X"].shape[0], r["climate"]) for r in results])
    episodes = np.concatenate(
        [np.full(r["X"].shape[0], f"{r['building']}/{r['weather']}") for r in results]
    )

    assert np.all(np.isfinite(X)), "Non-finite values in X"
    assert np.all(np.isfinite(y_mc)), "Non-finite values in y_mc"
    assert np.all(np.isfinite(lambda_cf)), "Non-finite values in lambda_cf"

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.out,
        feature_names=np.array(VALUE_FEATURE_NAMES),
        X=X,
        next_X=next_X,
        c_step=c_step,
        y_mc=y_mc,
        lambda_cf=lambda_cf,
        buildings=buildings,
        climates=climates,
        episodes=episodes,
        gamma=np.float64(args.gamma),
        horizon=np.int32(args.horizon),
    )
    print(f"Saved {X.shape[0]} rows -> {args.out} in {time.perf_counter() - t0:.1f}s")
    for c in CLIMATE_PREFIXES:
        mask = climates == c
        if np.any(mask):
            lc = lambda_cf[mask]
            ym = y_mc[mask]
            print(
                f"  climate={c:10s} n={int(mask.sum()):6d} "
                f"y_mc[mean={ym.mean():6.1f}, p5={np.percentile(ym,5):5.1f}, p95={np.percentile(ym,95):6.1f}] "
                f"lam_cf[mean={lc.mean():+6.2f}, p5={np.percentile(lc,5):+6.2f}, p95={np.percentile(lc,95):+6.2f}]"
            )


if __name__ == "__main__":
    main()
