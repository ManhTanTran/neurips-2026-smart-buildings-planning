"""Mức trữ lạnh được khóa từ đầu đêm. M0 kế thừa mọi chốt của v6."""
import numpy as np

from ..v6_preflush.policy import V6Policy


class V22Policy(V6Policy):
    STOP_K = (None, 296.0, 295.0, 294.25, 293.0, 292.0)

    def reset(self):
        super().reset()
        self.level = 0
        self.cold_block = False

    def _targets(self, obs, estimate, hour, day):
        self.cold_block = False
        if self.level:
            wait = self._hours_to_start(hour, day)
            self.WINDOW_HOURS = 11.0 + 1e-6
            if self.count_col is None or day is None or (self.level >= 4 and wait <= 1.0 + 1e-6):
                self.WINDOW_HOURS = 0.0
            self.COLD_BUFFER_K = self.STOP_K[self.level] - self.comfort[0]
            self.OAT_DAILY_MARGIN_K = np.inf
            # Cho phép đúng ngưỡng chênh nhiệt trong phép so sánh nghiêm của v6.
            self.OAT_ADVANTAGE_K = (2.0 if wait > 3.5 + 1e-6 else 1.0) - 1e-10
        else:
            for key in ("WINDOW_HOURS", "COLD_BUFFER_K", "OAT_DAILY_MARGIN_K", "OAT_ADVANTAGE_K"):
                self.__dict__.pop(key, None)
        return super()._targets(obs, estimate, hour, day)

    def _choose_preflush(self, obs, estimate, outside, hour, day, wait):
        if self.level:
            return True, "đã chọn mức trữ lạnh"
        return super()._choose_preflush(obs, estimate, outside, hour, day, wait)

    def _outside_air_plan(self, group, temp, load, mass, outside, max_flow):
        stop = self.comfort[0] + self.COLD_BUFFER_K
        mean = float(np.mean(temp))
        if (outside < self.comfort[1] - self.OAT_UPPER_MARGIN_K
                and outside < mean - self.OAT_ADVANTAGE_K
                and mean >= stop + 0.5
                and np.min(np.minimum(temp, self.seen[group])) <= stop):
            self.cold_block = True
        return super()._outside_air_plan(group, temp, load, mass, outside, max_flow)
