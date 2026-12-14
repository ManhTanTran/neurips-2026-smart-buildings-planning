import numpy as np
from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from offhours_setback_hybrid import OffhoursSetbackHybridPolicy, OffhoursSetbackMixin


def test_setback_sets_each_ahu_recirculation_slot_in_flat_action_vector():
    class BaseWithMultipleAhus:
        def __init__(self, metadata, action_spec):
            self._recirculation_indices = (1, 3, 5)

    class Setback(OffhoursSetbackMixin, BaseWithMultipleAhus):
        pass

    metadata, spec, _ = _fixture()
    spec["continuous_action"].high[:] = np.arange(1, 8, dtype=np.float32)

    controller = Setback(metadata, spec)

    np.testing.assert_array_equal(
        controller._setback_command["continuous_action"], [-1, 2, -1, 4, -1, 6, -1]
    )


def test_outside_schedule_setback_then_eco_guard_releases_on_temperature_drop():
    metadata, spec, obs = _fixture((291.0,))
    metadata["eco_temp_window"] = (289, 298)
    ctl = OffhoursSetbackHybridPolicy(metadata, spec)
    action = ctl.get_action(obs)
    assert action["discrete_action"].tolist() == [0, 0]
    assert ctl.setback_reason_counts["setback"] == 1
    assert ctl.occupancy_unavailable_steps == 1
    _, _, lowered = _fixture((288.6,))
    assert ctl.get_action(lowered)["discrete_action"].tolist() == [1, 1]
    assert ctl.setback_reason_counts["eco_guard"] == 1
    ctl.reset()
    assert not ctl.setback_reason_counts


def test_missing_eco_band_or_prestart_keeps_base_commands():
    for with_eco, soon, reason in ((False, 0, "missing_eco_band"), (True, 1, "comfort_soon")):
        metadata, spec, obs = _fixture((291.0,), comfort_mode_soon=soon)
        if with_eco:
            metadata["eco_temp_window"] = (289, 298)
        ctl = OffhoursSetbackHybridPolicy(metadata, spec)
        base = HybridHVACPolicy(metadata, spec)
        expected, action = base.get_action(obs), ctl.get_action(obs)
        for key in spec:
            np.testing.assert_array_equal(action[key], expected[key])
        assert ctl.setback_reason_counts[reason] == 1
