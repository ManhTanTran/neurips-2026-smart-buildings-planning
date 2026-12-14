import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridControllerConfig, HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from mixed_demand_hybrid import MixedDemandHybridPolicy


@pytest.mark.parametrize("temperatures", [(295.0, 295.0), (290.0, 295.0), (299.0, 295.0), (293.8, 304.0)])
def test_no_new_reheat_without_cooling_and_substantial_cold_demand(temperatures):
    metadata, spec, obs = _fixture(temperatures)
    config = HybridControllerConfig(reheat_mode="binary")
    original = HybridHVACPolicy(metadata, spec, config=config)
    new = MixedDemandHybridPolicy(metadata, spec, config=config)
    base, actual = original.get_action(obs), new.get_action(obs)
    for key in spec:
        np.testing.assert_array_equal(actual[key], base[key])
    assert new.mixed_step_count == 0


def test_mixed_action_targets_cold_vav_and_keeps_cooling_command():
    metadata, spec, obs = _fixture((292.0, 304.0, 295.0))
    config = HybridControllerConfig(reheat_mode="binary")
    original = HybridHVACPolicy(metadata, spec, config=config)
    new = MixedDemandHybridPolicy(metadata, spec, config=config)
    base, actual = original.get_action(obs), new.get_action(obs)
    assert new.modes["ahu_1"] is AHUMode.COOLING
    np.testing.assert_array_equal(actual["continuous_action"][:3], base["continuous_action"][:3])
    assert actual["discrete_action"].tolist() == [1, 1]
    assert base["discrete_action"].tolist() == [1, 0]
    assert actual["continuous_action"][6] > -1
    assert actual["continuous_action"][8] == actual["continuous_action"][10] == -1
    assert new.mixed_step_count == new.extra_hws_step_count == 1
    for key, space in spec.items():
        assert np.isfinite(actual[key]).all()
        assert (space.low <= actual[key]).all() and (actual[key] <= space.high).all()
    new.reset()
    assert new.mixed_step_count == new.extra_hws_step_count == 0
