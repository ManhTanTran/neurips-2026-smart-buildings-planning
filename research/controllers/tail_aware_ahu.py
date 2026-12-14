"""Các biến thể R3.3 cho tín hiệu nhu cầu AHU, dùng downstream của P5."""

from dataclasses import dataclass
import math

import numpy as np
from smart_buildings.baselines.hybrid_policy import AHUMode, HybridHVACPolicy
from smart_buildings.baselines.policy_features import AHUDemandAggregator

METHODS = {"mean", "max", "p90", "capacity_weighted", "top_quartile", "mean_p90_blend"}


def tail_value(errors, capacity, method):
    """Trả một demand theo kelvin, và cờ fallback khi thiếu capacity proxy."""
    errors = np.asarray(errors, dtype=float)
    if errors.ndim != 1 or not errors.size or not np.all(np.isfinite(errors)) or np.any(errors < 0):
        raise ValueError("Nhu cầu AHU phải là vector khác rỗng, hữu hạn và không âm.")
    if method == "mean":
        return float(errors.mean()), False
    if method == "max":
        return float(errors.max()), False
    if method == "p90":
        return float(np.quantile(errors, .9)), False
    if method == "mean_p90_blend":
        return float((errors.mean() + np.quantile(errors, .9)) * .5), False
    if method == "top_quartile":
        start = errors.size - math.ceil(errors.size / 4)
        return float(np.partition(errors, start)[start:].mean()), False
    if method == "capacity_weighted":
        weights = np.asarray(capacity, dtype=float)
        if weights.shape != errors.shape or not np.all(np.isfinite(weights)) or np.any(weights < 0):
            return float(errors.mean()), True
        scale = float(weights.max())
        return (float(np.average(errors, weights=weights / scale)), False) if scale else (float(errors.mean()), True)
    raise ValueError(f"Phép tổng hợp AHU chưa đăng ký: {method}")


@dataclass(frozen=True)
class TailDemand:
    ahu_id: str
    heating_kelvin: float
    cooling_kelvin: float


class TailDemandAggregator(AHUDemandAggregator):
    def __init__(self, ahu_zone_assignments, method):
        super().__init__(ahu_zone_assignments)
        if method not in METHODS:
            raise ValueError(f"Phép tổng hợp AHU chưa đăng ký: {method}")
        self.method = method
        self.weighted_fallback_count = 0

    def _aggregate_one(self, ahu_id, vav_ids, features_by_vav):
        zones = [features_by_vav[vav] for vav in vav_ids]
        weights = [zone.airflow_capacity_weight for zone in zones]
        heating, heat_fallback = tail_value([z.heating_error_kelvin for z in zones], weights, self.method)
        cooling, cool_fallback = tail_value([z.cooling_error_kelvin for z in zones], weights, self.method)
        self.weighted_fallback_count += int(heat_fallback or cool_fallback)
        return TailDemand(ahu_id, heating, cooling)


class TailAwareHybridPolicy(HybridHVACPolicy):
    """Thay phép tổng hợp trước khi chọn mode, giữ logic SAT, quạt và HWS."""

    def __init__(self, building_meta_data, action_spec, *, config, method):
        if config.aggregation != "mean":
            raise ValueError("Đối chứng R3.3 phải dùng cấu hình P5 mean.")
        super().__init__(building_meta_data, action_spec, config=config)
        self._ahu_aggregator = TailDemandAggregator(building_meta_data["ahu_zone_assignments"], method)

    def reset(self):
        super().reset()
        if isinstance(self._ahu_aggregator, TailDemandAggregator):
            self._ahu_aggregator.weighted_fallback_count = 0

    def _demand_value(self, demand, mode):
        return demand.heating_kelvin if mode is AHUMode.HEATING else demand.cooling_kelvin
