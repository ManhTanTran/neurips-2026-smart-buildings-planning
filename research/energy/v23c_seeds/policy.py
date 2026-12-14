"""Nạp nguyên v23c theo T6."""
import sys
import json
from pathlib import Path

if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from hvac.policies.v20_t6_base.policy import V20Policy

PARAMS = dict(
    BASE_MARGIN=0.020360496932592592,
    COMFORT_W_PER_K=35237.090026117505,
    DISTURBANCE_RATE=0.8259445016524578,
    ELECTRIC_WEIGHT=2.009121718601456,
    GAIN_RATE=0.006650783533799746,
    LEAD_BASE_HOURS=0.15637816981911082,
    LEAD_HOURS_PER_K=0.10568562980518825,
    MARGIN_SIGMA=2.3250934948652398,
)
V23c = type("V23c", (V20Policy,), PARAMS.copy())



INTERVENTION = False
assert json.loads(Path(__file__).with_name("g01-02.json").read_text("utf8")) == {
    "base": "hvac:v20", "params": PARAMS}


def factory(meta, spec):
    assert not INTERVENTION
    policy = V23c(meta, spec)
    actual = {k: getattr(policy, k) for k in PARAMS}
    print("Tham số thực tế g01-02", actual, flush=True)
    assert len(actual) == 8 and actual == PARAMS
    return policy
