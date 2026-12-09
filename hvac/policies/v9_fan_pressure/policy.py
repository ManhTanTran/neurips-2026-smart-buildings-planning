# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""V3 CMA với một ứng viên áp suất trung gian cho mỗi AHU đủ điều kiện."""

from ..v3_cma.policy import V3Policy


class V9Policy(V3Policy):
    USE_FAN_PRESSURE_MIDPOINT = True

    def reset(self):
        super().reset()
        self.last_action = None
