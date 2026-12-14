"""Can thiệp hữu hạn chỉ dùng trong phép đo T11."""
import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy


MORNING = ("P0", "S-60", "S-30", "S+30", "S+60", "Z")
DAY = ("P0", "C05-1", "C05-3", "C10-1", "C10-3", "H05-1", "H05-3", "H10-1", "R03-1", "Z")


class T11Policy(V6Policy):
    def reset(self):
        super().reset()
        self.arm, self.until, self.noise_until = "P0", 0, 0

    def intervene(self, arm, until):
        if arm not in MORNING + DAY or until < self.k:
            raise ValueError("Phương án hoặc thời hạn không hợp lệ.")
        self.arm, self.until, self.noise_until = arm, until, 0

    def _shifted_lead(self, estimate):
        # Cùng phép tính HbdSchedule, dịch SAU khi cắt ngưỡng và học lead_scale.
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise,
                         self.BASE_MARGIN, self.MAX_MARGIN)
        gap = float(np.maximum(self.comfort[0] + margin - estimate,
                               estimate - (self.comfort[1] - margin)).max())
        lead = np.clip((self.LEAD_BASE_HOURS + self.LEAD_HOURS_PER_K * max(gap, 0.0))
                       * self.lead_scale, self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS)
        return max(0., float(lead) - int(self.arm[1:]) / 60)

    def _targets(self, obs, estimate, hour, day):
        if self.k >= self.until:
            self.arm = "P0"
        arm = self.arm
        if arm == "P0":
            return super()._targets(obs, estimate, hour, day)
        if arm.startswith("S"):
            # Ép riêng ngưỡng lead trong một lần gọi. Giữ nguyên wait, ramp và xả gió.
            shift = self._shifted_lead(estimate)
            self.LEAD_MIN_HOURS = self.LEAD_MAX_HOURS = shift
            try:
                return super()._targets(obs, estimate, hour, day)
            finally:
                del self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS

        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        if not engaged:
            return low, high, now, engaged
        if not now:
            if arm == "Z" and hour < self.day_start:
                low = np.minimum(low + .02, high - .2)
        elif self.cooling_pressure_enabled:  # v6 đã kiểm tra có người
            if arm == "R03-1":
                low, high = low - .3, high + .3
            elif arm.startswith("H"):
                low = np.minimum(low + int(arm[1:3]) / 10, high - .2)
            else:
                cut = .02 if arm == "Z" else int(arm[1:3]) / 10
                high = np.maximum(high - cut, low + .2)
            if self.k < self.noise_until:
                high = np.maximum(high - .02, low + .2)
        return low, high, now, engaged
