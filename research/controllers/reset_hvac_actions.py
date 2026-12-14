"""Reset theo tải, tách SAT, áp suất gió và nhiệt độ nước nóng."""

from collections import Counter
from math import isfinite

import numpy as np
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridHVACPolicy
from smart_buildings.baselines.policy_features import TemporalFeatureExtractor

SAT = "sat_reset"
AIR = "airside_reset"
HWS = "hws_reset"
COMPONENTS = (SAT, AIR, HWS)


def sat_reset(base, bounds, cooling_k, outside_k, return_proxy_k, heat_floor_k):
    if outside_k is None or not all(isfinite(v) for v in (cooling_k, outside_k, return_proxy_k, heat_floor_k)):
        return base
    thermal_margin = max(0, min(1.0, 1 - cooling_k / 1.5))
    weather_margin = max(0, min(1.0, 1 - max(0, outside_k - return_proxy_k) / 6.0))
    ceiling = min(bounds[1], return_proxy_k - .5)
    target = min(ceiling, base + 2.0 * thermal_margin * weather_margin)
    # This curve can only warm an already cooling SAT command.
    if target < max(base, heat_floor_k, bounds[0]):
        return base
    return target


def air_pressure_reset(base, bounds, maximum_opening, outside_k, return_proxy_k):
    if outside_k is None or not all(isfinite(v) for v in (maximum_opening, outside_k, return_proxy_k)):
        return base
    if maximum_opening >= .90 or outside_k > return_proxy_k + 2.0:
        return base
    margin = max(0.0, 1.0 - maximum_opening / .90)
    target = bounds[0] + .85 * (base - bounds[0])
    return float(np.clip(base - margin * (base - target), *bounds))


def water_temperature_reset(base, bounds, shortfall_k, highest_valve):
    if not all(isfinite(v) for v in (shortfall_k, highest_valve)):
        return base
    if highest_valve < .75 or shortfall_k <= .75:
        return base
    boost = min(3.0, 2.0 * (shortfall_k - .75))
    return float(np.clip(base + boost, *bounds))


def build_joint_config(screened):
    """Ghép theo thứ tự đã khóa, chỉ khi ít nhất hai ablation đã qua."""
    selected = tuple(name for name in COMPONENTS if screened.get(name) is True)
    return selected if len(selected) > 1 else ()


def joint_interactions(incumbent, joint, singles, components):
    keys = set(incumbent)
    if not keys or set(joint) != keys or any(set(singles[name]) != keys for name in components):
        raise ValueError("Joint và mọi ablation cần cùng tập kịch bản.")
    return {
        pair: joint[pair] - incumbent[pair]
        - sum(singles[name][pair] - incumbent[pair] for name in components)
        for pair in sorted(keys)
    }


class HVACActionResetMixin:
    def __init__(self, building_meta_data, action_spec, *, reset_components, **kwargs):
        chosen = tuple(reset_components)
        if not chosen or len(set(chosen)) != len(chosen) or any(name not in COMPONENTS for name in chosen):
            raise ValueError("Cần chọn các reset hợp lệ và không trùng.")
        self._active_resets = tuple(name for name in COMPONENTS if name in chosen)
        self._reset_weather = TemporalFeatureExtractor(building_meta_data)
        super().__init__(building_meta_data, action_spec, **kwargs)
        self._reset_members = {
            ahu: tuple(vav for vav in self._zone_ids if self._zone_to_ahu[vav] == ahu)
            for ahu in self._ahu_ids
        }

    def reset(self):
        super().reset()
        self._reset_weather.reset()
        self.reset_counts = Counter()
        self.reset_maximum_valve = 0.0
        self.reset_maximum_shortfall_k = 0.0

    def _bounds(self, field):
        limits = self._action_ranges[field]
        return limits.native_min, limits.native_max

    def _slot_fraction(self, action, vav, field):
        bounds = self._bounds(field)
        native = self._denormalize_action(field, action[self._zone_action_indices[vav][field]])
        return float(np.clip((native - bounds[0]) / (bounds[1] - bounds[0]), 0, 1))

    def get_action(self, observation):
        raw = super().get_action(observation)
        if not np.any(raw["discrete_action"]):
            return raw
        continuous = raw["continuous_action"]
        features = self._zone_extractor.extract(observation)
        by_zone = {zone.vav_id: zone for zone in features.zones}
        if SAT in self._active_resets or AIR in self._active_resets:
            outdoor = {
                int(s.ahu_id.rsplit("_", 1)[1]): s.kelvin
                for s in self._reset_weather.extract(observation).outdoor_air_by_ahu
            }
            for i, ahu in enumerate(self._ahu_ids):
                if raw["discrete_action"][i] == 0:
                    continue
                members = self._reset_members[ahu]
                zones = [by_zone[vav] for vav in members]
                if not zones:
                    continue
                return_k = float(np.mean([z.zone_temperature_kelvin for z in zones]))
                outside = outdoor.get(int(ahu.rsplit("_", 1)[1]))
                fields = self._ahu_action_fields[ahu]
                if SAT in self._active_resets and self.modes[ahu] is AHUMode.COOLING:
                    field = fields["temperature"]
                    slot = self._temp_indices[i]
                    old = self._denormalize_action(field, continuous[slot])
                    new = sat_reset(
                        old, self._bounds(field), max(z.cooling_error_kelvin for z in zones),
                        outside, return_k, min(z.heating_setpoint_kelvin for z in zones),
                    )
                    self.reset_counts[SAT] += int(new != old)
                    continuous[slot] = self._normalize_action(field, new)
                if AIR in self._active_resets:
                    field = fields["pressure"]
                    slot = self._pressure_indices[i]
                    old = self._denormalize_action(field, continuous[slot])
                    opening = max(
                        self._slot_fraction(continuous, vav, "supply_air_damper_percentage_command")
                        for vav in members
                    )
                    new = air_pressure_reset(old, self._bounds(field), opening, outside, return_k)
                    self.reset_counts[AIR] += int(new != old)
                    continuous[slot] = self._normalize_action(field, new)
        if HWS in self._active_resets and raw["discrete_action"][len(self._ahu_ids)] != 0:
            field = self._water_action_fields["temperature"]
            slot = self._water_indices[0]
            old = self._denormalize_action(field, continuous[slot])
            valves = {
                vav: self._slot_fraction(continuous, vav, "reheat_valve_percentage_command")
                for vav in self._zone_ids
            }
            high_valve = max(valves.values())
            active_shortfalls = [
                zone.heating_error_kelvin for zone in features.zones if valves[zone.vav_id] >= .75
            ]
            shortfall = float(np.quantile(active_shortfalls, .9)) if active_shortfalls else 0.0
            new = water_temperature_reset(old, self._bounds(field), shortfall, high_valve)
            self.reset_counts[HWS] += int(new != old)
            self.reset_maximum_valve = max(self.reset_maximum_valve, high_valve)
            self.reset_maximum_shortfall_k = max(self.reset_maximum_shortfall_k, shortfall)
            continuous[slot] = self._normalize_action(field, new)
        np.clip(continuous, self._continuous_low, self._continuous_high, out=continuous)
        return raw


class HVACActionResetHybridPolicy(HVACActionResetMixin, HybridHVACPolicy):
    pass
