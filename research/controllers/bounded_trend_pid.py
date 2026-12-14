"""Dự báo nhu cầu nhiệt trong 15 phút cho controller họ PID Water."""

import numpy as np

from bounded_trend_hybrid import causal_prediction


def make_pid_bounded_trend(parent):
    class BoundedTrendPID(parent):
        def __init__(self, meta, spec):
            self._trend_previous = {}
            self._filtered_slope = {}
            fields = {name: i for i, name in enumerate(meta["observation_field_names"])}
            self._trend_flags = tuple(fields[name] for name in ("comfort_mode_now", "comfort_mode_soon") if name in fields)
            super().__init__(meta, spec)
            self._trend_zones = tuple(zone for ahu in self.ahu_controllers for zone in ahu["zones"])

        def reset(self):
            super().reset()
            self._trend_previous.clear()
            self._filtered_slope.clear()
            self.trend_active_steps = 0

        def get_action(self, obs):
            enabled = any(obs[ix] == 1.0 for ix in self._trend_flags)
            hour, day = self._get_hour_and_day(obs)
            work_hours = day < 5 and self.morning_start_hour <= hour < self.evening_start_hour
            low, high = self.comfort_temp_window if work_hours else self.eco_temp_window
            adjusted = None
            for vav, index, _ in self._trend_zones:
                measured = self._denormalize_zone_temp(obs[index])
                estimate, slope = causal_prediction(measured, self._trend_previous.get(vav), self._filtered_slope.get(vav, 0.0))
                self._trend_previous[vav], self._filtered_slope[vav] = measured, slope
                if not enabled or estimate == measured:
                    continue
                lo, hi = self._zone_band(obs, vav, low, high)
                original_error = self._deadband_error(measured, lo, hi)
                forecast_error = self._deadband_error(estimate, lo, hi)
                if original_error * forecast_error >= 0 and abs(forecast_error) > abs(original_error):
                    if adjusted is None:
                        adjusted = np.array(obs, copy=True)
                    adjusted[index] = (estimate - self.zone_air_temperature_sensor_mean) / self.zone_air_temperature_sensor_std
            self.trend_active_steps += int(adjusted is not None)
            return super().get_action(obs if adjusted is None else adjusted)

    return BoundedTrendPID
