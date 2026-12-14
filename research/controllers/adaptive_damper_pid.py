"""Phân bổ damper trong một AHU thuộc họ PID Water."""

from math import isfinite

import numpy as np
from smart_buildings.baselines.policy_features import ObservationFieldError, _normalization_parameters

from adaptive_damper_hybrid import allocate_dampers


def make_pid_adaptive_damper(parent, *, min_retained_fraction=0.15):
    if not isfinite(min_retained_fraction) or not 0.0 <= min_retained_fraction <= 1.0:
        raise ValueError("Phần command damper giữ lại phải nằm trong [0, 1].")

    class AdaptiveDamperPID(parent):
        def __init__(self, meta, spec):
            super().__init__(meta, spec)
            obs_indices = {name: i for i, name in enumerate(self.field_names)}
            self._capacity_slots = {}
            for vav in self.zone_action_indices:
                field = f"{vav}_supply_air_flowrate_setpoint"
                if field in obs_indices:
                    try:
                        mean, std = _normalization_parameters(field, self.observation_normalization_metadata)
                    except ObservationFieldError:
                        continue
                    self._capacity_slots[vav] = (obs_indices[field], mean, std)

        def reset(self):
            super().reset()
            self.damper_fallback_count = 0
            self.damper_adjusted_ahu_steps = 0

        def get_action(self, obs):
            action = super().get_action(obs)
            continuous, discrete = action["continuous_action"], action["discrete_action"]
            hour, day = self._get_hour_and_day(obs)
            work_hours = day < 5 and self.morning_start_hour <= hour < self.evening_start_hour
            low, high = self.comfort_temp_window if work_hours else self.eco_temp_window
            for ctrl in self.ahu_controllers:
                if not discrete[ctrl["run_discrete_idx"]]:
                    continue
                mode = np.sign(self._ahu_error(obs, ctrl, low, high))
                if not mode:
                    continue
                slots, demand, capacity = [], [], []
                for vav, obs_index, indices in ctrl["zones"]:
                    damper = indices.get("supply_air_damper_percentage_command")
                    if damper is None:
                        continue
                    if vav not in self._capacity_slots:
                        self.damper_fallback_count += 1
                        break
                    flow_index, mean, std = self._capacity_slots[vav]
                    lo, hi = self._zone_band(obs, vav, low, high)
                    error = self._deadband_error(self._denormalize_zone_temp(obs[obs_index]), lo, hi)
                    slots.append(damper)
                    demand.append(max(0.0, mode * error))
                    capacity.append(mean + std * float(obs[flow_index]))
                else:
                    if not slots:
                        continue
                    command = np.clip((continuous[slots].astype(float) + 1.0) * 0.5, 0.0, 1.0)
                    candidate, fallback = allocate_dampers(command, demand, capacity, min_retained_fraction)
                    self.damper_fallback_count += int(fallback)
                    if not fallback and not np.allclose(candidate, command):
                        continuous[slots] = 2.0 * candidate - 1.0
                        self.damper_adjusted_ahu_steps += 1
            return action

    return AdaptiveDamperPID
