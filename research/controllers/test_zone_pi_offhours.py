import numpy as np
import pytest

from iteration2_policy_entrypoint import CommandTelemetry
from zone_pi_offhours import setback_reason


@pytest.mark.parametrize(
    ("now", "soon", "temperatures", "reason"),
    [
        (None, 0, [292], "missing_schedule"),
        (0, np.nan, [292], "missing_schedule"),
        (1, 0, [292], "comfort"),
        (0, 1, [292], "comfort_soon"),
        (0, 0, [], "missing_temperature"),
        (0, 0, [288.74], "eco_guard"),
        (0, 0, [288.75, 298.25], "setback"),
    ],
)
def test_offhours_requires_valid_off_flags_and_eco_guard(now, soon, temperatures, reason):
    assert setback_reason(now, soon, temperatures, (289, 298), .25) == reason


def test_command_telemetry_counts_each_slot_at_the_correct_limit():
    stats = CommandTelemetry({
        "temp_indices": [0],
        "zone_action_indices": {"VAV_1": {"reheat_valve_percentage_command": 1}},
    })
    for values in ([1, -1], [0.2, -0.5]):
        stats.observe({"continuous_action": np.array(values)})
    assert stats.steps == 2
    assert stats.stats["ahu_sat"] == {"samples": 2, "at_min": 0, "at_max": 1, "min": 0.2, "max": 1}
    assert stats.stats["zone_reheat"]["at_min"] == 1
