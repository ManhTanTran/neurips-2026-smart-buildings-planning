"""Nhánh R3.1/R3.2 điều khiển damper và reheat theo nhu cầu từng zone."""

from dataclasses import dataclass
from math import isfinite

from smart_buildings.baselines.hybrid_policy import AHUMode, HybridHVACPolicy


@dataclass
class ModeIntegrals:
    heating: float = 0.0
    cooling: float = 0.0


def local_effort(demand, mode, state, damper_scale, reheat_scale, ki_per_step, limit):
    """Effort của damper/reheat. Tích phân tính bằng K·bước (bước 5 phút)."""
    if not isfinite(demand) or demand < 0:
        raise ValueError("Nhu cầu zone phải hữu hạn và không âm.")
    if mode is AHUMode.IDLE or demand == 0:
        state.heating = state.cooling = 0.0
        return 0.0, 0.0
    heating = mode is AHUMode.HEATING
    active, inactive = ("heating", "cooling") if heating else ("cooling", "heating")
    setattr(state, inactive, 0.0)
    damper_p = demand / damper_scale
    reheat_p = demand / reheat_scale if heating else 0.0
    integral = min(limit, getattr(state, active) + demand) if ki_per_step else 0.0
    if ki_per_step:
        # Cap the integral at the remaining actuator headroom so a smaller
        # demand can release the output on the next step.
        headroom = max(0.0, 1.0 - max(damper_p, reheat_p))
        integral = min(integral, headroom / ki_per_step)
    setattr(state, active, integral)
    adjustment = ki_per_step * integral
    return min(1.0, damper_p + adjustment), min(1.0, reheat_p + adjustment) if heating else 0.0


class ZoneDemandHybridPolicy(HybridHVACPolicy):
    """Giữ mode và HWS của hybrid, thay riêng đầu ra VAV bằng P hoặc PI."""

    def __init__(self, building_meta_data, action_spec, *, config, ki_per_step=0.0):
        if not isfinite(ki_per_step) or ki_per_step < 0:
            raise ValueError("Gain tích phân zone phải hữu hạn và không âm.")
        self._zone_integrals = {}
        self._ki_zone_per_step = ki_per_step
        super().__init__(building_meta_data, action_spec, config=config)

    def reset(self):
        super().reset()
        self._zone_integrals.clear()

    def _command_zone_actions(self, continuous, zone_features, modes):
        damper_field = "supply_air_damper_percentage_command"
        reheat_field = "reheat_valve_percentage_command"
        for vav in self._zone_ids:
            zone = zone_features[vav]
            mode = modes[self._zone_to_ahu[vav]]
            demand = (
                zone.heating_error_kelvin if mode is AHUMode.HEATING
                else zone.cooling_error_kelvin if mode is AHUMode.COOLING
                else 0.0
            )
            fractions = local_effort(
                demand, mode, self._zone_integrals.setdefault(vav, ModeIntegrals()),
                self.config.zone_damper_full_k, self.config.reheat_full_k,
                self._ki_zone_per_step, self.config.integral_limit,
            )
            for field, fraction in zip((damper_field, reheat_field), fractions):
                action_range = self._action_ranges[field]
                native = action_range.native_min + fraction * (action_range.native_max - action_range.native_min)
                continuous[self._zone_action_indices[vav][field]] = self._normalize_action(field, native)
