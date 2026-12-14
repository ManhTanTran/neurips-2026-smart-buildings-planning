"""Phối hợp nước nóng khi một AHU PID Water đang cấp gió lạnh."""

from math import isfinite


def make_pid_mixed_demand(parent, *, heating_threshold_k=0.5):
    if not isfinite(heating_threshold_k) or heating_threshold_k <= 0:
        raise ValueError("Ngưỡng reheat trong chế độ lạnh phải hữu hạn và dương.")

    class MixedDemandPID(parent):
        def reset(self):
            super().reset()
            self.mixed_step_count = 0
            self.extra_hws_step_count = 0

        def get_action(self, obs):
            action = super().get_action(obs)
            if self.water_temp_idx is None or not 0 <= self.water_discrete_idx < self.n_discrete:
                return action
            continuous, discrete = action["continuous_action"], action["discrete_action"]
            hour, day = self._get_hour_and_day(obs)
            work_hours = day < 5 and self.morning_start_hour <= hour < self.evening_start_hour
            low, high = self.comfort_temp_window if work_hours else self.eco_temp_window
            shortfalls = []
            for ctrl in self.ahu_controllers:
                if not discrete[ctrl["run_discrete_idx"]] or continuous[ctrl["temp_idx"]] >= 0:
                    continue
                if self._ahu_error(obs, ctrl, low, high) >= 0:
                    continue
                for vav, obs_index, indices in ctrl["zones"]:
                    reheat = indices.get("reheat_valve_percentage_command")
                    if reheat is None or continuous[reheat] <= self.action_spec["continuous_action"].low[reheat]:
                        continue
                    lo, hi = self._zone_band(obs, vav, low, high)
                    error = self._deadband_error(self._denormalize_zone_temp(obs[obs_index]), lo, hi)
                    if error >= heating_threshold_k:
                        shortfalls.append(error)
            if shortfalls:
                self.mixed_step_count += 1
                fraction = min(1.0, sum(shortfalls) / (len(shortfalls) * self.RESET_FULL_K))
                target = 2.0 * fraction - 1.0
                if not discrete[self.water_discrete_idx] or target > continuous[self.water_temp_idx]:
                    self.extra_hws_step_count += 1
                    continuous[self.water_temp_idx] = max(target, continuous[self.water_temp_idx])
                    discrete[self.water_discrete_idx] = 1
                    if self.water_pressure_idx is not None:
                        continuous[self.water_pressure_idx] = self.action_spec["continuous_action"].high[self.water_pressure_idx]
            return action

    return MixedDemandPID
