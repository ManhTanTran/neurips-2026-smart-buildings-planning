"""Lắp bộ H2 từ tham số đã khóa của K2."""
from hvac.policies.v24_regime_tuned.policy import V24Policy


def h2_policy(params):
    class H2(V24Policy):
        warm = params["H2"]["warm"]
        cold = params["H2"]["cold"]

    return H2
