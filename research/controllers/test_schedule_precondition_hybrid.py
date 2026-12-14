import numpy as np
import pytest
from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy
from smart_buildings.baselines.hybrid_policy_test import _fixture

from schedule_precondition_hybrid import (
    SchedulePreconditionHybridPolicy,
    band_from_metadata,
    precondition_reason,
)


@pytest.mark.parametrize(("now", "soon", "band", "reason"), [
    (1, 1, (294, 297), "comfort_now"),
    (0, 0, (294, 297), "offhours"),
    (0, 1, (294, 297), "precondition"),
    (0, None, (294, 297), "missing_schedule"),
    (None, 1, (294, 297), "missing_schedule"),
    (0, 1, None, "missing_band"),
])
def test_precondition_uses_only_off_now_on_soon_and_known_band(now, soon, band, reason):
    assert precondition_reason(now, soon, band) == reason


def test_invalid_metadata_band_falls_back():
    assert band_from_metadata({}) is None
    assert band_from_metadata({"comfort_temp_window": (297, 294)}) is None
    assert band_from_metadata({"comfort_temp_window": (None, 294)}) is None


def test_preheat_and_precool_before_schedule_then_reset_uses_measured_action():
    for temperature, mode in ((291, "heating"), (300, "cooling")):
        metadata, spaces, obs = _fixture((temperature,), comfort_mode_soon=1)
        metadata["comfort_temp_window"] = (294, 297)
        fields = metadata["observation_field_names"]
        obs[fields.index("VAV_1_zone_air_heating_temperature_setpoint_sensor")] = 289
        obs[fields.index("VAV_1_zone_air_cooling_temperature_setpoint_sensor")] = 301
        base = HybridHVACPolicy(metadata, spaces)
        candidate = SchedulePreconditionHybridPolicy(metadata, spaces)
        assert base.get_action(obs)["discrete_action"][0] == 0
        result = candidate.get_action(obs)
        assert result["discrete_action"][0] == 1
        assert candidate.modes["ahu_1"].value == mode
        assert candidate.last_precondition_reason == "precondition"
        candidate.reset()
        base.reset()
        obs[fields.index("comfort_mode_soon")] = 0
        for key, value in candidate.get_action(obs).items():
            np.testing.assert_array_equal(value, base.get_action(obs)[key])
        assert candidate.precondition_step_count == 0
        assert candidate.last_precondition_reason == "offhours"
