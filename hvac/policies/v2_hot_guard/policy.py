# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Chốt áp suất Phoenix khi AHU không đủ công suất làm mát."""

import numpy as np

from ..v1_modular.policy import ModularHbdPolicy


class V2Policy(ModularHbdPolicy):
    COOL_PRESSURE_EXCESS_K = 1.0
    COOL_PRESSURE_FACTOR = 2.0
    COOL_PRESSURE_MIN_STEPS = 6
    COOL_OUTSIDE_EXCESS_K = 2.0
    COOL_DAMPER_LIMIT = .995

    def reset(self):
        super().reset()
        self.cooling_pressure_enabled = False
        self.cooling_pressure_streak = np.zeros(self.nz, dtype=np.int32)
        self.cooling_pressure_saturation = np.zeros(self.nz, dtype=np.int32)
        self.energy_cooling_guard_steps = 0

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        present = self.count_col is None or (np.isfinite(obs[self.count_col]) and obs[self.count_col] > 0.)
        self.cooling_pressure_enabled = now and engaged and present
        threshold = self.comfort[1] + self.COOL_PRESSURE_EXCESS_K
        hot = self.cooling_pressure_enabled & (high <= self.comfort[1]) & (estimate > threshold) & (self.seen > threshold)
        self.cooling_pressure_streak = np.where(hot, self.cooling_pressure_streak + 1, 0)
        return low, high, now, engaged

    def _pressure_trigger(self, group, plan, outside):
        if outside < self.comfort[1] + self.COOL_OUTSIDE_EXCESS_K:
            self.cooling_pressure_saturation[group] = 0
            return np.zeros(group.size, dtype=bool)
        limited = (plan["run"] and plan["setpoint"] <= self.SETPOINTS[0]) & (plan["damper"] >= self.COOL_DAMPER_LIMIT)
        hot_and_limited = limited & (self.cooling_pressure_streak[group] > 0)
        streak = np.where(hot_and_limited, self.cooling_pressure_saturation[group] + 1, 0)
        self.cooling_pressure_saturation[group] = streak
        return streak >= self.COOL_PRESSURE_MIN_STEPS

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        plan = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        trigger = self._pressure_trigger(group, plan, outside)
        if not self.cooling_pressure_enabled or not plan["run"] or plan["setpoint"] > self.SETPOINTS[0]:
            return plan
        if not trigger.any() or plan["pressure"] >= self.PRESSURES[-1]:
            return plan
        floor = min(self.PRESSURES[-1], plan["pressure"] * self.COOL_PRESSURE_FACTOR)
        keep = self.grid_p >= floor
        original = self.grid_p, self.grid_s, self.grid_r
        self.grid_p, self.grid_s, self.grid_r = (column[keep] for column in original)
        try:
            stronger = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        finally:
            self.grid_p, self.grid_s, self.grid_r = original
        if not stronger["run"]:
            return plan

        def cooling(choice):
            return choice["conductance"] * np.maximum(temp - choice["supply"], 0.) - choice["coil"]

        if np.any(cooling(stronger)[trigger] <= cooling(plan)[trigger]):
            return plan
        self.energy_cooling_guard_steps += 1
        return stronger

    def experiment_diagnostics(self):
        return {**super().experiment_diagnostics(), "energy_cooling_guard_steps": self.energy_cooling_guard_steps}
