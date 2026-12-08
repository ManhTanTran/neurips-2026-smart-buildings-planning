"""Hồi quy tại interface get_action trên chuỗi P2 đã khóa."""

import json

import pytest

from hvac.registry import ROOT, policy_type
from research.energy import study, tune_hbd
from tools.build_notebook import make_notebook
from tools.parity import notebook_policy, p2_samples, verify_actions


def old_notebook(name):
    path = ROOT / "kaggle_submission" / name
    return notebook_policy(json.loads(path.read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def samples():
    return p2_samples()


@pytest.mark.parametrize("sample_index", range(2))
def test_v1_khop_v0(samples, sample_index):
    candidates = {"v1": policy_type("v1")}
    if sample_index == 1:
        candidates.update({"notebook v0": notebook_policy(make_notebook("v0")),
                           "notebook v1": notebook_policy(make_notebook("v1")),
                           "notebook HBD cũ": old_notebook("energy-hbd.ipynb")})
    verify_actions(policy_type("v0"), candidates, samples[sample_index])


@pytest.mark.parametrize("sample_index", range(2))
def test_v2_khop_hot_guard(samples, sample_index):
    candidates = {"v2": policy_type("v2")}
    if sample_index == 1:
        candidates["notebook v2"] = notebook_policy(make_notebook("v2"))
    verify_actions(study.policy_type("hbd-hotguard"), candidates, samples[sample_index])


@pytest.mark.parametrize("sample_index", range(2))
def test_v3_khop_cma(samples, sample_index):
    selection = tune_hbd.read_json(tune_hbd.OUT / "selected.json")
    reference = tune_hbd.tuned_policy(selection["base"], selection["params"])
    candidates = {"v3": policy_type("v3")}
    if sample_index == 1:
        candidates.update({"notebook v3": notebook_policy(make_notebook("v3")),
                           "notebook CMA-ES cũ": old_notebook("energy-hbd-cma.ipynb")})
    verify_actions(reference, candidates, samples[sample_index])


@pytest.mark.parametrize("version_id", ("v4", "v5"))
def test_notebook_khop_policy(samples, version_id):
    candidate = notebook_policy(make_notebook(version_id))
    verify_actions(policy_type(version_id), {version_id: candidate}, samples[1])
