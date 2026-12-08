# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Tắt AHU và sưởi ở bước cuối ca tiện nghi."""

import numpy as np

from ..v3_cma.policy import V3Policy
from .constants import LastStepConstants


class V4Policy(LastStepConstants, V3Policy):
    def reset(self):
        super().reset()
        self.last_step_shutdown = False
        self.last_step_shutdowns = 0

    def _hours_to_end(self, obs, hour):
        if (self.now_col is None or not obs[self.now_col] > 0.5 or "evening_start_hour" not in self.meta
                or "hod_sin_000" not in self.col or "hod_cos_000" not in self.col):
            return np.inf
        remaining = self.day_end - hour
        return remaining if remaining > self.CLOCK_TOLERANCE_HOURS else np.inf

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        remaining = self._hours_to_end(obs, hour)
        self.last_step_shutdown = False
        if remaining <= 1.0 / self.STEPS_PER_HOUR + self.CLOCK_TOLERANCE_HOURS:
            mass = self.mass + self.MASS_RATE * (estimate - self.mass)
            pull = self._mode_load(now) + self.coupling * mass
            floating = (estimate + self.gain * pull) / (1.0 + self.gain * self.coupling)
            self.last_step_shutdown = bool(np.all(floating >= self.MIN_ZONE_K))
        if self.last_step_shutdown:
            self.last_step_shutdowns += 1
            engaged = False
        return low, high, now, engaged

    def _water_target(self, target, valve, obs, hour):
        if self.last_step_shutdown:
            return self.HOT_WATER_IDLE
        return super()._water_target(target, valve, obs, hour)

    def experiment_diagnostics(self):
        return {**super().experiment_diagnostics(), "last_step_shutdowns": self.last_step_shutdowns}
