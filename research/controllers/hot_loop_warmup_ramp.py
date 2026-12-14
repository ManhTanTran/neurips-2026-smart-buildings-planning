"""Bù mục tiêu sưởi cho phòng có nguy cơ lạnh lúc bắt đầu giờ làm."""

import numpy as np


class WarmupRamp:
    """Áp dụng ramp 1 K/giờ có giới hạn trong khung sưởi sớm của Hot Loop."""

    warmup_limit_k = 0.6
    ramp_rate_k_per_hour = 1.0

    def reset(self):
        super().reset()
        self.warmup_adjusted_steps = 0
        self.warmup_adjusted_zone_steps = 0

    def _band(self, obs, temperature):
        low, high, mode = super()._band(obs, temperature)
        if (mode or self.warmup_limit_k <= 0.0 or self.comfort_soon_index is None
                or not obs[self.comfort_soon_index] > 0.5):
            return low, high, mode

        remaining = (self.start_hour - self._hour(obs)) % 24.0
        if not 0.0 < remaining <= self.parameters["precondition_hours"] + 1e-6:
            return low, high, mode

        # Phòng phải theo kịp ramp mới cần bù. Dùng nhiệt độ Hot Loop đã
        # hiệu chỉnh độ trễ và giữ giới hạn phục hồi của bộ điều khiển gốc.
        arrival = self.comfort_band[0] + self.parameters["comfort_margin"]
        target = arrival - remaining * self.ramp_rate_k_per_hour
        recovery = max(1.0, self.parameters["recovery_steps"])
        requested = temperature + np.maximum(target - temperature, 0.0) / recovery
        remaining_room = np.maximum(high - low - 0.05, 0.0)
        allowed = np.minimum(remaining_room, self.warmup_limit_k / recovery)
        lift = np.where(temperature < target, np.clip(requested - low, 0.0, allowed), 0.0)
        changed = int(np.count_nonzero(lift > 1e-6))
        self.warmup_adjusted_steps += int(changed > 0)
        self.warmup_adjusted_zone_steps += changed
        return low + lift, high, mode
