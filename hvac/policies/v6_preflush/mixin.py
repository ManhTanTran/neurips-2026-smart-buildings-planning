"""Bổ sung làm mát sớm vào đúng đường điều khiển của notebook CMA đã nộp."""

from collections import deque
import math

import numpy as np


class PreflushControl:
    PREFLUSH_ENABLED = True
    WINDOW_HOURS = 3.5
    OAT_ADVANTAGE_K = 1.0
    OAT_UPPER_MARGIN_K = 1.5
    OAT_DAILY_MARGIN_K = 2.0
    COLD_BUFFER_K = 0.25
    FLUSH_PRESSURE_PA = 200.0
    FLUSH_DAMPER_MAX = 0.35

    def reset(self):
        super().reset()
        self._flush_oat = deque(maxlen=288)
        self.flush_diagnostic = {}
        self.flush_plans = []

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self.flush_plans = []
        self.flush_diagnostic = {"lý_do": "tắt tính năng", "quyết_định": False}
        if not self.PREFLUSH_ENABLED:
            return low, high, now, engaged

        outside = np.array([
            self._kelvin(obs[c], "outside_air_temperature_sensor", np.nan)
            if c is not None else np.nan for c in self.outside_col
        ])
        if not outside.size or not np.all(np.isfinite(outside)):
            self.flush_diagnostic["lý_do"] = "thiếu cảm biến ngoài trời"
            return low, high, now, engaged

        # Phase 5 lấy trung bình theo phòng, kể cả các tòa có nhiều AHU.
        oat = float(outside[self.zone_ahu].mean())
        self._flush_oat.append(oat)
        avg_oat = float(np.mean(self._flush_oat))
        wait = self._hours_to_start(hour, day)
        count = float(obs[self.count_col]) if self.count_col is not None else 0.0
        cold_stop = self.comfort[0] + self.COLD_BUFFER_K
        self.flush_diagnostic.update({"giờ": hour, "ngày": day, "chờ_giờ": wait,
                                      "oat_k": oat, "oat_24h_k": avg_oat})
        if not (0.0 < wait <= self.WINDOW_HOURS) or now or engaged or count != 0.0:
            reason = "ngoài cửa sổ hoặc CMA đang vận hành hoặc có người"
        elif not (avg_oat > self.comfort[0] - self.OAT_DAILY_MARGIN_K
                  and oat < self.comfort[1] - self.OAT_UPPER_MARGIN_K
                  and oat < float(np.mean(estimate)) - self.OAT_ADVANTAGE_K):
            reason = "gió ngoài chưa phù hợp"
        elif not np.any((estimate > cold_stop) & (self.seen > cold_stop)):
            reason = "phòng đã chạm biên dừng"
        else:
            pick, reason = self._choose_preflush(obs, estimate, outside, hour, day, wait)
            self.flush_diagnostic["quyết_định"] = bool(pick)
        self.flush_diagnostic["lý_do"] = reason
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        args = (group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        if not self.flush_diagnostic["quyết_định"]:
            return super()._dispatch(*args)

        plan = self._outside_air_plan(group, temp, load, mass, outside, max_flow)
        if plan is None:
            return super()._dispatch(*args)
        self.flush_plans.append({"ahu": int(self.zone_ahu[group[0]]), "oat_k": outside,
                                 "áp_suất_pa": plan["pressure"], "sưởi": False,
                                 "lạnh_cơ_khí": False, "nhiệt_gió_cấp_k": outside})
        return plan

    def _outside_air_plan(self, group, temp, load, mass, outside, max_flow):
        cold_stop = self.comfort[0] + self.COLD_BUFFER_K
        if (outside >= self.comfort[1] - self.OAT_UPPER_MARGIN_K
                or outside >= float(np.mean(temp)) - self.OAT_ADVANTAGE_K
                or np.any(np.minimum(temp, self.seen[group]) <= max(cold_stop, outside))):
            return None

        # Giải cùng cân bằng nhiệt một bước của CMA để giới hạn lưu lượng gió lạnh.
        gain, tie = self.gain[group], self.coupling[group]
        pull = load + tie * mass
        full = self.AIR_WK * max_flow * math.sqrt(self.FLUSH_PRESSURE_PA / self.DESIGN_PRESSURE)
        capacity = (temp - cold_stop) / gain + pull - tie * cold_stop
        if np.any(capacity <= 0.0):
            return None
        damper = np.full(group.size, self.FLUSH_DAMPER_MAX)
        if outside < cold_stop:
            damper = np.minimum(damper, capacity / ((cold_stop - outside) * full))
        if np.any(damper < self.DAMPER_FLOOR):
            return None
        # Bộ mô phỏng dùng lưu lượng tối đa 20 m³/s trên mỗi AHU.
        damper *= min(1.0, 20.0 * self.AIR_WK / float(full @ damper))
        if np.any(damper < self.DAMPER_FLOOR):
            return None
        return {"run": 1, "pressure": self.FLUSH_PRESSURE_PA, "setpoint": 305.0,
                "recirc": 0.0, "damper": damper, "conductance": full * damper,
                "supply": np.full(group.size, outside), "coil": np.zeros(group.size), "miss": 0.0}


class RulePreflush:
    WARM_MARGIN_K = 0.75

    def _choose_preflush(self, obs, estimate, outside, hour, day, wait):
        near_upper = bool(np.any(estimate >= self.comfort[1] - self.WARM_MARGIN_K))
        return near_upper, "phòng cách biên trên tối đa 0,75 K" if near_upper else "phòng còn xa biên trên"
