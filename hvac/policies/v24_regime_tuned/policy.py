"""Đổi bộ ấm/lạnh từ cảm biến hiện tại theo cách của une-vie-à-viber."""
import numpy as np

from ..v6_preflush.policy import V6Policy


def weather_step(ema, regime, kelvin):
    if not np.isfinite(kelvin):
        return ema, regime
    first = ema is None
    ema = kelvin if first else ema + (kelvin - ema) / 288
    half = 0 if first else 2
    if ema < 268.15 - half:
        regime = "cold"
    elif ema > 268.15 + half:
        regime = "warm"
    return ema, regime


class V24Policy(V6Policy):
    warm = {}
    cold = {}

    def _use(self, regime):
        overrides = getattr(self, regime)
        for key in self.warm.keys() | self.cold.keys():
            setattr(self, key, overrides.get(key, getattr(V6Policy, key)))
        self.regime = regime

    def reset(self):
        self._use("warm")
        super().reset()
        self.outside_ema = None
        self.regime_switches = 0
        self.last_action = None
        self.debug = None

    def _decide(self, obs):
        row = np.asarray(obs).reshape(-1)
        readings = [self._kelvin(row[i], "outside_air_temperature_sensor", np.nan)
                    for i in self.outside_col if i is not None]
        if readings and np.all(np.isfinite(readings)):
            self.outside_ema, regime = weather_step(self.outside_ema, self.regime, np.mean(readings))
            if regime != self.regime:
                old_capacity = self.ZONE_J_PER_M2K
                self._use(regime)
                self.regime_switches += 1
                self.gain0 = self.STEP_SECONDS / (self.ZONE_J_PER_M2K * self.area)
                self.gain = np.clip(self.gain * (old_capacity / self.ZONE_J_PER_M2K),
                                    0.35 * self.gain0, 3.0 * self.gain0)
                self.coupling = self.MASS_W_PER_M2K * self.area
        return super()._decide(obs)
