# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
# Nguồn và giấy phép nằm trong hvac/policies/v0_baseline.
"""Tối ưu AHU, van gió và công suất coil theo từng nhóm phòng."""

import math

import numpy as np


class HbdDispatch:
    USE_FAN_PRESSURE_MIDPOINT = False

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        """Cheapest operating point for one air handler. Returns a dict of commands."""
        gain = self.gain[group]
        tie = self.coupling[group]
        pull = load + tie * mass                       # everything that is not the air handler or coil
        need_low = (low - temp) / gain + tie * low - pull     # W needed to reach the lower limit
        need_high = (high - temp) / gain + tie * high - pull  # W allowed before crossing the upper limit
        floating = (temp + gain * pull) / (1.0 + gain * tie)
        miss_off = np.maximum(low - floating, 0.0) + np.maximum(floating - high, 0.0)
        cost_off = self.COMFORT_W_PER_K * float(miss_off.sum())
        off = {"run": 0, "pressure": 0.0, "setpoint": self.SUPPLY_MAX_K, "recirc": self.RECIRCULATION_CAP,
               "damper": np.full(group.size, self.DAMPER_FLOOR), "conductance": np.zeros(group.size),
               "supply": np.full(group.size, outside), "coil": np.zeros(group.size), "miss": float(miss_off.sum())}
        if cost_off <= 0.0 or not engaged:
            return off
        weights = self.last_flow[group]
        back = float(np.sum(weights * temp) / max(np.sum(weights), 1e-9))
        p, s, r = self.grid_p, self.grid_s, self.grid_r
        inputs = (temp, low, high, pull, need_low, need_high, gain, tie, outside, water, max_flow, back)
        cost, flow, capacity, supply, coil, miss = self._operating_points(p, s, r, *inputs)
        best = int(np.argmin(cost))
        if cost_off <= cost[best]:
            return off

        # Lượt tìm áp suất cao của chốt Phoenix dùng lưới đã lọc.
        if (self.USE_FAN_PRESSURE_MIDPOINT and p[best] > self.PRESSURES[0]
                and p.size == self.PRESSURES.size * self.SETPOINTS.size * self.RECIRCULATIONS.size):
            previous = self.PRESSURES[np.searchsorted(self.PRESSURES, p[best]) - 1]
            mid_p = np.array([(p[best] + previous) / 2])
            mid_s, mid_r = s[best:best + 1], r[best:best + 1]
            point = self._operating_points(mid_p, mid_s, mid_r, *inputs)
            if point[0][0] < cost[best]:
                p, s, r = mid_p, mid_s, mid_r
                _, flow, capacity, supply, coil, miss = point
                best = 0

        return {"run": 1, "pressure": float(p[best]), "setpoint": float(s[best]), "recirc": float(r[best]),
                "damper": np.clip(flow[best] / np.maximum(capacity[best], 1e-9), self.DAMPER_FLOOR, 1.0),
                "conductance": flow[best], "supply": np.full(group.size, float(supply[best, 0])),
                "coil": coil[best], "miss": float(miss[best].sum())}

    def _operating_points(self, p, s, r, temp, low, high, pull, need_low, need_high,
                          gain, tie, outside, water, max_flow, back):
        mixed = r * back + (1.0 - r) * outside
        supply = np.minimum(s, mixed)[:, None]                       # (C, 1)
        full = self.AIR_WK * max_flow[None, :] * np.sqrt(p / self.DESIGN_PRESSURE)[:, None]   # (C, Z)
        least = self.DAMPER_FLOOR * full
        hot = min(self.DISCHARGE_LIMIT, water)
        lo, hi = low[None, :], high[None, :]
        nl, nh = need_low[None, :], need_high[None, :]
        # heating branch: least air that lets the coil cover the need at the discharge limit
        heat = least * (supply - lo) < nl
        span = np.maximum(hot - lo, self.HEATING_SPAN_MIN_K)
        # The pump tops out at 20 bar, so a coil cannot give more than this however much
        # air passes it; air beyond the point where that heat reaches the discharge
        # limit only dilutes it with cold supply air.
        water_cap = self.COIL_WK * math.sqrt(self.PUMP_MAX_BAR) * np.maximum(water - supply, 0.0)       # (C, 1)
        useful = np.maximum(least, water_cap / np.maximum(hot - supply, self.HEATING_SPAN_MIN_K))
        g_heat = np.clip(np.maximum(least, nl / span), least, np.minimum(full, useful))
        warm_air = supply > lo + self.HEATING_SPAN_MIN_K
        g_warm = np.clip(nl / np.maximum(supply - lo, self.HEATING_SPAN_MIN_K), least, full)
        g_heat = np.where(warm_air, g_warm, g_heat)
        coil = np.clip(nl + g_heat * (lo - supply), 0.0,
                       np.minimum(g_heat * np.maximum(hot - supply, 0.0), water_cap))
        # cooling branch: just enough air at this supply temperature
        cool = least * (supply - hi) > nh
        g_cool = np.where(supply < hi - self.COOLING_SPAN_MIN_K, np.clip(-nh / np.maximum(hi - supply, self.COOLING_SPAN_MIN_K), least, full),
                          np.where(supply < temp[None, :], full, least))
        conductance = np.where(heat, g_heat, np.where(cool, g_cool, least))
        coil = np.where(heat, coil, 0.0)
        after = (temp[None, :] + gain[None, :] * (coil + conductance * supply + pull[None, :])) / (
            1.0 + gain[None, :] * (conductance + tie[None, :]))
        miss = np.maximum(lo - after, 0.0) + np.maximum(after - hi, 0.0)
        air = conductance.sum(axis=1)
        fan = air / self.AIR_WK * np.maximum(p, self.PRESSURE_FLOOR) / self.FAN_EFFICIENCY * (2.0 - r)
        chiller = air * np.maximum(mixed - supply[:, 0], 0.0) / self.COOLING_COP
        cost = (self.ELECTRIC_WEIGHT * (fan + chiller) + coil.sum(axis=1)
                + self.COMFORT_W_PER_K * miss.sum(axis=1))
        return cost, conductance, full, supply, coil, miss

