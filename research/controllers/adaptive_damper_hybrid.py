"""Phân bổ lại phần command damper theo công suất thiết kế và thiếu hụt zone."""

from math import isfinite

import numpy as np
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridHVACPolicy


def allocate_dampers(command, demand, capacity, min_retained_fraction):
    """Giữ ngân sách proxy công suất × độ mở trong cùng AHU."""
    command, demand, capacity = (np.asarray(value, dtype=float) for value in (command, demand, capacity))
    if command.ndim != 1 or command.shape != demand.shape or command.shape != capacity.shape:
        raise ValueError("Command, demand và công suất phải cùng shape một chiều.")
    if not np.all(np.isfinite(command)) or np.any((command < 0) | (command > 1)):
        raise ValueError("Command damper phải nằm trong [0, 1].")
    if not np.all(np.isfinite(demand)) or np.any(demand < 0):
        raise ValueError("Nhu cầu phải hữu hạn và không âm.")
    if not command.size or not np.all(np.isfinite(capacity)) or np.any(capacity <= 0):
        return command.copy(), True

    capacity = capacity / capacity.max()
    floor = np.minimum(command, min_retained_fraction)
    budget = float(np.dot(command - floor, capacity))
    demand_max = float(demand.max())
    if budget <= 1e-12 or demand_max == 0:
        return command.copy(), False
    eligible = demand > 0
    headroom = (1 - floor) * capacity
    if float(headroom[eligible].sum()) < budget - 1e-12:
        return command.copy(), True

    weights = (demand / demand_max) * capacity
    allocated = np.zeros_like(command)
    while budget > 1e-12:
        active = eligible & (headroom > 1e-12)
        active_weights = np.where(active, weights, 0.0)
        weight_sum = float(active_weights.sum())
        if weight_sum <= 0:
            return command.copy(), True
        proposal = budget * (active_weights / weight_sum)
        take = np.minimum(headroom, proposal)
        used = float(take.sum())
        if used <= 1e-12:
            return command.copy(), True
        allocated += take
        headroom -= take
        budget -= used
    candidate = np.clip(floor + allocated / capacity, floor, 1.0)
    return candidate, False


class AdaptiveDamperHybridPolicy(HybridHVACPolicy):
    def __init__(self, building_meta_data, action_spec, *, config, min_retained_fraction=.15):
        if not isfinite(min_retained_fraction) or not 0 <= min_retained_fraction <= 1:
            raise ValueError("Phần command giữ lại phải nằm trong [0, 1].")
        self._min_retained_fraction = min_retained_fraction
        super().__init__(building_meta_data, action_spec, config=config)

    def reset(self):
        super().reset()
        self.damper_fallback_count = 0
        self.damper_adjusted_ahu_steps = 0

    def _command_zone_actions(self, continuous, zone_features, modes):
        super()._command_zone_actions(continuous, zone_features, modes)
        field = "supply_air_damper_percentage_command"
        limits = self._action_ranges[field]
        scale = limits.normalized_max - limits.normalized_min
        for ahu, mode in modes.items():
            if mode is AHUMode.IDLE:
                continue
            zones = [vav for vav in self._zone_ids if self._zone_to_ahu[vav] == ahu]
            slots = [self._zone_action_indices[vav][field] for vav in zones]
            command = np.clip((continuous[slots] - limits.normalized_min) / scale, 0, 1)
            demand = [
                zone_features[vav].heating_error_kelvin if mode is AHUMode.HEATING
                else zone_features[vav].cooling_error_kelvin for vav in zones
            ]
            capacity = [zone_features[vav].airflow_capacity_weight for vav in zones]
            candidate, fallback = allocate_dampers(command, demand, capacity, self._min_retained_fraction)
            self.damper_fallback_count += int(fallback)
            if not fallback and not np.allclose(candidate, command):
                self.damper_adjusted_ahu_steps += 1
                continuous[slots] = limits.normalized_min + candidate * scale
