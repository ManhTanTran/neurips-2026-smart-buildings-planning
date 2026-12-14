"""Isolated pure-NumPy verification tests for offline Phase 5 Kaggle v3 notebook."""

from __future__ import annotations

import importlib.abc
import json
import os
from pathlib import Path
import sys
import time
import types

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
STARTER_KIT_DIR = REPO_ROOT.parents[1] / "starter-kit"
NOTEBOOK_PATH = REPO_ROOT / "kaggle_submission" / "hbd-value-v3.ipynb"

if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))



class _BlockForbiddenFinder(importlib.abc.MetaPathFinder):
    """Block local `research` imports and heavy ML libraries (`sklearn`, `torch`) at runtime."""

    FORBIDDEN_PREFIXES = ("research", "sklearn", "torch")

    def find_spec(self, fullname, path, target=None):
        root = fullname.split(".", 1)[0]
        if root in self.FORBIDDEN_PREFIXES:
            raise ImportError(f"Blocked forbidden runtime import in standalone v3 notebook: {fullname}")
        return None


def _load_isolated_submission_policy():
    assert NOTEBOOK_PATH.exists(), f"Missing generated notebook: {NOTEBOOK_PATH}"
    nb = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))

    markdown_text = "\n".join(
        "".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "markdown"
    )
    assert "Apache License" in markdown_text
    assert "nmindui" in markdown_text

    code_sources = [
        (cell.get("metadata", {}).get("tags", []), "".join(cell["source"]))
        for cell in nb["cells"]
        if cell["cell_type"] == "code"
    ]
    for tags, src in code_sources:
        for banned in ("from research.", "import research", "import sklearn", "from sklearn", "import torch", "from torch"):
            assert banned not in src, f"Unexpected {banned!r} in cell {tags}"

    fake_pkg = types.ModuleType("kaggle_evaluation")
    fake_srv_mod = types.ModuleType("kaggle_evaluation.smart_buildings_inference_server")

    class _BasePolicy:
        pass

    class _DummyServer:
        def __init__(self, policy_cls):
            self.policy_cls = policy_cls

        def run(self, competition_data_folder=None):
            return competition_data_folder

    fake_srv_mod.Policy = _BasePolicy
    fake_srv_mod.SmartBuildingsInferenceServer = _DummyServer
    fake_pkg.smart_buildings_inference_server = fake_srv_mod

    saved_forbidden = {
        k: v
        for k, v in sys.modules.items()
        if k.split(".", 1)[0] in _BlockForbiddenFinder.FORBIDDEN_PREFIXES
    }
    saved_kaggle = {
        k: v for k, v in sys.modules.items() if k == "kaggle_evaluation" or k.startswith("kaggle_evaluation.")
    }
    blocker = _BlockForbiddenFinder()

    try:
        for k in saved_forbidden:
            sys.modules.pop(k, None)
        sys.modules["kaggle_evaluation"] = fake_pkg
        sys.modules["kaggle_evaluation.smart_buildings_inference_server"] = fake_srv_mod
        sys.meta_path.insert(0, blocker)

        ns: dict[str, object] = {}
        for tags, src in code_sources:
            if "kaggle_setup" in tags or "kaggle_server" in tags:
                continue
            exec(compile(src, f"nb:{tags}", "exec"), ns)

        assert "SubmissionPolicy" in ns
        assert "GEOMETRY_PRIOR_V1_SPEC" in ns
        assert "VALUE_MODEL_V1_SPEC" in ns
        return ns["SubmissionPolicy"]
    finally:
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        for k in list(sys.modules):
            if k == "kaggle_evaluation" or k.startswith("kaggle_evaluation."):
                sys.modules.pop(k, None)
        sys.modules.update(saved_kaggle)
        sys.modules.update(saved_forbidden)


@pytest.mark.parametrize(
    ("building", "weather"),
    [
        ("building_train_8", "denver_6"),
        ("building_train_2", "fairbanks_2"),
    ],
)
def test_notebook_v3_isolated_exec_and_rollout(building: str, weather: str) -> None:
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
        env = load_hybrid_environment(scen_dir / "config.gin")
        env.metrics_path = None
        meta = create_building_meta_data(env, scen_dir)
        spec = env.action_spec()

        policy = initialize_policy(submission_policy_cls, meta, spec)
        assert policy._prior_preds is not None
        assert policy.value_model is not None
        assert policy.value_model.kind == "entity_mlp"

        obs, _ = env.reset()
        step_ms: list[float] = []
        for _ in range(72):
            t0 = time.perf_counter()
            action = policy.get_action(obs)
            step_ms.append((time.perf_counter() - t0) * 1000.0)
            validate_action(action, spec)
            obs, _, terminated, truncated, _ = env.step(action)
            if terminated or truncated:
                break

        mean_ms = sum(step_ms) / len(step_ms)
        assert int(policy.stats.get("guarded_steps", 0)) == 0
        assert policy.sense_dead is False
        assert mean_ms < 5.0
    finally:
        os.chdir(orig_cwd)
