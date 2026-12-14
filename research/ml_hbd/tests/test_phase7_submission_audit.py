"""Phase 7 submission audit & cross-building parity tests for kaggle_submission/hbd-value-v3.ipynb."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
NOTEBOOK_PATH = REPO_ROOT / "kaggle_submission" / "hbd-value-v3.ipynb"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from research.policies.hbd_value_policy import HBDValueDeployPolicy
from tests.test_submission_v3 import _load_isolated_submission_policy


def _set_occupancy_seed(env, seed: int) -> None:
    occ = env.building.occupancy
    occ._random_state = np.random.RandomState(seed)
    occ._zone_occupants = {}
    occ._occupancy_cache_key = None
    occ._occupancy_cache = {}


def test_v3_notebook_structure_license_and_offline_contracts() -> None:
    assert NOTEBOOK_PATH.exists(), f"Missing submission notebook: {NOTEBOOK_PATH}"
    nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    assert int(nb["nbformat"]) == 4

    markdown_text = "\n".join(
        "".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "markdown"
    )
    assert "Apache License" in markdown_text
    assert "nmindui" in markdown_text

    all_code: list[str] = []
    banned_tokens = (
        "from research.",
        "import research",
        "import sklearn",
        "from sklearn",
        "import torch",
        "from torch",
        "import requests",
        "from requests",
        "import urllib",
        "from urllib",
        "import http.client",
    )
    for idx, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        assert cell.get("outputs", []) == [], f"Code cell {idx} should not store pre-executed outputs"
        src = "".join(cell["source"])
        ast.parse(src, filename=f"cell_{idx}.py")
        for tok in banned_tokens:
            assert tok not in src, f"Forbidden token {tok!r} in cell {idx}"
        all_code.append(src)

    combined = "\n".join(all_code)
    assert "SmartBuildingsInferenceServer(SubmissionPolicy).run(" in combined
    assert "GEOMETRY_PRIOR_V1_SPEC" in combined
    assert "VALUE_MODEL_V1_SPEC" in combined


@pytest.mark.parametrize(
    ("building", "weather"),
    [
        ("building_train_1", "atlanta_2"),
        ("building_train_2", "atlanta_3"),
        ("building_train_4", "atlanta_5"),
        ("building_train_5", "atlanta_6"),
        ("building_train_7", "atlanta_8"),
        ("building_train_8", "atlanta_1"),
    ],
)
def test_v3_notebook_parity_across_all_six_buildings(building: str, weather: str) -> None:
    from smart_buildings.evaluate import (
        create_building_meta_data,
        initialize_policy,
        load_hybrid_environment,
        validate_action,
    )
    submission_policy_cls = _load_isolated_submission_policy()
    orig_cwd = Path.cwd()
    try:
        os.chdir(STARTER_KIT_DIR)
        scen_dir = STARTER_KIT_DIR / "smart_buildings" / "training_scenarios" / building / weather
        cfg_path = scen_dir / "config.gin"

        # Reference rollout
        env_ref = load_hybrid_environment(cfg_path)
        env_ref.metrics_path = None
        env_ref.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env_ref, 72001)
        meta_ref = create_building_meta_data(env_ref, scen_dir)
        spec_ref = env_ref.action_spec()
        pol_ref = initialize_policy(HBDValueDeployPolicy, meta_ref, spec_ref)

        # Isolated notebook rollout
        env_nb = load_hybrid_environment(cfg_path)
        env_nb.metrics_path = None
        env_nb.occupancy_normalization_constant = 0.0
        _set_occupancy_seed(env_nb, 72001)
        meta_nb = create_building_meta_data(env_nb, scen_dir)
        spec_nb = env_nb.action_spec()
        pol_nb = initialize_policy(submission_policy_cls, meta_nb, spec_nb)

        obs_ref, _ = env_ref.reset()
        obs_nb, _ = env_nb.reset()

        max_cont_diff = 0.0
        nb_times: list[float] = []
        for _ in range(12):
            act_ref = pol_ref.get_action(obs_ref)
            t0 = time.perf_counter()
            act_nb = pol_nb.get_action(obs_nb)
            nb_times.append((time.perf_counter() - t0) * 1000.0)

            validate_action(act_ref, spec_ref)
            validate_action(act_nb, spec_nb)

            diff = float(np.max(np.abs(act_nb["continuous_action"] - act_ref["continuous_action"])))
            max_cont_diff = max(max_cont_diff, diff)
            assert np.array_equal(act_nb["discrete_action"], act_ref["discrete_action"])

            obs_ref, _, term_r, trunc_r, _ = env_ref.step(act_ref)
            obs_nb, _, term_n, trunc_n, _ = env_nb.step(act_nb)
            if term_r or trunc_r or term_n or trunc_n:
                break

        mean_ms = sum(nb_times) / len(nb_times)
        assert max_cont_diff < 1e-6, f"Parity drift on {building}/{weather}: {max_cont_diff}"
        assert int(pol_nb.stats.get("guarded_steps", 0)) == 0
        assert pol_nb.sense_dead is False
        assert mean_ms < 15.0
    finally:
        os.chdir(orig_cwd)
