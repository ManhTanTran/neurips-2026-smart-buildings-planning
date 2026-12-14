"""Biến thể D · Dự báo nhiệt bằng RLS hình học và biên sai số RMS."""
import numpy as np

from .geometry import extract_building_geometry
from .observer import AdaptiveRLSObserver, geometry_prior


class GeometryRLSControl:
    COMPONENT_ENABLED = True
    RLS_DEFAULT_OUTSIDE_K = 290.0
    RLS_HISTORY_STEPS = 4

    def reset(self):
        super().reset()
        self._rls = None
        self._rls_context = []
        if not self.COMPONENT_ENABLED or not self.na:
            return
        if not hasattr(self, "_rls_geometry"):
            try:
                self._rls_geometry = extract_building_geometry(self.meta)
            except (ValueError, IndexError, TypeError):
                return
        geom = self._rls_geometry
        if geom.used_fallback or geom.zones != self.zones:
            return
        self._rls = AdaptiveRLSObserver(
            geom.area_m2, geom.ext_wall_length_m, geom.int_wall_length_m,
            geom.neighbor_weights, geometry_prior(geom),
        )
        # Giữ tốc độ thích nghi hiện có của v3 cho các hệ số cùng vai trò.
        self._rls.DISTURBANCE_RATE = self.DISTURBANCE_RATE
        self._rls.GAIN_RATE = self.GAIN_RATE

    def _decide(self, obs):
        if self._rls is None:
            return super()._decide(obs)
        obs = np.asarray(obs, dtype=float).reshape(-1)
        outside = np.array([self._kelvin(obs[c], "outside_air_temperature_sensor", self.RLS_DEFAULT_OUTSIDE_K)
                            if c is not None else self.RLS_DEFAULT_OUTSIDE_K for c in self.outside_col])
        raw_count = float(obs[self.count_col]) if self.count_col is not None and not self.sense_dead else 0.0
        count = raw_count if np.isfinite(raw_count) and raw_count >= 0.0 else 0.0
        self._rls_outside = outside[self.zone_ahu]
        action = super()._decide(obs)
        self._rls_context.append((self._rls_outside, count))
        if len(self._rls_context) > self.RLS_HISTORY_STEPS:
            del self._rls_context[0]
        self.t5_active_step = True
        return action

    def _observe(self, reading):
        rls = self._rls
        if rls is None:
            return super()._observe(reading)
        if len(self.applied) >= 2 and len(self._rls_context) >= 2:
            record = self.applied[-2]
            outside, count = self._rls_context[-2]
            changed = len(self.applied) >= 3 and self.applied[-3][3] != record[3]
            result = rls.observe(reading, *record[:3], bool(record[3]), outside, changed, count)
        else:
            result = rls.observe(reading, np.zeros(self.nz), reading, np.zeros(self.nz), True, reading, False)
        self.innovation, self.sensitivity = result
        self.seen = reading.copy()
        self.mass, self.gain, self.load, self.noise = rls.mass, rls.gain, rls.load, rls.noise
        self.coupling = rls.total_tie()
        self.mode_step = rls.mode_step

    def _step_model(self, temperature, record, load):
        if self._rls is None:
            return super()._step_model(temperature, record, load)
        outside = self._rls_context[-1][0] if self._rls_context else self._rls_outside
        return self._rls.predict_step(temperature, *record[:3], load, self._rls.mass, outside)

    def _targets(self, obs, estimate, hour, day):
        self._rls_estimate = estimate
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        if self._rls is None or not (now and engaged):
            return low, high, now, engaged
        margin = np.clip(0.035 + 1.645 * np.sqrt(self._rls.rms_sq), 0.035, 0.35)
        old = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise, self.BASE_MARGIN, self.MAX_MARGIN)
        released = self.OCC_ENABLED and not self.sense_dead and not self.day_off and self.leaving
        active = ~self.released if released else np.ones(self.nz, dtype=bool)
        low = np.where(active, np.clip(low + margin - old, 285.0, self.comfort[1] - 0.1), low)
        high = np.where(active, np.clip(high - margin + old, low + 0.1, 305.0), high)
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if self._rls is not None:
            ext, _, interior = self._rls.conductances()
            neighbors = self._rls.nbr_weights[group] @ self._rls_estimate
            # Gộp hai dòng nhiệt vào vế nguồn để dùng nguyên solver và chốt Phoenix của v6.
            load = load + ext[group] * (outside - mass) + interior[group] * (neighbors - mass)
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
