"""Lắp bộ quan sát hình học vào policy v6 dạng module."""

from ..v6_preflush.policy import V6Policy
from .component import GeometryRLSControl


class V15DPolicy(GeometryRLSControl, V6Policy):
    """Bản v15d trên v6_preflush."""
