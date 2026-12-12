from ..v4_last_step.policy import V4Policy
from ..v6_preflush.mixin import PreflushControl, RulePreflush


class V7Policy(PreflushControl, RulePreflush, V4Policy):
    """Ghép làm mát sớm của v6 với bước cuối ca của v4."""
