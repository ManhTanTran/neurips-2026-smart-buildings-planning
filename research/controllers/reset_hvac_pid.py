"""Reset HVAC theo giới hạn native cho controller họ PID Water."""

from collections import Counter

import numpy as np
from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy
from smart_buildings.baselines.policy_features import TemporalFeatureExtractor

from reset_hvac_actions import AIR, COMPONENTS, HWS, SAT, air_pressure_reset, sat_reset, water_temperature_reset


def make_pid_hvac_reset(parent, *, components):
    chosen = tuple(components)
    if not chosen or len(set(chosen)) != len(chosen) or not set(chosen) <= set(COMPONENTS):
        raise ValueError("Recipe PID phải dùng thành phần reset đã đăng ký.")
    airside = AIR in chosen or SAT in chosen

    class HVACResetPID(parent):
        def __init__(self, meta, spec):
            self._reset_weather = TemporalFeatureExtractor(meta) if airside else None
            self._action_ranges = HybridHVACPolicy._read_action_ranges(meta["action_normalization_metadata"])
            super().__init__(meta, spec)

        def reset(self):
            super().reset()
            if self._reset_weather is not None:
                self._reset_weather.reset()
            self.reset_counts = Counter()
            self.reset_maximum_valve = 0.0
            self.reset_maximum_shortfall_k = 0.0

        _normalize_action = HybridHVACPolicy._normalize_action
        _denormalize_action = HybridHVACPolicy._denormalize_action

        def _apply_reset(self, action, kind, field, slot, rule, *inputs):
            limits = self._action_ranges[field]
            old = self._denormalize_action(field, action[slot])
            new = rule(old, (limits.native_min, limits.native_max), *inputs)
            if new != old:
                saved = action[slot]
                action[slot] = self._normalize_action(field, new)
                self.reset_counts[kind] += int(action[slot] != saved)

        def _slot_fraction(self, signal, field):
            limits = self._action_ranges[field]
            return float(np.clip(
                (signal - limits.normalized_min) / (limits.normalized_max - limits.normalized_min), 0.0, 1.0,
            ))

        def get_action(self, obs):
            action = super().get_action(obs)
            continuous, discrete = action["continuous_action"], action["discrete_action"]
            if not np.any(discrete):
                return action
            hour, day = self._get_hour_and_day(obs)
            work_hours = day < 5 and self.morning_start_hour <= hour < self.evening_start_hour
            low, high = self.comfort_temp_window if work_hours else self.eco_temp_window
            if airside:
                self._reset_ahu_actions(continuous, discrete, obs, low, high)
            if HWS in chosen and self.water_temp_idx is not None and discrete[self.water_discrete_idx]:
                self._reset_water_action(continuous, obs, low, high)
            return action

        def _reset_ahu_actions(self, continuous, discrete, obs, low, high):
            outside = {
                sensor.ahu_id.lower().removeprefix("ahs_"): sensor.kelvin
                for sensor in self._reset_weather.extract(obs).outdoor_air_by_ahu
            }
            damper = "supply_air_damper_percentage_command"
            for ctrl in self.ahu_controllers:
                if not discrete[ctrl["run_discrete_idx"]] or not ctrl["zones"]:
                    continue
                ahu = ctrl["ahu_id"].lower()
                temps = [self._denormalize_zone_temp(obs[ix]) for _, ix, _ in ctrl["zones"]]
                return_k = float(np.mean(temps))
                if SAT in chosen and self._ahu_error(obs, ctrl, low, high) < 0:
                    bands = [self._zone_band(obs, vav, low, high) for vav, _, _ in ctrl["zones"]]
                    self._apply_reset(
                        continuous, SAT, f"{ahu}_supply_air_temperature_setpoint", ctrl["temp_idx"], sat_reset,
                        max(max(0., temp - hi) for temp, (_, hi) in zip(temps, bands)),
                        outside.get(ahu), return_k, min(lo for lo, _ in bands),
                    )
                if AIR in chosen and ctrl["pressure_idx"] is not None and all(damper in slots for _, _, slots in ctrl["zones"]):
                    opening = max(self._slot_fraction(continuous[slots[damper]], damper) for _, _, slots in ctrl["zones"])
                    self._apply_reset(
                        continuous, AIR, f"{ahu}_supply_air_static_pressure_setpoint", ctrl["pressure_idx"], air_pressure_reset,
                        opening, outside.get(ahu), return_k,
                    )

        def _reset_water_action(self, continuous, obs, low, high):
            field = "reheat_valve_percentage_command"
            maximum = 0.0
            shortfalls = []
            for ctrl in self.ahu_controllers:
                for vav, ix, slots in ctrl["zones"]:
                    if field not in slots:
                        continue
                    opening = self._slot_fraction(continuous[slots[field]], field)
                    maximum = max(maximum, opening)
                    if opening >= .75:
                        heating, _ = self._zone_band(obs, vav, low, high)
                        shortfalls.append(max(0., heating - self._denormalize_zone_temp(obs[ix])))
            shortfall = float(np.quantile(shortfalls, .9)) if shortfalls else 0.0
            self.reset_maximum_valve = max(self.reset_maximum_valve, maximum)
            self.reset_maximum_shortfall_k = max(self.reset_maximum_shortfall_k, shortfall)
            self._apply_reset(
                continuous, HWS, "supply_water_temperature_setpoint", self.water_temp_idx,
                water_temperature_reset, shortfall, maximum,
            )

    return HVACResetPID
