import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from reset_hvac_actions import (
    AIR, HWS, SAT, HVACActionResetHybridPolicy, air_pressure_reset,
    build_joint_config, joint_interactions, sat_reset, water_temperature_reset,
)


def test_sat_moves_up_with_headroom_and_respects_cooling_bounds():
    assert sat_reset(293, (285, 295), 0, 292, 297, 293) == 295
    assert sat_reset(293, (285, 305), .1, 303, 297, 293) == 293
    assert sat_reset(290, (285, 305), 0, 280, 291, 292) == 290
    assert sat_reset(293, (285, 305), 2, 290, 297, 293) == 293


def test_pressure_and_hws_temperature_guards_respect_actuator_authority():
    assert air_pressure_reset(1000, (100, 1500), 0, 290, 296) == pytest.approx(865)
    assert air_pressure_reset(1000, (100, 1500), .95, 290, 296) == 1000
    assert air_pressure_reset(1000, (100, 1500), .4, 299, 296) == 1000
    assert water_temperature_reset(335, (310, 350), .75, 1) == 335
    assert water_temperature_reset(335, (310, 350), 1.5, .8) == pytest.approx(336.5)
    assert water_temperature_reset(349, (310, 350), 4, 1) == 350
    assert water_temperature_reset(335, (310, 350), 2, .3) == 335


def test_hws_reset_raises_only_water_temperature_with_saturated_reheat():
    from smart_buildings.baselines.hybrid_policy import HybridControllerConfig

    metadata, spec, obs = _fixture((292.9, 293.9))
    config = HybridControllerConfig(reheat_mode="binary")
    base = HybridHVACPolicy(metadata, spec, config=config)
    reset = HVACActionResetHybridPolicy(metadata, spec, config=config, reset_components=(HWS,))
    expected, candidate = base.get_action(obs), reset.get_action(obs)
    np.testing.assert_array_equal(expected["discrete_action"], candidate["discrete_action"])
    assert candidate["continuous_action"][3] > expected["continuous_action"][3]
    np.testing.assert_array_equal(
        np.delete(expected["continuous_action"], 3), np.delete(candidate["continuous_action"], 3)
    )


def test_air_reset_isolated_to_pressure_and_hws_off_is_unchanged():
    metadata, spec, obs = _fixture((296.7, 296.2))
    base = HybridHVACPolicy(metadata, spec)
    reset = HVACActionResetHybridPolicy(metadata, spec, reset_components=(AIR, HWS))
    expected, candidate = base.get_action(obs), reset.get_action(obs)
    np.testing.assert_array_equal(expected["discrete_action"], candidate["discrete_action"])
    assert candidate["continuous_action"][1] < expected["continuous_action"][1]
    np.testing.assert_array_equal(
        np.delete(expected["continuous_action"], 1), np.delete(candidate["continuous_action"], 1)
    )
    assert reset.reset_counts[AIR] == 1 and reset.reset_counts[HWS] == 0
    reset.reset()
    assert not reset.reset_counts


def test_joint_requires_two_passed_and_exact_paired_results():
    assert build_joint_config({HWS: True, SAT: True, AIR: False}) == (SAT, HWS)
    assert build_joint_config({SAT: True}) == ()
    singles = {SAT: {"a": .9}, HWS: {"a": .8}}
    result = joint_interactions({"a": 1}, {"a": .65}, singles, (SAT, HWS))
    assert result == pytest.approx({"a": -.05})
    with pytest.raises(ValueError, match="cùng tập"):
        joint_interactions({"a": 1}, {"b": .65}, singles, (SAT, HWS))
