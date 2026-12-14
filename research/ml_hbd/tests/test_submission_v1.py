"""Tests that kaggle_submission/hbd-rls-v1.ipynb executes cleanly in complete isolation."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
NOTEBOOK_PATH = REPO_ROOT / "kaggle_submission" / "hbd-rls-v1.ipynb"


def _load_isolated_policy_cls():
    assert NOTEBOOK_PATH.exists(), f"Missing notebook: {NOTEBOOK_PATH}"
    nb = json.load(NOTEBOOK_PATH.open("r", encoding="utf-8"))
    core_sources = []
    for cell in nb["cells"]:
        if cell.get("cell_type") != "code":
            continue
        tags = cell.get("metadata", {}).get("tags", [])
        if "policy_core" in tags:
            core_sources.append("".join(cell["source"]))
    assert len(core_sources) >= 4

    # Execute in fresh namespace with json/Path available and NO research.* imports.
    ns: dict = {"json": json, "Path": Path}
    full_code = "\n\n".join(core_sources)
    assert "from research." not in full_code
    exec(compile(full_code, str(NOTEBOOK_PATH), "exec"), ns, ns)
    return ns["HBDRLSRiskPolicy"]


@pytest.mark.parametrize(
    "building,scenario",
    [
        ("building_train_8", "atlanta_1"),
        ("building_train_2", "fairbanks_2"),
    ],
)
def test_v1_notebook_isolated_rollout(building: str, scenario: str):
    if str(STARTER_KIT_DIR) not in sys.path:
        sys.path.insert(0, str(STARTER_KIT_DIR))
    from smart_buildings.evaluate import create_building_meta_data, load_hybrid_environment

    PolicyCls = _load_isolated_policy_cls()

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
    policy = PolicyCls(meta)

    assert policy._prior_preds is not None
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
    assert ms_per_step < 4.0, f"Notebook policy too slow: {ms_per_step:.2f} ms/step"
