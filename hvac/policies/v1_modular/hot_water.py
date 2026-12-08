# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
# Nguồn và giấy phép nằm trong hvac/policies/v0_baseline.
"""Áp suất bơm, van sưởi và điểm đặt nhiệt độ nước nóng."""

import math

import numpy as np


class HbdHotWater:
    def _hot_water(self, water, supply, coil, conductance, continuous, discrete, obs, hour):
        # Hot water: one pump pressure for the hungriest coil, each valve its own share.
        lift = np.maximum(water - supply, 1.0)
        want = coil / (self.COIL_WK * lift)
        pressure = float(np.clip(np.max(want) ** 2 * self.PUMP_HEADROOM, 0.0, self.PUMP_MAX_BAR)) if np.any(coil > self.PUMP_MIN_COIL_W) else 0.0
        if pressure > 0.0:
            valve = np.clip(want / math.sqrt(pressure), 0.0, 1.0)
            discrete[-1] = 1
            self.heat_clock = 0
        else:
            valve = np.zeros(self.nz)
            self.heat_clock += 1
        delivered = np.minimum(self.COIL_WK * math.sqrt(pressure) * valve * np.maximum(water - supply, 0.0),
                               conductance * np.maximum(self.DISCHARGE_LIMIT - supply, 0.0))
        continuous[self.valve_slot] = self._encode("reheat_valve_percentage_command", valve, 0.0, 1.0)
        if self.water_slot:
            if pressure > self.BOOST_PRESSURE_BAR:
                self.boost_until = self.k + self.BOOST_STEPS        # coils near their limit: run the loop hotter
            target = self.HOT_WATER_IDLE
            if self.heat_clock < self.WATER_COOLDOWN_STEPS:
                target = self.HOT_WATER_BOOST if self.k < self.boost_until else self.HOT_WATER_ACTIVE
            target = self._water_target(target, valve, obs, hour)
            continuous[self.water_slot[0]] = self._encode(
                "supply_water_temperature_setpoint", target, self.WATER_MIN_K, self.WATER_MAX_K)
        if len(self.pressure_slot) > self.na:
            continuous[self.pressure_slot[-1]] = self._encode("differential_pressure_setpoint", pressure, 0.0, self.PUMP_MAX_BAR)
        return delivered

    def _water_target(self, target, valve, obs, hour):
        return target

