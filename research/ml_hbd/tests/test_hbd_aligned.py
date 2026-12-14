"""Unit and derivative parity tests for Phase 4 AlignedCostModel & HBDAlignedPolicy."""

from __future__ import annotations

import copy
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

from research.policies.hbd_aligned_policy import (
    AlignedCostModel,
    HBDAlignedContFoldB8Policy,
    HBDAlignedDeployPolicy,
    HBDAlignedFullFoldB8Policy,
    HBDAlignedHWSOnlyFoldB8Policy,
    HBDAlignedWeightsFoldB8Policy,
)


def _load_env_meta_obs(building: str, scenario: str):
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    scenario_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / scenario
    prev_cwd = os.getcwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env = load_hybrid_environment(scenario_dir / "config.gin")
        env.occupancy_normalization_constant = 0.0
        obs, _ = env.reset()
    finally:
        os.chdir(prev_cwd)
    meta = create_building_meta_data(env, scenario_dir)
    return env, meta, obs


def test_shortfall_equiv_k_piecewise_and_quadratic_tail():
    miss = np.array([0.0, 2.5, 5.0, 10.0, 15.0])
    got = AlignedCostModel.shortfall_equiv_k(miss)
    expected = np.array([0.0, 2.5, 5.0, 10.0, 25.0])
    np.testing.assert_allclose(got, expected, rtol=1e-9, atol=1e-9)


def test_aligned_cost_model_exact_derivative_parity_with_simulator():
    env, meta, _ = _load_env_meta_obs("building_train_8", "atlanta_1")
    rf = env.reward_function
    ri_base = env.get_reward_info()

    # Probe weekday 14:00 UTC (same clock passed to hod_sin/cos and reward start_time).
    import pandas as pd

    t0 = pd.Timestamp("2023-01-23 14:00:00", tz="UTC")
    t1 = t0 + pd.Timedelta(seconds=300)

    def _eval_with_power(elec_w: float, gas_w: float, dt_k: float = 0.0):
        ri = copy.deepcopy(ri_base)
        ri.start_timestamp.seconds = int(t0.timestamp())
        ri.end_timestamp.seconds = int(t1.timestamp())
        ahids = list(ri.air_handler_reward_infos.keys())
        bids = list(ri.boiler_reward_infos.keys())
        for ahid in ahids:
            ri.air_handler_reward_infos[ahid].blower_electrical_energy_rate = 0.0
            ri.air_handler_reward_infos[ahid].air_conditioning_electrical_energy_rate = 0.0
        ri.air_handler_reward_infos[ahids[0]].blower_electrical_energy_rate = elec_w
        for bid in bids:
            ri.boiler_reward_infos[bid].pump_electrical_energy_rate = 0.0
            ri.boiler_reward_infos[bid].natural_gas_heating_energy_rate = 0.0
        ri.boiler_reward_infos[bids[0]].natural_gas_heating_energy_rate = gas_w
        # Set uniform occupancy = 1.0 across all zones so total_occupancy = nz cleanly
        for z in ri.zone_reward_infos.values():
            z.average_occupancy = 1.0
            z.zone_air_temperature = z.heating_setpoint_temperature + 0.5
        if dt_k > 0.0:
            first_z = next(iter(ri.zone_reward_infos.values()))
            first_z.zone_air_temperature = first_z.heating_setpoint_temperature - dt_k
        return float(rf.compute_reward(ri).agent_reward_value)

    r0 = _eval_with_power(0.0, 0.0, 0.0)
    w_elec_sim = (r0 - _eval_with_power(1000.0, 0.0, 0.0)) / 1000.0
    w_gas_sim = (r0 - _eval_with_power(0.0, 1000.0, 0.0)) / 1000.0
    nz = len(ri_base.zone_reward_infos)
    w_comf_sim = (r0 - _eval_with_power(0.0, 0.0, 1.0)) * nz  # building-wide total occ

    # Month 1 (Jan) gas price = 9.02 $/Mcf; K = len(meta["ahu_zone_assignments"]) = 3
    n_ahus = len(meta["ahu_zone_assignments"])
    w_e_mod, w_g_mod, ew_mod, cw_mod = AlignedCostModel.marginal_weights(14.0, 0, n_ahus=n_ahus, gas_price_mcf=9.02)
    assert abs(w_e_mod - w_elec_sim) / w_elec_sim < 1e-4
    assert abs(w_g_mod - w_gas_sim) / w_gas_sim < 1e-4
    assert abs(ew_mod - (w_elec_sim / w_gas_sim)) < 1e-4
    assert abs(cw_mod - (w_comf_sim / w_gas_sim)) / cw_mod < 1e-4

    # Default mean gas price (runtime without month observation) stays within 8% of Jan extreme
    _, _, ew_mean, cw_mean = AlignedCostModel.marginal_weights(14.0, 0, n_ahus=n_ahus)
    assert abs(ew_mean - (w_elec_sim / w_gas_sim)) / (w_elec_sim / w_gas_sim) < 0.08
    assert abs(cw_mean - (w_comf_sim / w_gas_sim)) / (w_comf_sim / w_gas_sim) < 0.04


@pytest.mark.parametrize(
    "building,scenario,policy_cls",
    [
        ("building_train_8", "atlanta_1", HBDAlignedWeightsFoldB8Policy),
        ("building_train_8", "fairbanks_8", HBDAlignedContFoldB8Policy),
        ("building_train_8", "phoenix_4", HBDAlignedHWSOnlyFoldB8Policy),
        ("building_train_8", "fairbanks_8", HBDAlignedFullFoldB8Policy),
        ("building_train_2", "fairbanks_2", HBDAlignedDeployPolicy),
    ],
)
def test_aligned_policy_rollout_contracts(building, scenario, policy_cls):
    env, meta, obs = _load_env_meta_obs(building, scenario)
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
    assert ms_per_step < 5.0, f"Policy too slow ({ms_per_step:.2f} ms/step)"
