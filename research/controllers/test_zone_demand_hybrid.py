import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridControllerConfig, HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from zone_demand_hybrid import ModeIntegrals, ZoneDemandHybridPolicy, local_effort


def test_antiwindup_recovers_after_100_saturated_steps_and_reversal():
    state = ModeIntegrals()
    for _ in range(100):
        assert local_effort(3.0, AHUMode.HEATING, state, 2, 2, .04, 10) == (1, 1)
    assert state == ModeIntegrals()
    assert local_effort(.2, AHUMode.HEATING, state, 2, 2, .04, 10) == pytest.approx((.108, .108))
    assert local_effort(.4, AHUMode.COOLING, state, 2, 2, .04, 10) == pytest.approx((.216, 0))
    assert state.heating == 0 and state.cooling == .4
    assert local_effort(0, AHUMode.COOLING, state, 2, 2, .04, 10) == (0, 0)
    assert state == ModeIntegrals()


def test_proportional_changes_only_local_actions_and_never_reheats_deadband_zone():
    metadata, spaces, obs = _fixture((293.0, 295.0))
    settings = HybridControllerConfig(reheat_mode="binary")
    base = HybridHVACPolicy(metadata, spaces, config=settings)
    candidate = ZoneDemandHybridPolicy(metadata, spaces, config=settings)
    expected, actual = base.get_action(obs), candidate.get_action(obs)
    np.testing.assert_array_equal(actual["discrete_action"], expected["discrete_action"])
    np.testing.assert_array_equal(actual["continuous_action"][:5], expected["continuous_action"][:5])
    assert actual["continuous_action"][6] == pytest.approx(0.0, abs=1e-7)
    assert expected["continuous_action"][6] == 1
    assert actual["continuous_action"][8] == -1


def test_integral_state_is_scoped_to_zone_and_episode():
    metadata, spaces, obs = _fixture((293.0, 295.0))
    ctrl = ZoneDemandHybridPolicy(metadata, spaces, config=HybridControllerConfig(), ki_per_step=.04)
    ctrl.get_action(obs)
    assert ctrl._zone_integrals["VAV_1"].heating == pytest.approx(1.0)
    assert ctrl._zone_integrals["VAV_2"] == ModeIntegrals()
    ctrl.reset()
    assert ctrl._zone_integrals == {}
