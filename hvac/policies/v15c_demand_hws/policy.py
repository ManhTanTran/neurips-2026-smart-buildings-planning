"""4C · Đặt nhiệt độ bình theo nhu cầu coil đã cấp trong bước hiện tại."""
import numpy as np

from ..v6_preflush.policy import V6Policy


class V15CPolicy(V6Policy):
    COMPONENT_ENABLED = True
    TANK_CAPACITY_J_PER_K = 4180.0 * 1000.0 * 1.5
    HWS_HEADROOM_K = 4.0
    HWS_PREF_BAR = 12.0

    def reset(self):
        super().reset()
        self._hws_oat = None

    def _hot_water(self, water, supply, coil, conductance, continuous, discrete, obs, hour):
        delivered = super()._hot_water(water, supply, coil, conductance, continuous, discrete, obs, hour)
        if not self.COMPONENT_ENABLED or not self.water_slot or not self.outside_col:
            return delivered
        outside = np.array([self._kelvin(obs[c], "outside_air_temperature_sensor", np.nan)
                            if c is not None else np.nan for c in self.outside_col])
        if not np.all(np.isfinite(outside)):
            return delivered
        mean = float(outside[self.zone_ahu].mean())
        self._hws_oat = mean if self._hws_oat is None else self._hws_oat + (mean - self._hws_oat) / 288.0
        if self._hws_oat < 273.15:
            return delivered
        target = self.HOT_WATER_IDLE
        active = delivered > 1.0
        if np.any(active):
            drop = delivered[active].sum() * self.STEP_SECONDS / self.TANK_CAPACITY_J_PER_K
            lift = delivered[active] / (self.COIL_WK * np.sqrt(self.HWS_PREF_BAR))
            required = float(np.max(supply[active] + lift)) + self.HWS_HEADROOM_K + drop
            want = delivered[active] / (self.COIL_WK * np.maximum(water - supply[active], 1.0))
            if np.max(want) ** 2 * self.PUMP_HEADROOM > 14.0:
                required = max(required, water + 4.0)
            if water < required + 1.5:
                target = float(np.clip(required, self.HOT_WATER_IDLE, self.HOT_WATER_BOOST))
        index = self.water_slot[0]
        command = self._encode("supply_water_temperature_setpoint", target, self.WATER_MIN_K, self.WATER_MAX_K)
        self.t5_active_step = np.float32(command).tobytes() != continuous[index].tobytes()
        continuous[index] = command
        return delivered
