# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""HBD có chốt áp suất Phoenix và 15 tham số CMA-ES."""

from ..v2_hot_guard.policy import V2Policy
from .constants import CmaConstants


class V3Policy(CmaConstants, V2Policy):
    pass
