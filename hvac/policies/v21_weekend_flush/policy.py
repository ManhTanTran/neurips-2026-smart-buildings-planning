"""Mở rộng preflush v6 cho cửa sổ trước 06:00 thứ Hai."""

from ..v6_preflush.policy import V6Policy


class V21Policy(V6Policy):
    WEEKEND_WINDOW_HOURS = 3.5
    WEEKEND_OAT_ADVANTAGE_K = 1.0

    def reset(self):
        super().reset()
        self._early_window = False

    @property
    def WINDOW_HOURS(self):
        # Sai số giải mã sin/cos từ float32 tại đúng mốc 23:00.
        return self.WEEKEND_WINDOW_HOURS + 1.e-6 if self._early_window else super().WINDOW_HOURS

    @property
    def OAT_ADVANTAGE_K(self):
        return self.WEEKEND_OAT_ADVANTAGE_K if self._early_window else super().OAT_ADVANTAGE_K

    def _targets(self, obs, estimate, hour, day):
        wait = self._hours_to_start(hour, day)
        self._early_window = (
            self.WEEKEND_WINDOW_HOURS > super().WINDOW_HOURS
            and self.day_start == 6.0
            and (day == 6 or (day == 0 and hour < self.day_start))
            and super().WINDOW_HOURS < wait <= self.WEEKEND_WINDOW_HOURS + 1.e-6
        )
        return super()._targets(obs, estimate, hour, day)
