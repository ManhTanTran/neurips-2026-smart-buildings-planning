"""Đối chứng PI tại zone, giữ nguyên logic AHU và HWS của PID Water."""

from dataclasses import dataclass
import math

from smart_buildings.baselines.pid_plus import PIDWaterResetPolicy


@dataclass(frozen=True)
class ZonePIConfig:
    kp: float = 0.5
    ki_per_step: float = 0.02
    integral_limit: float = 10.0

    def __post_init__(self):
        if not all(math.isfinite(v) and v >= 0 for v in (self.kp, self.ki_per_step, self.integral_limit)):
            raise ValueError("Gain và giới hạn tích phân phải hữu hạn và không âm.")


def pi_step(error, previous_integral, config):
    """Trả effort có dấu và tích phân theo bước 5 phút, với chống windup."""
    if not math.isfinite(error) or error == 0.0:
        return 0.0, 0.0
    if previous_integral * error < 0:
        previous_integral = 0.0
    limit = config.integral_limit
    candidate = max(-limit, min(limit, previous_integral + error))
    proportional = config.kp * error
    raw = proportional + config.ki_per_step * candidate
    if abs(raw) > 1.0 and config.ki_per_step > 0:
        # Giữ phần tích phân tích lũy tới đúng biên actuator, không vượt biên.
        headroom = max(0.0, 1.0 - abs(proportional)) / config.ki_per_step
        candidate = math.copysign(min(abs(candidate), headroom), error)
        raw = proportional + config.ki_per_step * candidate
    return max(-1.0, min(1.0, raw)), candidate


class ReferenceZonePIPolicy(PIDWaterResetPolicy):
    """PI có trạng thái riêng theo VAV và gain dùng chung giữa các zone."""

    def __init__(self, building_meta_data, action_spec, *, config=None):
        self.zone_integral = {}
        self.zone_pi = config if config is not None else ZonePIConfig()
        super().__init__(building_meta_data, action_spec)

    @property
    def name(self):
        return "reference_zone_pi"

    def reset(self):
        super().reset()
        self.zone_integral.clear()
        self._water_integral = 0.0

    def _command_zones(self, continuous, zones, obs, low, high):
        for vav, obs_index, indices in zones:
            if not indices:
                continue
            lo, hi = self._zone_band(obs, vav, low, high)
            temperature = self._denormalize_zone_temp(obs[obs_index])
            signed_error = self._deadband_error(temperature, lo, hi)
            effort, integral = pi_step(signed_error, self.zone_integral.get(vav, 0.0), self.zone_pi)
            self.zone_integral[vav] = integral
            damper = indices.get("supply_air_damper_percentage_command")
            reheat = indices.get("reheat_valve_percentage_command")
            if damper is not None:
                continuous[damper] = 2.0 * abs(effort) - 1.0
            if reheat is not None:
                continuous[reheat] = 2.0 * max(0.0, effort) - 1.0
