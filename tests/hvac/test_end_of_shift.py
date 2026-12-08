"""Kiểm tra hành vi AHU và nước nóng ở ranh giới ca trên interface get_action."""

import numpy as np
import pytest

from hvac.registry import policy_type


FIELDS = [
    "VAV_1_zone_air_temperature_sensor", "ahs_AHU_1_outside_air_temperature_sensor",
    "hws_supply_water_temperature_sensor", "comfort_mode_now", "num_occupants",
    "hod_sin_000", "hod_cos_000",
]
VALVE, WATER = 4, 5


def action(version, hour, *, evening=19, comfort=True, room_k=285.0):
    meta = {
        "n_continuous_action": 7, "n_discrete_action": 2, "observation_field_names": FIELDS,
        "zone_action_indices": {"VAV_1": {"supply_air_damper_percentage_command": 3, "reheat_valve_percentage_command": VALVE}},
        "ahu_zone_assignments": {"AHU_1": ["room_1"]}, "temp_indices": [0], "pressure_indices": [1, 6],
        "recirculation_indices": [2], "water_indices": [WATER], "comfort_temp_window": (292.0, 298.0),
        "evening_start_hour": evening,
    }
    angle = hour * np.pi / 12.0
    observation = np.array([room_k, 272.0, 335.0, comfort, 1, np.sin(angle), np.cos(angle)], dtype=np.float32)
    return policy_type(version)(meta).get_action(observation)


@pytest.mark.parametrize("evening", [17, 19])
def test_v4_tat_thiet_bi_o_buoc_cuoi(evening):
    last_step = evening - 1.0 / 12.0
    parent = action("v3", last_step, evening=evening)
    candidate = action("v4", last_step, evening=evening)
    assert parent["discrete_action"].tolist() == [1, 1]
    assert candidate["discrete_action"].tolist() == [0, 0]
    assert candidate["continuous_action"][VALVE] == -1.0
    assert candidate["continuous_action"][WATER] == pytest.approx(-0.9525777)


@pytest.mark.parametrize(("hour", "comfort", "room"), [(18 + 50 / 60, True, 285.), (18 + 55 / 60, False, 285.),
                                                      (18 + 55 / 60, True, 270.)])
def test_v4_giu_lenh_cha_khi_chua_het_ca_hoac_qua_lanh(hour, comfort, room):
    parent = action("v3", hour, comfort=comfort, room_k=room)
    candidate = action("v4", hour, comfort=comfort, room_k=room)
    for key in parent:
        np.testing.assert_array_equal(candidate[key], parent[key])


def test_v5_ha_nuoc_khi_con_du_van():
    parent = action("v4", 18, room_k=295.)
    candidate = action("v5", 18, room_k=295.)
    assert parent["continuous_action"][WATER] > -1.0
    assert candidate["continuous_action"][WATER] == -1.0
    np.testing.assert_array_equal(candidate["discrete_action"], parent["discrete_action"])
    other_slots = [0, 1, 2, 3, VALVE, 6]
    np.testing.assert_array_equal(candidate["continuous_action"][other_slots], parent["continuous_action"][other_slots])


@pytest.mark.parametrize(("hour", "room"), [(17.75, 295.), (18.25, 285.)])
def test_v5_giu_nhiet_khi_ngoai_cua_so_hoac_van_gan_bao_hoa(hour, room):
    parent = action("v4", hour, room_k=room)
    candidate = action("v5", hour, room_k=room)
    for key in parent:
        np.testing.assert_array_equal(candidate[key], parent[key])
