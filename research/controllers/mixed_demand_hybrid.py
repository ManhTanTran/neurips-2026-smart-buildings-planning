"""Cho phép terminal reheat có điều kiện khi AHU đang cấp gió lạnh."""

from math import isfinite

import numpy as np
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridHVACPolicy


class MixedDemandHybridPolicy(HybridHVACPolicy):
    """Giữ nguyên mode và SAT, cấp nước nóng cho các VAV cần reheat."""

    def __init__(self, building_meta_data, action_spec, *, config, heating_threshold_k=0.5):
        if not isfinite(heating_threshold_k) or heating_threshold_k <= 0:
            raise ValueError("Ngưỡng reheat trong chế độ lạnh phải hữu hạn và dương.")
        self._mixed_heating_threshold_k = heating_threshold_k
        super().__init__(building_meta_data, action_spec, config=config)

    def reset(self):
        super().reset()
        self.mixed_step_count = 0
        self.extra_hws_step_count = 0
        self._mixed_shortfalls = []

    def _zone_action_at_fraction(self, field, fraction):
        limits = self._action_ranges[field]
        native = limits.native_min + fraction * (limits.native_max - limits.native_min)
        return self._normalize_action(field, native)

    def _command_zone_actions(self, continuous, zone_features, modes):
        super()._command_zone_actions(continuous, zone_features, modes)
        self._mixed_shortfalls = []
        cooling_with_demand = {
            self._zone_to_ahu[vav] for vav, zone in zone_features.items()
            if zone.cooling_error_kelvin > 0
            and modes[self._zone_to_ahu[vav]] is AHUMode.COOLING
        }
        damper_field = "supply_air_damper_percentage_command"
        reheat_field = "reheat_valve_percentage_command"
        for vav, zone in zone_features.items():
            shortfall = zone.heating_error_kelvin
            if self._zone_to_ahu[vav] not in cooling_with_demand or shortfall < self._mixed_heating_threshold_k:
                continue
            slots = self._zone_action_indices[vav]
            damper = self._zone_action_at_fraction(
                damper_field, min(1.0, shortfall / self.config.zone_damper_full_k)
            )
            continuous[slots[damper_field]] = max(continuous[slots[damper_field]], damper)
            continuous[slots[reheat_field]] = self._zone_action_at_fraction(
                reheat_field, min(1.0, shortfall / self.config.reheat_full_k)
            )
            self._mixed_shortfalls.append(shortfall)

    def get_action(self, observation):
        action = super().get_action(observation)
        if not self._mixed_shortfalls:
            return action
        self.mixed_step_count += 1
        hws_switch = len(self._ahu_ids)
        if action["discrete_action"][hws_switch] == 0:
            self.extra_hws_step_count += 1
            action["discrete_action"][hws_switch] = self._discrete_high[hws_switch]
            # Chỉ bổ sung HWS khi chế độ sưởi của controller gốc chưa cấp nước.
            heat = float(np.mean(self._mixed_shortfalls))
            continuous = action["continuous_action"]
            water_temp = self._water_action_fields["temperature"]
            water_pressure = self._water_action_fields["pressure"]
            continuous[self._water_indices[0]] = self._zone_action_at_fraction(
                water_temp, min(1.0, heat / self.config.water_reset_full_k)
            )
            continuous[self._pressure_indices[-1]] = self._zone_action_at_fraction(water_pressure, 1.0)
        np.clip(
            action["continuous_action"], self._continuous_low, self._continuous_high,
            out=action["continuous_action"],
        )
        return action
