# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Tận dụng nhiệt còn lại trong bình nước nóng trước khi hết ca."""

import numpy as np

from ..v4_last_step.policy import V4Policy
from .constants import TankDrainConstants


class V5Policy(TankDrainConstants, V4Policy):
    def reset(self):
        super().reset()
        self.tank_drain_steps = 0

    def _water_target(self, target, valve, obs, hour):
        target = super()._water_target(target, valve, obs, hour)
        remaining = self._hours_to_end(obs, hour)
        if remaining <= self.DRAIN_HOURS + self.CLOCK_TOLERANCE_HOURS and np.all(valve < self.DRAIN_VALVE_LIMIT):
            self.tank_drain_steps += 1
            return self.DRAIN_WATER_K
        return target

    def experiment_diagnostics(self):
        return {**super().experiment_diagnostics(), "tank_drain_steps": self.tank_drain_steps}
