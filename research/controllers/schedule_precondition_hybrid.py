"""Dùng comfort band sớm khi simulator báo giờ comfort sắp tới."""

from dataclasses import replace
from collections import Counter
from math import isfinite

from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy


def precondition_reason(comfort_now, comfort_soon, target_band):
    if comfort_now not in (0.0, 1.0) or comfort_soon not in (0.0, 1.0):
        return "missing_schedule"
    if comfort_now == 1.0:
        return "comfort_now"
    if comfort_soon == 0.0:
        return "offhours"
    if target_band is None:
        return "missing_band"
    return "precondition"


def band_from_metadata(metadata):
    target = metadata.get("comfort_temp_window")
    if not isinstance(target, (tuple, list)) or len(target) != 2:
        return None
    try:
        low, high = map(float, target)
    except (TypeError, ValueError):
        return None
    return (low, high) if isfinite(low) and isfinite(high) and low < high else None


def target_zone(zone, band, field_spec):
    low, high = band
    heating = max(low - zone.zone_temperature_kelvin, 0.0)
    cooling = max(zone.zone_temperature_kelvin - high, 0.0)
    _, zone_std = field_spec.temperature_normalization
    heat_mean, heat_std = field_spec.heating_normalization
    cool_mean, cool_std = field_spec.cooling_normalization
    distance = heating + cooling
    return replace(
        zone,
        heating_setpoint_kelvin=low,
        cooling_setpoint_kelvin=high,
        heating_setpoint_normalized=(low - heat_mean) / heat_std,
        cooling_setpoint_normalized=(high - cool_mean) / cool_std,
        heating_error_kelvin=heating,
        cooling_error_kelvin=cooling,
        heating_error_normalized=heating / zone_std,
        cooling_error_normalized=cooling / zone_std,
        deadband_distance_kelvin=distance,
        deadband_distance_normalized=distance / zone_std,
        is_in_deadband=distance == 0,
    )


class SchedulePreconditionMixin:
    """Thay target hiệu dụng trước khi tính demand, giữ phần plant phía sau."""

    def __init__(self, building_meta_data, action_spec, **kwargs):
        self._precondition_band = band_from_metadata(building_meta_data)
        super().__init__(building_meta_data, action_spec, **kwargs)
        self._precondition_specs = {spec.vav_id: spec for spec in self._zone_extractor._zones}

    def reset(self):
        super().reset()
        self.last_precondition_reason = "reset"
        self.precondition_step_count = 0
        self.precondition_reason_counts = Counter()

    def _effective_zone_features(self, features, comfort_mode_soon):
        reason = precondition_reason(features.comfort_mode_now, comfort_mode_soon, self._precondition_band)
        self.last_precondition_reason = reason
        self.precondition_reason_counts[reason] += 1
        if reason == "precondition":
            self.precondition_step_count += 1
            zones = tuple(
                target_zone(zone, self._precondition_band, self._precondition_specs[zone.vav_id])
                for zone in features.zones
            )
            features = replace(features, zones=zones)
        return super()._effective_zone_features(features, comfort_mode_soon)


class SchedulePreconditionHybridPolicy(SchedulePreconditionMixin, HybridHVACPolicy):
    pass
