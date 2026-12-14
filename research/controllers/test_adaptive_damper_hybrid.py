import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from adaptive_damper_hybrid import AdaptiveDamperHybridPolicy, allocate_dampers


@pytest.mark.parametrize(
    ("command", "demand", "capacity"), [
        ([.3, .7, .45], [.2, 9., 2.5], [2, .3, 1]),
        ([.95, .25, 0, 1], [4, .5, 0, 1], [.05, 2, 1, 1]),
        ([.1, .2], [0, 0], [1, 1]),
        ([.1], [3], [5]),
    ],
)
def test_retains_floor_and_capacity_weighted_budget(command, demand, capacity):
    result, fallback = allocate_dampers(command, demand, capacity, .15)
    assert not fallback
    assert np.all(result >= np.minimum(command, .15))
    assert np.all(result <= 1)
    assert np.dot(result, capacity) == pytest.approx(np.dot(command, capacity), abs=1e-10)
    if not any(demand):
        np.testing.assert_equal(result, command)


def test_missing_capacity_keeps_original_command():
    for capacity in ([None, 1], [0, 1], [np.inf, 1]):
        result, fallback = allocate_dampers([.3, .4], [0, 4], capacity, .15)
        assert fallback
        np.testing.assert_equal(result, [.3, .4])


def test_stronger_demand_gains_opening_within_available_budget():
    result, fallback = allocate_dampers([.5, .5], [.2, 2.0], [1, 1], .15)
    assert not fallback
    assert result[1] > .5 > result[0]


def test_missing_metadata_proxy_preserves_original_action_and_counts_fallback():
    metadata, spec, observation = _fixture((291.0, 293.0, 295.0))
    config = HybridControllerConfig(reheat_mode="binary")
    base = HybridHVACPolicy(metadata, spec, config=config)
    candidate = AdaptiveDamperHybridPolicy(metadata, spec, config=config)
    base_action, actual = base.get_action(observation), candidate.get_action(observation)
    for key in spec:
        np.testing.assert_array_equal(actual[key], base_action[key])
    assert candidate.damper_fallback_count == 1
    assert candidate.damper_adjusted_ahu_steps == 0
    candidate.reset()
    assert candidate.damper_fallback_count == 0
