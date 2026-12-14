"""Kiểm tra nhãn theo thời gian và tác động của bộ ghi trên simulator thật."""

import numpy as np
import pytest

from research.occupancy.base_policy import ColdTankPolicy, STARTER
from research.occupancy.rollout import run_rollout

CONFIG = STARTER / "smart_buildings/training_scenarios/building_train_1/atlanta_2/config.gin"
SEED = 41201
# Từ 06:00 Chủ nhật đến 20:00 thứ Hai, qua trọn giờ đến và về ngày làm việc.
STEPS = 456


@pytest.fixture(scope="module")
def recorded():
    return run_rollout(CONFIG, SEED, STEPS)


def test_same_seed_reproduces_trajectory(recorded):
    repeat = run_rollout(CONFIG, SEED, STEPS)
    for name, value in recorded.items():
        np.testing.assert_array_equal(value, repeat[name], err_msg=name)


def test_other_seed_changes_occupancy(recorded):
    other = run_rollout(CONFIG, SEED + 1, STEPS)
    assert np.any(recorded["num_occupants"] != other["num_occupants"])


def test_logging_does_not_change_reward(recorded):
    unrecorded = run_rollout(CONFIG, SEED, STEPS, record=False)
    assert unrecorded["total_reward"] == recorded["total_reward"]
    assert unrecorded["trajectory_sha256"] == recorded["trajectory_sha256"]


def test_observation_count_is_one_step_behind_labels(recorded):
    num_occupants = recorded["num_occupants"]
    totals = recorded["labels"].sum(axis=1)
    assert np.any(totals[1:] != totals[:-1])
    np.testing.assert_array_equal(num_occupants[1:], totals[:-1])
    np.testing.assert_array_equal(recorded["occupant_delta"][1:], np.diff(num_occupants))


def test_arrivals_and_departures_follow_schedule(recorded):
    change = np.diff(recorded["labels"].astype(np.int8), axis=0)
    minutes = recorded["minute_of_day"][1:]
    arrivals = minutes[np.any(change > 0, axis=1)]
    departures = minutes[np.any(change < 0, axis=1)]
    assert arrivals.size and departures.size
    assert np.all((360 <= arrivals) & (arrivals < 780))
    assert np.all((780 <= departures) & (departures <= 1140))


def test_ahu_temperature_sensor_reports_latest_command():
    class TemperatureProbe(ColdTankPolicy):
        def __init__(self, metadata, spec):
            super().__init__(metadata, spec)
            self.temp_indices = metadata["temp_indices"]
            self.probe_step = 0
            normalizers = metadata["action_normalization_metadata"]
            self.normalizers = [normalizers[f"{ahu}_supply_air_temperature_setpoint"] for ahu in self.ahu_ids]

        def get_action(self, obs):
            action = super().get_action(obs)
            target_k = 287.0 if self.probe_step % 2 == 0 else 294.0
            for index, norm in zip(self.temp_indices, self.normalizers, strict=True):
                action["continuous_action"][index] = np.interp(
                    target_k, (norm["min_native_value"], norm["max_native_value"]),
                    (norm["min_normalized_value"], norm["max_normalized_value"]))
            self.probe_step += 1
            return action

    data = run_rollout(CONFIG, SEED, steps=5, policy_type=TemperatureProbe)
    sensors = data["ahu_sensors"][1:, :, 0]
    expected = np.broadcast_to(np.array([287.0, 294.0, 287.0, 294.0])[:, None], sensors.shape)
    np.testing.assert_allclose(sensors, expected, rtol=0, atol=1e-4)
    delivered = data["previous_hvac"][1:, :, 2]
    assert np.any(np.abs(sensors[:, data["room_ahu"]] - delivered) > 0.1)
