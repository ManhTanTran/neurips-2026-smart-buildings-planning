"""Ablation VAV cho controller dựa trên PID Water."""

from math import inf, isfinite

from smart_buildings.baselines.hybrid_policy import AHUMode
from zone_demand_hybrid import ModeIntegrals, local_effort


def make_pid_zone_demand(parent, *, ki_per_step=0.0):
    if not isfinite(ki_per_step) or ki_per_step < 0:
        raise ValueError("Gain tích phân zone phải hữu hạn và không âm.")

    class ZoneDemandPID(parent):
        def __init__(self, meta, spec):
            self._zone_integrals = {}
            super().__init__(meta, spec)

        def reset(self):
            super().reset()
            self._zone_integrals.clear()

        def _command_zones(self, continuous, zones, obs, low, high):
            config = getattr(self, "zone_pi", None)
            if config is None:
                damper_scale, reheat_scale, limit = self.zone_damper_full_k, self.REHEAT_FULL_K, self.integral_limit
            else:
                damper_scale = reheat_scale = 1.0 / config.kp if config.kp else inf
                limit = config.integral_limit
            fields = ("supply_air_damper_percentage_command", "reheat_valve_percentage_command")
            for vav, obs_index, indices in zones:
                if not indices:
                    continue
                lo, hi = self._zone_band(obs, vav, low, high)
                temp = self._denormalize_zone_temp(obs[obs_index])
                error = self._deadband_error(temp, lo, hi)
                mode = AHUMode.HEATING if error > 0 else AHUMode.COOLING if error < 0 else AHUMode.IDLE
                fractions = local_effort(
                    abs(error), mode, self._zone_integrals.setdefault(vav, ModeIntegrals()),
                    damper_scale, reheat_scale, ki_per_step, limit,
                )
                for field, fraction in zip(fields, fractions):
                    if field in indices:
                        continuous[indices[field]] = 2.0 * fraction - 1.0

    return ZoneDemandPID
