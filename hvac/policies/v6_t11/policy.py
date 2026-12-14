from ..t11_1p5k.policy import T11Mixin
from ..v6_preflush.policy import V6Policy


class V6T11Policy(T11Mixin, V6Policy):
    """Lịch của notebook hồi phục, bắt đầu 06h Chủ nhật và chỉ nới trong tuần đầu."""

    def _enabled(self, day):
        return 288 + 7 * 12 <= self.k < 4 * 288 + 13 * 12
