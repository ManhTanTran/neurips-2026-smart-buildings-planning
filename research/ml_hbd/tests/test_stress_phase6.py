"""Deterministic fault-injection stress tests for Phase 6 (HBDValueDeployPolicy)."""

from __future__ import annotations

import copy
import os
from pathlib import Path
import sys

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.policies.hbd_value_policy import HBDValueDeployPolicy


def _setup_denver():
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / "building_train_8" / "denver_6"
    env = load_hybrid_environment(scen_dir / "config.gin")
    env.metrics_path = None
    meta = create_building_meta_data(env, scen_dir)
    spec = env.action_spec()
    return env, meta, spec


def test_stress_nan_temp_and_oat_injection() -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env, meta, spec = _setup_denver()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)
        rng = np.random.RandomState(73001)
        obs, _ = env.reset()

        oat_cols = [c for c in policy.outside_col if c is not None]
        temp_cols = policy.temp_col.tolist()

        for _ in range(72):
            corrupted = np.asarray(obs, dtype=np.float64).copy()
            for col in temp_cols + oat_cols:
                if rng.rand() < 0.05:
                    corrupted[col] = np.nan
            act = policy.get_action(corrupted)
            validate_action(act, spec)
            assert np.all(np.isfinite(act["continuous_action"]))
            assert np.all(np.abs(act["continuous_action"]) <= 1.0001)
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
    finally:
        os.chdir(orig_cwd)


def test_stress_corrupt_occupancy_sensor_latches_sense_dead() -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env, meta, spec = _setup_denver()
        policy = initialize_policy(HBDValueDeployPolicy, meta, spec)
        assert policy.count_col is not None
        obs, _ = env.reset()
        corrupt_vals = [np.nan, -5.0, 3.7]

        for k in range(72):
            obs_in = np.asarray(obs, dtype=np.float64).copy()
            if 10 <= k < 20:
                obs_in[policy.count_col] = corrupt_vals[(k - 10) % len(corrupt_vals)]
            act = policy.get_action(obs_in)
            validate_action(act, spec)
            if k >= 15:
                assert policy.sense_dead is True
                assert not np.any(policy.released)
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
        assert policy.sense_dead is True
    finally:
        os.chdir(orig_cwd)


def test_stress_missing_zone_map_uses_graceful_fallback() -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        env, meta, spec = _setup_denver()
        meta_no_map = copy.deepcopy(meta)
        meta_no_map.pop("zone_map", None)
        meta_no_map.pop("floor_plan", None)

        policy = initialize_policy(HBDValueDeployPolicy, meta_no_map, spec)
        assert policy.geom.used_fallback is True
        assert policy.value_model is not None

        obs, _ = env.reset()
        for _ in range(72):
            act = policy.get_action(obs)
            validate_action(act, spec)
            obs, _, terminated, truncated, _ = env.step(act)
            if terminated or truncated:
                break
        assert int(policy.stats.get("guarded_steps", 0)) == 0
    finally:
        os.chdir(orig_cwd)
