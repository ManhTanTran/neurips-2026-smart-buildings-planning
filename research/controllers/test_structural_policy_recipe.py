import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from structural_policy_recipe import make_hybrid_factory


def test_recipe_baseline_reproduces_original_and_rejects_unregistered_options():
    meta, spaces, obs = _fixture((294.4, 296.7))
    cfg = {"aggregation": "mean", "reheat_mode": "binary"}
    expected = HybridHVACPolicy(meta, spaces, config=HybridControllerConfig(**cfg)).get_action(obs)
    constructed = make_hybrid_factory({"base": cfg}, name="p5")(meta, spaces)
    assert constructed.name == "p5"
    for key, values in constructed.get_action(obs).items():
        np.testing.assert_array_equal(values, expected[key])
    with pytest.raises(ValueError, match="ngoài schema"):
        make_hybrid_factory({"base": cfg, "r3": {"kind": "zone_p_only", "parameters": {"water": 2}}}, name="p")


def test_recipe_composes_r3_r4_r5_in_order_and_respects_action_bounds():
    cfg = {"aggregation": "mean", "reheat_mode": "binary"}
    recipe = {
        "base": cfg, "r3": {"kind": "tail_ahu", "parameters": {"method": "top_quartile"}},
        "r4": {"kind": "schedule_precondition", "parameters": {}},
        "r5": ["airside_reset", "sat_reset"],
    }
    factory = make_hybrid_factory(recipe, name="joined_candidate")
    meta, spaces, obs = _fixture((297.1, 297.8), comfort_mode_soon=1)
    meta["comfort_temp_window"] = (294., 297.)
    candidate = factory(meta, spaces)
    other = factory(meta, spaces)
    assert candidate.name == "joined_candidate"
    action = candidate.get_action(obs)
    assert candidate.precondition_step_count == 1
    assert other.precondition_step_count == 0
    for key, values in action.items():
        assert np.isfinite(values).all()
        assert ((values >= spaces[key].low) & (values <= spaces[key].high)).all()
    candidate.reset()
    assert candidate.precondition_step_count == 0
