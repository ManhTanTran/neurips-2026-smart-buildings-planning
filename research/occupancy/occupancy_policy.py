"""Điều khiển dải nhiệt từng phòng theo xác suất trống đã hiệu chỉnh."""

import numpy as np

from .base_policy import ColdTankPolicy
from .online import AFTERNOON, OCCUPANCY_NORM, OccupancyPolicy


class GuardedOccupancyPolicy(OccupancyPolicy):
    """ColdTank với chốt lịch người, kiểm tra cảm biến và sàn nhiệt 278 K."""

    MIN_ROOM_K = 278.0
    FULL_SETBACK_K = 4.0

    def __init__(self, meta, spec):
        super().__init__(meta, spec)
        self.disabled_reason = None
        self.previous_total = None
        self.chosen_steps = 0
        self.probability = None
        self.room_temperature = None

    def get_action(self, obs):
        self.relaxed.fill(False)
        self.probability = None
        if self.MODELS is not None and self.disabled_reason is None:
            self.update_relaxation(np.asarray(obs, dtype=float).reshape(-1))
        action = ColdTankPolicy.get_action(self, obs)
        self.chosen_steps += int(self.relaxed.sum())
        return action

    def depth_limits(self, low, high):
        if self.SETBACK_K is None:
            return (
                np.full_like(low, self.MIN_ROOM_K),
                np.maximum(high, self.parameters["standby_maximum"]),
            )
        return np.maximum(low - self.SETBACK_K, self.MIN_ROOM_K), high + self.SETBACK_K

    def update_relaxation(self, obs):
        people = float(obs[self.occupancy_index])
        zone = obs[self.zone_cols] * self.zone_scale[0] + self.zone_scale[1]
        ahu = obs[self.ahu_cols]
        plant = obs[self.plant_cols]
        clock = [obs[self.field_index[key]] for key in ("hod_sin_000", "hod_cos_000") if key in self.field_index]
        flags = np.array([people, obs[self.comfort_now_index], *clock])
        temp = zone[:, 0]
        if (not all(np.isfinite(values).all() for values in (flags, zone, ahu, plant))
                or np.any((temp < 150.0) | (temp > 450.0))):
            self.disabled_reason = "Cảm biến không hợp lệ."
            return
        self.normalized_people |= people < 0
        total = round(people * (OCCUPANCY_NORM + 1) + OCCUPANCY_NORM) if self.normalized_people else round(people)
        if not 0 <= total <= 2 * self.n_zones:
            self.disabled_reason = "Tổng người ngoài miền hợp lệ."
            return
        minute = round(self._hour(obs) * 60) % 1440
        # Quan sát đúng 13:00 có thể chứa lượt đến hợp lệ ở 12:55.
        if (minute > AFTERNOON[0] and self.previous_total is not None and total > self.previous_total):
            self.disabled_reason = "Tổng người tăng sau 13 giờ."
            return
        self.previous_total = total
        try:
            p = self.detector.step(zone, ahu, plant, total, minute, obs[self.comfort_now_index] > .5)
        except (ValueError, FloatingPointError):
            self.disabled_reason = "Mô hình không xử lý được đầu vào."
            return
        if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
            self.disabled_reason = "Xác suất phòng trống không hợp lệ."
            return
        if not AFTERNOON[0] <= minute < AFTERNOON[1] or total == 0:
            return
        self.probability = p
        self.room_temperature = temp

    def _band(self, obs, temperature):
        low, high, comfort = ColdTankPolicy._band(self, obs, temperature)
        p = self.probability
        if p is None:
            return low, high, comfort
        lower, upper = self.depth_limits(low, high)
        depth = np.maximum(low - lower, upper - high)
        benefit = self.FULL_BENEFIT / self.n_zones * np.minimum(depth / self.FULL_SETBACK_K, 1.0)
        penalty = .12 * depth / self.previous_total
        self.relaxed[:] = (p * benefit > (1.0 - p) * penalty) & (self.room_temperature > self.MIN_ROOM_K)
        return np.where(self.relaxed, lower, low), np.where(self.relaxed, upper, high), comfort
