"""Ghép mixin T1 với nền v6 như notebook thử nghiệm."""
from ..v6_preflush.policy import V6Policy
from .policy import PulseCoast


class V11Policy(PulseCoast, V6Policy):
    pass
