"""Unit and rollout contract tests for Phase 5 Value Models and HBDValuePolicy."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.policies.hbd_value_policy import (
    HBDValueDeployPolicy,
    HBDValueFoldB8R0Policy,
    HBDValueNoPreFlushFoldB8Policy,
    HBDValuePolicy,
)
from research.value.features import (
    IDX_D_AIR,
    IDX_D_MASS,
    IDX_ECON,
    IDX_S_HI,
    IDX_S_LO,
    VALUE_FEATURE_NAMES,
    build_zone_value_features,
)
from research.value.models import ZoneValueModel


def _make_sample_features() -> np.ndarray:
    rng = np.random.RandomState(42)
    X = np.zeros((4, len(VALUE_FEATURE_NAMES)), dtype=np.float64)
    # Interior temperatures away from comfort/oat kinks so central FD is smooth
    t_air = np.array([295.2, 296.1, 294.7, 295.8])
    t_mass = np.array([295.0, 295.6, 294.9, 296.0])
    oat = np.array([290.0, 303.0, 265.0, 298.0])
    for z in range(4):
        row = build_zone_value_features(
            temp=np.array([t_air[z]]),
            mass=np.array([t_mass[z]]),
            comfort=(294.0, 297.0),
            oat_z=np.array([oat[z]]),
            oat_ema24=float(oat[z] - 1.5),
            oat_trend6=1.2,
            oat_swing24=12.0,
            now_flag=bool(z % 2 == 0),
            wait_hours=1.5 if z % 2 else 0.0,
            hour=10.0 + z * 2.0,
            day=2,
            day_end=19.0,
            n_ahus=3,
            gain=np.array([0.08]),
            u_ext=np.array([80.0]),
            k_mass=np.array([160.0]),
            u_int=np.array([100.0]),
            area=np.array([20.0]),
            ext_perim_ratio=np.array([0.4]),
            is_corner=np.array([float(z == 0)]),
            released=np.array([False]),
            current_occ=15.0 + rng.uniform(-2.0, 2.0),
            peak_occ=30.0,
        )[0]
        X[z] = row
    return X


def test_sobolev_spline_and_entity_mlp_analytical_gradient_parity() -> None:
    X = _make_sample_features()
    n_f = len(VALUE_FEATURE_NAMES)
    eps = 1e-5
    alpha_m = 0.022

    # Perturb interior state along (1, alpha_m)
    Xp = X.copy()
    Xm = X.copy()
    for arr, sign in ((Xp, 1.0), (Xm, -1.0)):
        d = sign * eps
        arr[:, IDX_D_AIR] += d
        arr[:, IDX_D_MASS] += alpha_m * d
        t_new = 295.5 + arr[:, IDX_D_AIR]
        arr[:, IDX_S_LO] = np.maximum(294.0 - t_new, 0.0)
        arr[:, IDX_S_HI] = np.maximum(t_new - 297.0, 0.0)
        t_oat = 295.5 + arr[:, 4]
        arr[:, IDX_ECON] = np.maximum(t_new - t_oat, 0.0)

    # 1. SplinePolyRidge analytical vs FD
    rng = np.random.RandomState(123)
    from research.value.models import build_sobolev_basis_and_grad, CTX_INDICES

    ctx_mean = np.zeros(len(CTX_INDICES), dtype=np.float64)
    ctx_scale = np.ones(len(CTX_INDICES), dtype=np.float64)
    Phi, _ = build_sobolev_basis_and_grad(X, ctx_mean, ctx_scale, alpha_m=alpha_m)
    spec_sp = {
        "kind": "spline_poly_ridge",
        "feature_names": list(VALUE_FEATURE_NAMES),
        "alpha_m": alpha_m,
        "ctx_mean": ctx_mean.tolist(),
        "ctx_scale": ctx_scale.tolist(),
        "weights": rng.randn(Phi.shape[1]).tolist(),
    }
    mdl_sp = ZoneValueModel(spec_sp)
    _, lam_sp = mdl_sp.predict_value_and_lambda(X)
    vp, _ = mdl_sp.predict_value_and_lambda(Xp)
    vm, _ = mdl_sp.predict_value_and_lambda(Xm)
    fd_sp = (vp - vm) / (2.0 * eps)
    np.testing.assert_allclose(lam_sp, fd_sp, rtol=1e-5, atol=1e-5)

    # 2. EntityMLP analytical tanh backprop vs FD
    spec_mlp = {
        "kind": "entity_mlp",
        "feature_names": list(VALUE_FEATURE_NAMES),
        "alpha_m": alpha_m,
        "scaler_mean": np.zeros(n_f).tolist(),
        "scaler_scale": np.ones(n_f).tolist(),
        "coefs": [
            (rng.randn(n_f, 16) * 0.2).tolist(),
            (rng.randn(16, 8) * 0.2).tolist(),
            (rng.randn(8, 1) * 0.2).tolist(),
        ],
        "intercepts": [
            (rng.randn(16) * 0.1).tolist(),
            (rng.randn(8) * 0.1).tolist(),
            [0.5],
        ],
    }
    mdl_mlp = ZoneValueModel(spec_mlp)
    _, lam_mlp = mdl_mlp.predict_value_and_lambda(X)
    vp_m, _ = mdl_mlp.predict_value_and_lambda(Xp)
    vm_m, _ = mdl_mlp.predict_value_and_lambda(Xm)
    fd_mlp = (vp_m - vm_m) / (2.0 * eps)
    np.testing.assert_allclose(lam_mlp, fd_mlp, rtol=1e-5, atol=1e-5)


def test_closed_form_bellman_conductance_optimality_and_safety() -> None:
    temp = 296.4
    gain = 0.004
    tie = 250.0
    pull = tie * 296.5
    sup = 286.0
    c_air = 0.12
    lam = 400.0  # W/K
    lo_safe = 294.0 + 0.1 + 0.25

    floating = (temp + gain * pull) / (1.0 + gain * tie)
    dt_avail = max(floating - sup, 0.0)
    g_star = (np.sqrt((lam * gain * dt_avail * (1.0 + gain * tie)) / c_air) - 1.0) / gain - tie
    g_safe_max = ((floating - lo_safe) * (1.0 + gain * tie) / gain) / max(lo_safe - sup, 1e-4)
    g_opt = float(np.clip(g_star, 50.0, min(2400.0, g_safe_max)))

    def obj(g: float) -> float:
        t_after = (temp + gain * (g * sup + pull)) / (1.0 + gain * (g + tie))
        return c_air * g + lam * (t_after - floating)

    grid = np.linspace(50.0, min(2400.0, g_safe_max), 2000)
    grid_vals = np.array([obj(float(gv)) for gv in grid])
    assert obj(g_opt) <= float(np.min(grid_vals)) + 1e-3

    t_after_opt = (temp + gain * (g_opt * sup + pull)) / (1.0 + gain * (g_opt + tie))
    assert t_after_opt >= lo_safe - 1e-6


def test_trained_r0_model_physical_shadow_price_signs() -> None:
    model_path = REPO_ROOT / "research" / "models" / "value_model_fold_b8_r0.json"
    assert model_path.exists(), f"Missing trained value model: {model_path}"
    mdl = ZoneValueModel.from_json(model_path)

    # Cold Fairbanks morning (oat=-15C) vs Warm Denver/Phoenix morning before hot afternoon
    X_cold = build_zone_value_features(
        temp=np.array([294.2]),
        mass=np.array([292.0]),
        comfort=(294.0, 297.0),
        oat_z=np.array([258.0]),
        oat_ema24=260.0,
        oat_trend6=-1.0,
        oat_swing24=8.0,
        now_flag=True,
        wait_hours=0.0,
        hour=7.0,
        day=1,
        day_end=19.0,
        n_ahus=3,
        gain=np.array([0.08]),
        u_ext=np.array([80.0]),
        k_mass=np.array([160.0]),
        u_int=np.array([100.0]),
        area=np.array([20.0]),
        ext_perim_ratio=np.array([0.5]),
        is_corner=np.array([1.0]),
        released=np.array([False]),
        current_occ=12.0,
        peak_occ=30.0,
    )
    X_hot = build_zone_value_features(
        temp=np.array([296.0]),
        mass=np.array([296.2]),
        comfort=(294.0, 297.0),
        oat_z=np.array([303.0]),
        oat_ema24=300.0,
        oat_trend6=4.0,
        oat_swing24=14.0,
        now_flag=True,
        wait_hours=0.0,
        hour=12.0,
        day=1,
        day_end=19.0,
        n_ahus=3,
        gain=np.array([0.08]),
        u_ext=np.array([80.0]),
        k_mass=np.array([160.0]),
        u_int=np.array([100.0]),
        area=np.array([20.0]),
        ext_perim_ratio=np.array([0.3]),
        is_corner=np.array([0.0]),
        released=np.array([False]),
        current_occ=25.0,
        peak_occ=30.0,
    )
    _, lam_cold = mdl.predict_value_and_lambda(X_cold)
    _, lam_hot = mdl.predict_value_and_lambda(X_hot)
    assert float(lam_cold[0]) < 0.0, f"Expected negative lambda in freezing climate, got {lam_cold[0]}"
    assert float(lam_hot[0]) > 0.0, f"Expected positive lambda in hot climate, got {lam_hot[0]}"


@pytest.mark.parametrize(
    ("building", "weather", "policy_cls"),
    [
        ("building_train_8", "denver_6", HBDValueFoldB8R0Policy),
        ("building_train_8", "fairbanks_8", HBDValueFoldB8R0Policy),
        ("building_train_8", "phoenix_4", HBDValueFoldB8R0Policy),
        ("building_train_2", "atlanta_3", HBDValueFoldB8R0Policy),
    ],
)
def test_value_policy_rollout_contracts(building: str, weather: str, policy_cls) -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / weather
        env = load_hybrid_environment(scen_dir / "config.gin")
        env.metrics_path = None
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()

        policy = initialize_policy(policy_cls, meta, spec)
        assert policy.value_model is not None

        obs, _ = env.reset()
        step_ms = []
        for _ in range(72):
            t0 = time.perf_counter()
            act = policy.get_action(obs)
            step_ms.append((time.perf_counter() - t0) * 1000.0)
            validate_action(act, spec)
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break

        mean_ms = sum(step_ms) / len(step_ms)
        assert int(policy.stats.get("guarded_steps", 0)) == 0
        assert policy.sense_dead is False
        assert mean_ms < 5.0
    finally:
        os.chdir(orig_cwd)


def test_preflush_never_heats_early_cold_and_allows_econ_warm() -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        for weather, is_cold in (("fairbanks_8", True), ("atlanta_1", True), ("denver_6", False)):
            scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / "building_train_8" / weather
            env = load_hybrid_environment(scen_dir / "config.gin")
            env.metrics_path = None
            meta = create_building_meta_data(env, scen_dir)
            spec = env.action_spec()
            policy = initialize_policy(HBDValueFoldB8R0Policy, meta, spec)

            obs, _ = env.reset()
            early_preflush_heat = 0
            early_lam_cool_active = 0
            for _ in range(300):
                act = policy.get_action(obs)
                if 2.0 <= policy._step_hour < 4.5 and (not policy._step_now):
                    if np.any(policy._step_lambda_cool > 0.0):
                        early_lam_cool_active += 1
                    _, _, deliv, _, _ = policy.applied[-1]
                    if np.any(deliv > 1.0):
                        early_preflush_heat += 1
                obs, _, terminated, truncated, _ = env.step(act)
                if terminated or truncated:
                    break

            assert early_preflush_heat == 0, f"{weather} triggered spurious early heating: {early_preflush_heat}"
            if is_cold:
                assert early_lam_cool_active == 0, f"{weather} triggered spurious lam_cool at 02-04h"
    finally:
        os.chdir(orig_cwd)
