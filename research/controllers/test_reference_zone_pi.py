import numpy as np
import pytest

from reference_zone_pi import ReferenceZonePIPolicy, ZonePIConfig, pi_step


def test_pi_deadband_saturation_and_reversal():
    config = ZonePIConfig()
    assert pi_step(0, 4, config) == (0, 0)
    assert pi_step(3, 4, config) == (1, 0)
    assert pi_step(-1, 4, config) == pytest.approx((-.52, -1))
    assert pi_step(1, 1, config) == pytest.approx((.54, 2))


def test_zone_slots_and_state_are_independent():
    policy = ReferenceZonePIPolicy.__new__(ReferenceZonePIPolicy)
    policy.zone_pi = ZonePIConfig()
    policy.zone_integral = {}
    policy.n_ahu = 1
    policy._denormalize_zone_temp = float
    policy._zone_band = lambda obs, vav, low, high: (low, high)
    zones = [
        ("cold", 0, {"supply_air_damper_percentage_command": 2, "reheat_valve_percentage_command": 0}),
        ("hot", 1, {"supply_air_damper_percentage_command": 1, "reheat_valve_percentage_command": 3}),
    ]
    action = np.zeros(4)
    policy._command_zones(action, zones, [293.0, 298.0], 294.0, 297.0)
    assert policy.zone_integral == {"cold": 1.0, "hot": -1.0}
    assert action == pytest.approx([.04, .04, .04, -1.0])
    policy._command_zones(action, zones, [296.0, 298.0], 294.0, 297.0)
    assert policy.zone_integral == {"cold": 0.0, "hot": -2.0}
    policy.reset()
    assert policy.zone_integral == {}
