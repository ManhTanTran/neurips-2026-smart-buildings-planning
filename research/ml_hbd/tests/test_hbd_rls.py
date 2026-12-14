"""Unit and contract tests for AdaptiveRLSObserver and HBDRLSPolicy variants."""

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

from research.policies.hbd_rls_policy import (
    AdaptiveRLSObserver,
    GeometryPriorModel,
    HBDRLSFoldB8Policy,
    HBDRLSNoPriorPolicy,
    HBDRLSPolicy,
    HBDRLSRiskFoldB8Policy,
)


def _load_meta_and_obs(building: str, scenario: str):
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    scenario_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / scenario
    cfg_path = scenario_dir / "config.gin"
    prev_cwd = os.getcwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env = load_hybrid_environment(cfg_path)
        env.occupancy_normalization_constant = 0.0
        obs, _ = env.reset()
    finally:
        os.chdir(prev_cwd)
    meta = create_building_meta_data(env, scenario_dir)
    return env, meta, obs


def test_geometry_prior_predicts_finite_positive_targets():
    from research.features.geometry import extract_building_geometry

    _, meta, _ = _load_meta_and_obs("building_train_8", "atlanta_1")
    geom = extract_building_geometry(meta)
    prior = GeometryPriorModel.from_json(
        REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"
    )
    preds = prior.predict(geom)
    assert set(preds.keys()) == {
        "cap_j_per_m2k",
        "u_ext_per_m",
        "u_int_per_m",
        "k_mass_per_m2",
        "q_mode_w_per_m2",
    }
    for k, arr in preds.items():
        assert arr.shape == (geom.area_m2.size,), k
        assert np.all(np.isfinite(arr)), k
        assert np.all(arr > 0.0), k


def test_adaptive_rls_observer_convergence_synthetic():
    rng = np.random.RandomState(42)
    nz = 12
    area = np.full(nz, 100.0)
    ext_len = np.array([10.0 if i < 8 else 0.0 for i in range(nz)])
    int_len = np.full(nz, 15.0)
    nbr_w = np.full((nz, nz), 1.0 / (nz - 1))
    np.fill_diagonal(nbr_w, 0.0)

    prior = {
        "cap_j_per_m2k": np.full(nz, 3620.0),
        "u_ext_per_m": np.full(nz, 4.5),
        "u_int_per_m": np.full(nz, 4.5),
        "k_mass_per_m2": np.full(nz, 8.0),
        "q_mode_w_per_m2": np.full(nz, 8.0),
    }
    obs_model = AdaptiveRLSObserver(area, ext_len, int_len, nbr_w, prior_preds=prior)

    # Simulate true system with beta_ext=1.8, k_mass=8.0, beta_int=1.4, q_base=2.0*area, q_mode=8.0*area.
    g = 300.0 / (3620.0 * area)
    u_ext_true = 1.8 * 4.5 * ext_len
    k_mass_true = 8.0 * area
    u_int_true = 1.4 * 4.5 * int_len
    T = np.full(nz, 294.0)
    T_mass = T.copy()
    for step in range(300):
        T_oat = np.full(nz, 275.0 + 12.0 * np.sin(step / 24.0))
        G = rng.uniform(50.0, 250.0, size=nz)
        T_sup = rng.uniform(288.0, 304.0, size=nz)
        coil = rng.uniform(0.0, 1500.0, size=nz)
        T_mass = T_mass + 0.022 * (T - T_mass)
        tie = u_ext_true + k_mass_true + u_int_true
        pull = u_ext_true * T_oat + k_mass_true * T_mass + u_int_true * (nbr_w @ T) + 2.0 * area + 8.0 * area
        T_next = (T + g * (coil + G * T_sup + pull)) / (1.0 + g * (G + tie))
        obs_model.observe(
            reading=T_next,
            conductance=G,
            supply=T_sup,
            coil=coil,
            now_flag=True,
            outside_zone=T_oat,
            changed_mode=False,
            occ_count=0.0,
        )
        T = T_next

    assert obs_model.beta.shape == (2,)
    assert np.all(np.isfinite(obs_model.beta))
    assert obs_model.beta[0] > 1.4  # adapted upward toward 1.8
    assert obs_model.n_rls_updates > 200


@pytest.mark.parametrize(
    "building,scenario,policy_cls",
    [
        ("building_train_8", "atlanta_1", HBDRLSFoldB8Policy),
        ("building_train_8", "fairbanks_8", HBDRLSRiskFoldB8Policy),
        ("building_train_8", "phoenix_4", HBDRLSNoPriorPolicy),
        ("building_train_2", "fairbanks_2", HBDRLSPolicy),
    ],
)
def test_policy_rollout_contracts_and_latency(building, scenario, policy_cls):
    env, meta, obs = _load_meta_and_obs(building, scenario)
    policy = policy_cls(meta)

    n_steps = 40
    policy_s = 0.0
    for _ in range(n_steps):
        t0 = time.perf_counter()
        action = policy.get_action(obs)
        policy_s += time.perf_counter() - t0
        c = action["continuous_action"]
        d = action["discrete_action"]
        assert c.dtype == np.float32
        assert d.dtype == np.int32
        assert np.all(np.isfinite(c))
        assert np.all((c >= -1.0 - 1e-6) & (c <= 1.0 + 1e-6))
        assert set(np.unique(d).tolist()).issubset({0, 1})
        obs, _, terminated, truncated, _ = env.step(action)
        if terminated or truncated:
            break
    ms_per_step = policy_s * 1000.0 / n_steps

    assert policy.stats.get("guarded_steps", 0) == 0
    assert not policy.sense_dead
    assert np.all(np.isfinite(policy.observer.beta))
    assert ms_per_step < 4.0, f"Policy too slow ({ms_per_step:.2f} ms/step)"


def test_policy_only_latency_v85():
    _, meta, obs = _load_meta_and_obs("building_train_2", "fairbanks_2")
    policy = HBDRLSPolicy(meta)
    # Warm up 5 steps then measure 100 pure get_action calls.
    for _ in range(5):
        policy.get_action(obs)
    t0 = time.perf_counter()
    for _ in range(100):
        policy.get_action(obs)
    ms_per_step = (time.perf_counter() - t0) * 1000.0 / 100.0
    assert ms_per_step < 4.0, f"Too slow on V=85 zones: {ms_per_step:.2f} ms/step"
