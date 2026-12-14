"""Phase 6 Explainability Diagnostics: Permutation Feature Importance, Ridge Prior Weights,
and Day-2 Physical Trajectory Trace (lambda_z(t), 2D RLS beta_ext/beta_int, Economizer).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.features.geometry import extract_building_geometry
from research.policies.hbd_value_policy import HBDValueDeployPolicy
from research.value.features import build_zone_value_features
from research.value.models import ZoneValueModel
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


def compute_permutation_importance(n_repeats: int = 5) -> dict[str, Any]:
    """5-repeat Permutation Feature Importance across all 25 causal features on value_dataset_r0_b8."""
    vpath = REPO_ROOT / "research" / "models" / "value_model_v1.json"
    dpath = REPO_ROOT / "experiments" / "phase5" / "value_dataset_r0_b8.npz"
    model = ZoneValueModel.from_json(vpath)
    data = np.load(dpath)

    X = np.asarray(data["X"], dtype=np.float64)
    lambda_cf = np.asarray(data["lambda_cf"], dtype=np.float64)
    y_mc = np.asarray(data["y_mc"], dtype=np.float64)
    feat_names = [str(f) for f in data["feature_names"]]

    base_val, base_lam = model.predict_value_and_lambda(X)
    base_lam_mae = float(np.mean(np.abs(base_lam - lambda_cf)))
    base_val_mae = float(np.mean(np.abs(base_val - y_mc)))

    rows: list[dict[str, Any]] = []
    X_perm = X.copy()
    for j, fname in enumerate(feat_names):
        lam_deltas: list[float] = []
        val_deltas: list[float] = []
        orig_col = X[:, j].copy()
        for rep in range(n_repeats):
            rng = np.random.RandomState(73001 + rep * 100 + j)
            perm_idx = rng.permutation(X.shape[0])
            X_perm[:, j] = orig_col[perm_idx]
            p_val, p_lam = model.predict_value_and_lambda(X_perm)
            lam_deltas.append(float(np.mean(np.abs(p_lam - lambda_cf))) - base_lam_mae)
            val_deltas.append(float(np.mean(np.abs(p_val - y_mc))) - base_val_mae)
        X_perm[:, j] = orig_col
        rows.append(
            {
                "feature": fname,
                "lam_mae_delta_mean": float(np.mean(lam_deltas)),
                "lam_mae_delta_std": float(np.std(lam_deltas)),
                "val_mae_delta_mean": float(np.mean(val_deltas)),
                "val_mae_delta_std": float(np.std(val_deltas)),
            }
        )

    rows.sort(key=lambda r: r["lam_mae_delta_mean"], reverse=True)
    return {
        "dataset_rows": int(X.shape[0]),
        "n_repeats": int(n_repeats),
        "baseline_lam_mae": base_lam_mae,
        "baseline_val_mae": base_val_mae,
        "features_ranked_by_lam_mae": rows,
    }


def extract_geometry_prior_weights() -> dict[str, Any]:
    """Extract standardized Ridge coefficients and top-6 drivers for all 5 physical targets."""
    gpath = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    spec = json.loads(gpath.read_text(encoding="utf-8"))
    feature_names = list(spec["feature_names"])
    targets_order = ["cap_j_per_m2k", "u_ext_per_m", "u_int_per_m", "k_mass_per_m2", "q_mode_w_per_m2"]

    out: dict[str, Any] = {"feature_names": feature_names, "targets": {}}
    for tgt in targets_order:
        tspec = spec["targets"][tgt]
        kind = str(tspec["kind"])
        entry: dict[str, Any] = {"kind": kind}
        if kind == "ridge_linear":
            coefs = [float(c) for c in tspec["coef"]]
            pairs = [
                {"feature": fn, "coef": w, "abs_coef": abs(w)}
                for fn, w in zip(feature_names, coefs)
            ]
            pairs.sort(key=lambda r: r["abs_coef"], reverse=True)
            entry["intercept"] = float(tspec["intercept"])
            entry["all_coefs"] = {fn: w for fn, w in zip(feature_names, coefs)}
            entry["top6_by_abs"] = pairs[:6]
        else:
            entry["value"] = float(tspec.get("value", 0.0))
            entry["top6_by_abs"] = []
        out["targets"][tgt] = entry
    return out


def trace_day2_ood_rollout(seed: int = 73001, total_steps: int = 576) -> dict[str, Any]:
    """Run a 576-step (2-day) rollout on warmest OOD minneapolis scenario and trace Day 2 (steps 288..576)."""
    manifest_path = REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "ood_eval_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    minn_rows = [r for r in manifest["scenarios"] if str(r["weather"]).startswith("minneapolis")]
    target_row = max(minn_rows, key=lambda r: float(r["oat_max_c"]))
    scen_name = str(target_row["scenario"])

    orig_cwd = Path.cwd()
    trace_day2: list[dict[str, Any]] = []
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = REPO_ROOT / "experiments" / "ood_scenarios" / "eval_suite" / "scenarios" / scen_name
        cfg_path = scen_dir / "config.gin"
        env = load_hybrid_environment(cfg_path)
        env.metrics_path = None
        env.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env, seed)

        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)
        geom = extract_building_geometry(meta)

        obs, _ = env.reset()
        corner_mask = np.asarray(policy._is_corner > 0.5, dtype=bool)
        if np.any(geom.is_interior > 0.5):
            interior_mask = np.asarray(geom.is_interior > 0.5, dtype=bool)
        else:
            interior_mask = ~corner_mask
        if not np.any(corner_mask):
            corner_mask = np.asarray(geom.ext_wall_length_m > np.median(geom.ext_wall_length_m), dtype=bool)

        free_econ_steps = 0
        total_day2_steps = 0
        ahu_on_day2_steps = 0

        for step_idx in range(total_steps):
            sim_ts = env.building.current_timestamp
            if sim_ts.tz is None:
                local_ts = sim_ts.tz_localize(env.time_zone, nonexistent="shift_forward", ambiguous=True)
            else:
                local_ts = sim_ts.tz_convert(env.time_zone)
            hour_local = float(local_ts.hour + local_ts.minute / 60.0)

            act = policy.get_action(obs)
            validate_action(act, spec)

            # Evaluate raw per-zone value & shadow price from current causal features
            obs_arr = np.asarray(obs, dtype=float).reshape(-1)
            estimate = policy.debug[0] if policy.debug is not None else obs_arr[policy.temp_col]
            mass_vec = policy.mass if policy.mass is not None else estimate
            u_ext, k_mass, u_int = policy.observer.conductances()
            ema24, trend6, swing24 = policy._step_oat_stats
            now_flag = bool(obs_arr[policy.now_col] > 0.5) if policy.now_col is not None else True
            wait_h = policy._hours_to_start(hour_local, int(local_ts.dayofweek))
            X_cur = build_zone_value_features(
                temp=estimate,
                mass=mass_vec,
                comfort=policy.comfort,
                oat_z=policy._step_oat_z,
                oat_ema24=ema24,
                oat_trend6=trend6,
                oat_swing24=swing24,
                now_flag=now_flag,
                wait_hours=wait_h,
                hour=hour_local,
                day=int(local_ts.dayofweek),
                day_end=policy.day_end,
                n_ahus=policy.na,
                gain=policy.observer.gain,
                u_ext=u_ext,
                k_mass=k_mass,
                u_int=u_int,
                area=policy.area,
                ext_perim_ratio=policy._ext_perim_ratio,
                is_corner=policy._is_corner,
                released=policy.released,
                current_occ=policy._current_occ,
                peak_occ=policy.peak,
                elec_weight_now=policy._step_elec_weight,
            )
            _, lam_raw_m2 = policy.value_model.predict_value_and_lambda(X_cur)
            lam_cool_m2 = policy._step_lambda_cool / np.maximum(policy.area, 1e-6)

            disc = act["discrete_action"]
            ahu_any_on = bool(np.any(disc[: policy.na] > 0))
            oat_mean_c = float(np.mean(policy._step_oat_z) - 273.15)
            temp_mean_c = float(np.mean(estimate) - 273.15)

            recirc_vals = []
            for a_idx in range(policy.na):
                slot = policy.recirc_slot[a_idx]
                key = f"{policy.ahus[a_idx]}_recirculation_percentage_command"
                info = policy.act_norm.get(key, {})
                lo = float(info.get("min_native_value", 0.0))
                hi = float(info.get("max_native_value", 1.0))
                nlo = float(info.get("min_normalized_value", -1.0))
                nhi = float(info.get("max_normalized_value", 1.0))
                norm_val = float(act["continuous_action"][slot])
                native = lo + (norm_val - nlo) * (hi - lo) / max(nhi - nlo, 1e-9)
                recirc_vals.append(float(np.clip(native, lo, hi)))
            mean_recirc = float(np.mean(recirc_vals)) if recirc_vals else 1.0
            coil_total_w = float(np.sum(policy.applied[-1][2])) if policy.applied else 0.0
            supply_mean_c = float(np.mean(policy.applied[-1][1]) - 273.15) if policy.applied else temp_mean_c

            is_free_econ = bool(
                ahu_any_on
                and coil_total_w <= 1.0
                and mean_recirc < 0.95
                and oat_mean_c < temp_mean_c - 0.5
                and supply_mean_c >= oat_mean_c - 0.5
            )

            if step_idx >= 288:
                total_day2_steps += 1
                if ahu_any_on:
                    ahu_on_day2_steps += 1
                if is_free_econ:
                    free_econ_steps += 1
                trace_day2.append(
                    {
                        "step": int(step_idx),
                        "day2_step": int(step_idx - 288),
                        "hour_local": hour_local,
                        "oat_c": oat_mean_c,
                        "temp_mean_c": temp_mean_c,
                        "corner_temp_c": float(np.mean(estimate[corner_mask]) - 273.15),
                        "interior_temp_c": float(np.mean(estimate[interior_mask]) - 273.15),
                        "corner_lam_raw": float(np.mean(lam_raw_m2[corner_mask])),
                        "interior_lam_raw": float(np.mean(lam_raw_m2[interior_mask])),
                        "corner_lam_cool_m2": float(np.mean(lam_cool_m2[corner_mask])),
                        "interior_lam_cool_m2": float(np.mean(lam_cool_m2[interior_mask])),
                        "mean_lambda_m2": float(policy._step_mean_lambda_m2),
                        "beta_ext": float(policy.observer.beta[0]),
                        "beta_int": float(policy.observer.beta[1]),
                        "sigma_mean": float(np.sqrt(np.mean(policy.observer.rms_sq))),
                        "mean_recirc": mean_recirc,
                        "coil_total_w": coil_total_w,
                        "ahu_any_on": ahu_any_on,
                        "is_free_econ": is_free_econ,
                    }
                )

            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
    finally:
        os.chdir(orig_cwd)

    return {
        "scenario": scen_name,
        "seed": int(seed),
        "total_steps": int(total_steps),
        "corner_zones_count": int(np.sum(corner_mask)),
        "interior_zones_count": int(np.sum(interior_mask)),
        "day2_summary": {
            "steps": total_day2_steps,
            "ahu_on_hours": float(ahu_on_day2_steps * 5.0 / 60.0),
            "free_economizer_hours": float(free_econ_steps * 5.0 / 60.0),
            "corner_lam_raw_mean": float(np.mean([r["corner_lam_raw"] for r in trace_day2])),
            "interior_lam_raw_mean": float(np.mean([r["interior_lam_raw"] for r in trace_day2])),
            "corner_lam_cool_mean": float(np.mean([r["corner_lam_cool_m2"] for r in trace_day2])),
            "interior_lam_cool_mean": float(np.mean([r["interior_lam_cool_m2"] for r in trace_day2])),
            "beta_ext_start": float(trace_day2[0]["beta_ext"]),
            "beta_ext_end": float(trace_day2[-1]["beta_ext"]),
            "beta_int_start": float(trace_day2[0]["beta_int"]),
            "beta_int_end": float(trace_day2[-1]["beta_int"]),
        },
        "day2_trace": trace_day2,
    }


def main() -> None:
    out_path = REPO_ROOT / "experiments" / "phase6" / "explainability_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print("1/3 Computing 5-repeat permutation feature importance on value_model_v1.json...")
    perm = compute_permutation_importance(n_repeats=5)
    print(f"    baseline lam_mae={perm['baseline_lam_mae']:.5f}, val_mae={perm['baseline_val_mae']:.5f}")
    for row in perm["features_ranked_by_lam_mae"][:8]:
        print(
            f"    {row['feature']:24s} d_lam_mae={row['lam_mae_delta_mean']:+.5f} (+/-{row['lam_mae_delta_std']:.5f}) "
            f"d_val_mae={row['val_mae_delta_mean']:+.5f}"
        )

    print("\n2/3 Extracting standardized Ridge coefficients from geometry_prior_v1.json...")
    geom_weights = extract_geometry_prior_weights()
    for tgt, info in geom_weights["targets"].items():
        top_str = ", ".join(f"{r['feature']}={r['coef']:+.3f}" for r in info["top6_by_abs"][:3])
        print(f"    {tgt:16s} ({info['kind']:12s}): {top_str}")

    print("\n3/3 Running 576-step Day-2 explainability trace on warmest OOD minneapolis scenario...")
    day2 = trace_day2_ood_rollout(seed=73001, total_steps=576)
    s = day2["day2_summary"]
    print(
        f"    {day2['scenario']} | free_econ={s['free_economizer_hours']:.2f}h (AHU on={s['ahu_on_hours']:.2f}h) | "
        f"corner_lam_raw={s['corner_lam_raw_mean']:.3f} vs interior_lam_raw={s['interior_lam_raw_mean']:.3f} | "
        f"beta_ext: {s['beta_ext_start']:.3f}->{s['beta_ext_end']:.3f}, "
        f"beta_int: {s['beta_int_start']:.3f}->{s['beta_int_end']:.3f}"
    )

    payload = {
        "permutation_importance": perm,
        "geometry_prior_weights": geom_weights,
        "day2_ood_trace": day2,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved explainability summary -> {out_path}")


if __name__ == "__main__":
    main()
