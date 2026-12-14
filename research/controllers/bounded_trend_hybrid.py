"""Dự báo ngắn hạn bằng slope nhiệt độ đã quan sát, với clamp theo zone."""

from dataclasses import replace
from math import isfinite

from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy


def causal_prediction(current, previous, filtered_slope, *, tau=.30, horizon=3):
    """Trả dự báo K và slope K/bước. Bước simulator là 5 phút."""
    if previous is None or not all(isfinite(x) for x in (current, previous, filtered_slope)):
        return current, 0.0
    delta = current - previous
    # A jump above 1 K in five minutes is not extrapolated.
    if abs(delta) > 1.0:
        return current, 0.0
    measured = 0.0 if abs(delta) < .02 else max(-.15, min(.15, delta))
    slope = (1 - tau) * filtered_slope + tau * measured
    shift = max(-.5, min(.5, slope * horizon))
    return current + shift, slope


class BoundedTrendMixin:
    """Ước lượng độc lập mỗi VAV từ lịch sử của chính episode."""

    def __init__(self, building_meta_data, action_spec, **kwargs):
        self._trend_previous = {}
        self._filtered_slope = {}
        super().__init__(building_meta_data, action_spec, **kwargs)
        self._trend_std = {
            spec.vav_id: spec.temperature_normalization[1] for spec in self._zone_extractor._zones
        }

    def reset(self):
        super().reset()
        self._trend_previous.clear()
        self._filtered_slope.clear()
        self.trend_active_steps = 0

    def _effective_zone_features(self, features, comfort_mode_soon):
        inherited = super()._effective_zone_features(features, comfort_mode_soon)
        enabled = features.comfort_mode_now == 1.0 or comfort_mode_soon == 1.0
        adjusted = []
        changed = False
        for zone in inherited.zones:
            key = zone.vav_id
            current = zone.zone_temperature_kelvin
            predicted, slope = causal_prediction(
                current, self._trend_previous.get(key), self._filtered_slope.get(key, 0.0)
            )
            self._trend_previous[key] = current
            self._filtered_slope[key] = slope
            if not enabled:
                adjusted.append(zone)
                continue
            heating, cooling = zone.heating_error_kelvin, zone.cooling_error_kelvin
            # Khi đã vượt một phía, chỉ tăng demand ở phía đó. Trong deadband,
            # chỉ dự báo phía mà slope có thể vượt trong horizon ngắn.
            if cooling == 0.0:
                heating = max(heating, zone.heating_setpoint_kelvin - predicted)
            if heating == 0.0:
                cooling = max(cooling, predicted - zone.cooling_setpoint_kelvin)
            changed |= (heating, cooling) != (zone.heating_error_kelvin, zone.cooling_error_kelvin)
            std = self._trend_std[key]
            total = heating + cooling
            adjusted.append(replace(
                zone, heating_error_kelvin=heating, cooling_error_kelvin=cooling,
                heating_error_normalized=heating / std, cooling_error_normalized=cooling / std,
                deadband_distance_kelvin=total, deadband_distance_normalized=total / std,
                is_in_deadband=total == 0.0,
            ))
        self.trend_active_steps += int(changed)
        return replace(inherited, zones=tuple(adjusted))


class BoundedTrendHybridPolicy(BoundedTrendMixin, HybridHVACPolicy):
    pass
