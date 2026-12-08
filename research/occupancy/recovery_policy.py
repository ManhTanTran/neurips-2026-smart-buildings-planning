"""Thử ngừng nới sớm và đẩy nhịp hồi nhiệt sáng của các phòng đã nới."""

import numpy as np

from .online import OccupancyPolicy
from .occupancy_policy import GuardedOccupancyPolicy


class RecoveryTiming:
    """Giữ nguyên cách tính xác suất và theo dõi phòng đã nới trong một ngày."""

    CUTOFF_MINUTE = 19 * 60
    EARLY_MINUTES = 0

    def __init__(self, meta, spec):
        super().__init__(meta, spec)
        self.recovery_minute = None
        self.relaxed_today = np.zeros(self.n_zones, dtype=bool)
        self.relaxed_yesterday = self.relaxed_today.copy()
        self.recovery_steps = 0

    def get_action(self, obs):
        flat = np.asarray(obs).reshape(-1)
        hour = self._hour(flat)
        minute = round(hour * 60) % 1440 if np.isfinite(hour) else None
        if minute is not None and self.recovery_minute is not None and minute < self.recovery_minute:
            # Lùi đồng hồ giữa đêm do DST không phải là sang ngày mới.
            if self.recovery_minute - minute > 12 * 60:
                self.relaxed_yesterday[:] = self.relaxed_today
                self.relaxed_today.fill(False)
        self.recovery_minute = minute
        action = super().get_action(obs)
        self.relaxed_today |= self.relaxed
        # Bản thử cũ ghi p từng phòng để chấm. P4.6 ghi điểm và đếm chọn
        # từng bước riêng, tránh giữ danh sách đó suốt episode 30 ngày.
        self.log.clear()
        return action

    def _band(self, obs, temperature):
        if self.recovery_minute is None or self.recovery_minute >= self.CUTOFF_MINUTE:
            self.relaxed.fill(False)
            if hasattr(self, "probability"):
                self.probability = None
        low, high, comfort = super()._band(obs, temperature)
        if (self.recovery_minute is None or not self.EARLY_MINUTES or comfort or not self.relaxed_yesterday.any()
                or getattr(self, "disabled_reason", None) is not None
                or self.comfort_soon_index is None or not obs[self.comfort_soon_index] > .5):
            return low, high, comfort

        remaining = self.start_hour * 60 - self.recovery_minute
        horizon = float(self.parameters["precondition_hours"]) * 60
        if not 0 < remaining <= horizon + self.EARLY_MINUTES:
            return low, high, comfort
        # Đi trước đường hồi nhiệt hiện tại tối đa 30 phút, chỉ khi tín hiệu
        # công khai xác nhận giờ tiện nghi sắp bắt đầu. Không đổi lịch cả tòa.
        progress = np.clip(1 - remaining / (horizon + self.EARLY_MINUTES), 0., 1.)
        margin = self.parameters["comfort_margin"]
        target_low = self.eco_band[0] + progress * (self.comfort_band[0] - self.eco_band[0]) + margin
        target_high = self.eco_band[1] + progress * (self.comfort_band[1] - self.eco_band[1]) - margin
        warmer = self.relaxed_yesterday & (temperature < target_low) & (low < target_low)
        cooler = self.relaxed_yesterday & (temperature > target_high) & (high > target_high)
        self.recovery_steps += int((warmer | cooler).sum())
        low = np.where(warmer, np.minimum(target_low, high - .05), low)
        high = np.where(cooler, np.maximum(target_high, low + .05), high)
        return low, high, comfort


class LegacyRecoveryPolicy(RecoveryTiming, OccupancyPolicy):
    """Giữ cách chọn phòng của đối chứng P4.0."""


class GuardedRecoveryPolicy(RecoveryTiming, GuardedOccupancyPolicy):
    """Giữ cách chọn phòng và các chốt của đối chứng P4.5."""
