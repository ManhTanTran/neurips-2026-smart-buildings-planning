"""4B · Bổ sung nghiệm liên tục quanh điểm tốt nhất trên lưới CMA."""
import numpy as np

from ..v1_modular.dispatch import HbdDispatch
from ..v6_preflush.policy import V6Policy


class ContinuousDispatch(HbdDispatch):
    COMPONENT_ENABLED = True

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        args = (group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        if not self.COMPONENT_ENABLED or not engaged:
            return super()._dispatch(*args)
        off = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, False)
        if off["miss"] <= 0.0:
            return off
        gain, tie = self.gain[group], self.coupling[group]
        pull = load + tie * mass
        need_low = (low - temp) / gain + tie * low - pull
        need_high = (high - temp) / gain + tie * high - pull
        weights = self.last_flow[group]
        back = float(np.sum(weights * temp) / max(np.sum(weights), 1e-9))
        grid = self.grid_p, self.grid_s, self.grid_r
        inputs = (temp, low, high, pull, need_low, need_high, gain, tie, outside, water, max_flow, back)

        # Giữ toàn bộ lưới gốc, kể cả sàn áp suất do chốt Phoenix chọn.
        p_grid, s_grid, r_grid = grid
        denom = back - outside
        if abs(denom) > 0.2:
            anchor_p, anchor_s = np.meshgrid(np.unique(p_grid), self.SETPOINTS)
            p_grid, s_grid = np.r_[p_grid, anchor_p.ravel()], np.r_[s_grid, anchor_s.ravel()]
            r_grid = np.r_[r_grid, np.clip((anchor_s.ravel() - outside) / denom, 0, self.RECIRCULATION_CAP)]
        first = self._operating_points(p_grid, s_grid, r_grid, *inputs)
        best = int(np.argmin(first[0]))
        sat = np.unique(np.clip(s_grid[best] + np.array([-0.75, -0.35, 0, 0.35, 0.75]),
                                self.SETPOINTS[0], self.SETPOINTS[-1]))
        recirc = np.tile([r_grid[best], self.RECIRCULATION_CAP], (sat.size, 1))
        if abs(denom) > 0.2:
            recirc = np.column_stack((recirc, np.clip((sat - outside) / denom, 0, self.RECIRCULATION_CAP)))
        r = np.round(recirc.ravel(), 4)
        s = np.repeat(sat, recirc.shape[1])
        supply = np.minimum(s, r * back + (1 - r) * outside)[:, None]
        hot = min(self.DISCHARGE_LIMIT, water)
        heat_span = np.where(supply > low + 0.5, supply - low, np.maximum(hot - low, 0.5))
        heat = need_low / heat_span
        cool = np.where(supply < high - 0.3, -need_high / np.maximum(high - supply, 0.3), 0.0)
        required = np.maximum(np.where(need_low > 0, heat, cool), 0.0)
        p_min = float(self.grid_p.min())
        p_star = np.clip(self.DESIGN_PRESSURE * np.max(
            (required / np.maximum(self.AIR_WK * max_flow, 1e-6)) ** 2, axis=1), p_min, self.DESIGN_PRESSURE)
        p = np.r_[p_grid, p_star, np.minimum(self.DESIGN_PRESSURE, p_star * 1.03), np.full(s.size, p_min)]
        s, r = np.r_[s_grid, np.tile(s, 3)], np.r_[r_grid, np.tile(r, 3)]
        cost, flow, capacity, supply, coil, miss = self._operating_points(p, s, r, *inputs)
        # Các điểm vượt lưu lượng khả dụng không thể thực thi đúng theo dự báo.
        cost = np.where(flow.sum(axis=1) <= 20.0 * self.AIR_WK, cost, np.inf)
        best = int(np.argmin(cost))
        self.t5_active_step = True
        if self.COMFORT_W_PER_K * off["miss"] <= cost[best]:
            return off
        return {"run": 1, "pressure": float(p[best]), "setpoint": float(s[best]), "recirc": float(r[best]),
                "damper": np.clip(flow[best] / np.maximum(capacity[best], 1e-9), self.DAMPER_FLOOR, 1.0),
                "conductance": flow[best], "supply": np.full(group.size, float(supply[best, 0])),
                "coil": coil[best], "miss": float(miss[best].sum())}


class V15BPolicy(V6Policy, ContinuousDispatch):
    """Giữ mô hình chi phí, điểm đặt nước nóng và bộ quan sát của v6."""
