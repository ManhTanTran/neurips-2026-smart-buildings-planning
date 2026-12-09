"""Điểm đặt nước nóng 4C từ tải coil trên nền v3 CMA."""

import math

import numpy as np

from hvac.policies.v3_cma.policy import V3Policy


class V8Policy(V3Policy):
    USE_COIL_HOT_WATER = True
    OAT_FREEZING_K = 273.15
    OAT_FILTER_STEPS = 288
    TANK_CAPACITY_J_PER_K = 6.27e6
    HWS_PREF_BAR = 12.0
    HWS_HEADROOM_K = 4.0
    HWS_BOOST_BAR = 14.0
    HWS_IDLE_MARGIN_K = 1.5

    def reset(self):
        super().reset()
        self.last_action = None
        self.coil_oat_ema = None
        self.coil_gate_open = False
        self.coil_has_load = False
        self.coil_changed = False

    def _coil_water_target(self, water, supply, delivered):
        active = delivered > 1.0
        if not np.any(active):
            return self.HOT_WATER_IDLE

        drop = delivered[active].sum() * self.STEP_SECONDS / self.TANK_CAPACITY_J_PER_K
        target = np.max(supply[active] + delivered[active] / (self.COIL_WK * math.sqrt(self.HWS_PREF_BAR)))
        target += self.HWS_HEADROOM_K + drop

        lift = np.maximum(water - supply, 1.)
        valve_demand = delivered / (self.COIL_WK * lift)
        pressure = np.clip(np.max(valve_demand) ** 2 * self.PUMP_HEADROOM, 0., self.PUMP_MAX_BAR)
        if pressure > self.HWS_BOOST_BAR:
            target = max(target, water + self.HWS_HEADROOM_K)
        if water >= target + self.HWS_IDLE_MARGIN_K:
            return self.HOT_WATER_IDLE
        return float(np.clip(target, self.HOT_WATER_IDLE, self.HOT_WATER_BOOST))

    def _hot_water(self, water, supply, coil, conductance, continuous, discrete, obs, hour):
        delivered = super()._hot_water(water, supply, coil, conductance, continuous, discrete, obs, hour)
        self.coil_gate_open = False
        self.coil_has_load = bool(np.any(delivered > 1.0))
        self.coil_changed = False
        if not self.USE_COIL_HOT_WATER or not self.water_slot or self.water_col is None:
            return delivered
        if not self.outside_col or any(index is None for index in self.outside_col):
            return delivered

        outside = np.array([
            self._kelvin(obs[index], "outside_air_temperature_sensor", np.nan)
            for index in self.outside_col
        ])
        if not np.isfinite(outside).all():
            return delivered
        outside_mean = float(outside[self.zone_ahu].mean())
        if self.coil_oat_ema is None:
            self.coil_oat_ema = outside_mean
        else:
            self.coil_oat_ema += (outside_mean - self.coil_oat_ema) / self.OAT_FILTER_STEPS

        water_reading = self._kelvin(obs[self.water_col], "supply_water_temperature_sensor", np.nan)
        self.coil_gate_open = self.coil_oat_ema >= self.OAT_FREEZING_K
        if not self.coil_gate_open or not np.isfinite(water_reading):
            return delivered

        target = self._coil_water_target(water_reading, supply, delivered)
        index = self.water_slot[0]
        encoded = np.float32(self._encode(
            "supply_water_temperature_setpoint", target, self.WATER_MIN_K, self.WATER_MAX_K))
        self.coil_changed = bool(encoded != continuous[index])
        continuous[index] = encoded
        return delivered
