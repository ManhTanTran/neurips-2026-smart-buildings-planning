from types import SimpleNamespace

import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import HybridControllerConfig, HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from tail_aware_ahu import TailAwareHybridPolicy, TailDemandAggregator, tail_value


@pytest.mark.parametrize(("method", "expected"), [
    ("mean", 2),
    ("max", 5),
    ("p90", 4.1),
    ("capacity_weighted", 2.6),
    ("top_quartile", 5),
    ("mean_p90_blend", 3.05),
])
def test_demand_methods_have_separate_semantics(method, expected):
    value, fallback = tail_value([0, 1, 2, 5], [1, 1, 1, 2], method)
    assert value == pytest.approx(expected)
    assert not fallback


@pytest.mark.parametrize("invalid", [[0, 0], [0, None], [-1, 2], [np.inf, 1], [1]])
def test_capacity_missing_falls_back_to_mean(invalid):
    assert tail_value([1, 5], invalid, "capacity_weighted") == (3, True)


def test_mixed_topology_is_grouped_through_metadata():
    policy = TailDemandAggregator({"AHU_1": ["room_2", "room_8"], "AHU_2": ["room_11"]}, "max")
    zones = [
        SimpleNamespace(vav_id=f"VAV_{n}", heating_error_kelvin=h, cooling_error_kelvin=c,
                        airflow_capacity_weight=None)
        for n, h, c in [(11, 2, 0), (8, 0, 3), (2, 5, 0)]
    ]
    a, b = policy.aggregate(SimpleNamespace(zones=zones))
    assert (a.ahu_id, a.heating_kelvin, a.cooling_kelvin) == ("AHU_1", 5, 3)
    assert (b.ahu_id, b.heating_kelvin, b.cooling_kelvin) == ("AHU_2", 2, 0)


def test_mean_uses_original_p5_actions_through_temperature_changes():
    metadata, spec, _ = _fixture((293.0, 297.0, 296.0, 304.0))
    config = HybridControllerConfig(aggregation="mean", reheat_mode="binary")
    original = HybridHVACPolicy(metadata, spec, config=config)
    refactored = TailAwareHybridPolicy(metadata, spec, config=config, method="mean")
    for temperatures in (
        (293.0, 297.0, 296.0, 304.0),
        (291.0, 292.0, 294.0, 295.0),
        (295.0, 295.0, 295.0, 295.0),
        (294.0, 295.0, 295.0, 301.0),
    ):
        _, _, observation = _fixture(temperatures)
        expected, actual = original.get_action(observation), refactored.get_action(observation)
        for name in spec:
            np.testing.assert_array_equal(actual[name], expected[name])
