"""4A · Trọng số chi phí biên trên lưới và mô hình nhiệt của v6."""
import numpy as np

from ..v1_modular.dispatch import HbdDispatch
from ..v6_preflush.policy import V6Policy
from .cost import AlignedCostModel


class AlignedDispatch(HbdDispatch):
    COMPONENT_ENABLED = True

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if not self.COMPONENT_ENABLED:
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        gain, tie = self.gain[group], self.coupling[group]
        pull = load + tie * mass
        floating = (temp + gain * pull) / (1.0 + gain * tie)
        miss_off = np.maximum(low - floating, 0.0) + np.maximum(floating - high, 0.0)
        cost_off = self._comfort_weight * AlignedCostModel.shortfall_equiv_k(miss_off).sum()
        if not engaged or not cost_off:
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, False)
        weights = self.last_flow[group]
        back = float(np.sum(weights * temp) / max(np.sum(weights), 1e-9))
        p, s, r = self.grid_p, self.grid_s, self.grid_r
        need_low = (low - temp) / gain + tie * low - pull
        need_high = (high - temp) / gain + tie * high - pull
        _, flow, capacity, supply, coil, miss = self._operating_points(
            p, s, r, temp, low, high, pull, need_low, need_high, gain, tie, outside, water, max_flow, back,
        )
        mixed = r * back + (1.0 - r) * outside
        air = flow.sum(axis=1)
        fan = air / self.AIR_WK * np.maximum(p, self.PRESSURE_FLOOR) / self.FAN_EFFICIENCY * (2.0 - r)
        chiller = air * np.maximum(mixed - supply[:, 0], 0.0) / self.COOLING_COP
        cost = (self._elec_weight * (fan + chiller) + coil.sum(axis=1)
                + self._comfort_weight * AlignedCostModel.shortfall_equiv_k(miss).sum(axis=1))
        self.t5_active_step = True
        best = int(np.argmin(cost))
        if cost_off <= cost[best]:
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, False)
        return {"run": 1, "pressure": float(p[best]), "setpoint": float(s[best]), "recirc": float(r[best]),
                "damper": np.clip(flow[best] / np.maximum(capacity[best], 1e-9), self.DAMPER_FLOOR, 1.0),
                "conductance": flow[best], "supply": np.full(group.size, float(supply[best, 0])),
                "coil": coil[best], "miss": float(miss[best].sum())}


class V15APolicy(V6Policy, AlignedDispatch):
    """Giữ quy tắc preflush và chốt áp suất Phoenix qua chuỗi kế thừa v6."""

    def _targets(self, obs, estimate, hour, day):
        targets = super()._targets(obs, estimate, hour, day)
        if not self.COMPONENT_ENABLED:
            return targets
        _, _, now, _ = targets
        _, _, self._elec_weight, building_comfort = AlignedCostModel.marginal_weights(hour, day, self.na)
        self._comfort_weight = self.COMFORT_W_PER_K
        count = float(obs[self.count_col]) if self.count_col is not None else 0.0
        if now:
            if not self.sense_dead and np.isfinite(count) and count >= 1.0:
                share = min(1.0, max(2.0, self._capacity()) / count)
                self._comfort_weight = float(np.clip(building_comfort * share, self.COMFORT_W_PER_K, 200000.0))
            else:
                self._comfort_weight = float(np.clip(building_comfort / max(1, self.nz), self.COMFORT_W_PER_K, 60000.0))
        return targets
