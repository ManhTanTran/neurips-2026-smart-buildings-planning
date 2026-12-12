from ..v3_cma.policy import V3Policy
from .mixin import PreflushControl, RulePreflush


class V6Policy(PreflushControl, RulePreflush, V3Policy):
    """Làm mát sớm bằng gió ngoài theo quy tắc v6."""
