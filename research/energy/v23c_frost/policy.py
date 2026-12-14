"""Thử nghiệm sưởi đêm của v23c. Không phụ thuộc bộ chấm điểm."""
import sys
import numpy as np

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


class Frost(V23c):
    def __init__(self, meta, spec=None, arm="v23c", enabled=True):
        if arm not in ("v23c", "floor5", "floor8"):
            raise ValueError("Biến thể không hợp lệ")
        self.arm = arm if enabled else "v23c"
        super().__init__(meta, spec)
        actual = {k: getattr(self, k) for k in PARAMS}
        print("Đã nạp tham số g01-02 cho", self.arm, actual)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None
        self.diag = {}
        self.request = np.zeros(self.nz, dtype=bool)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        eligible = (not now and (hour >= self.day_end or hour < self.day_start)
                    and self.count_col is not None and obs[self.count_col] == 0)
        self.original = engaged
        self.request.fill(False)
        original_low = low.copy()
        if eligible and self.arm != "v23c":
            floor = 273.15 + (5 if self.arm == "floor5" else 8)
            mass = self.mass + self.MASS_RATE * (estimate - self.mass)
            load = self._mode_load(now if self.now_col is not None else True)
            floating = (estimate + self.gain * (load + self.coupling * mass)) / (
                1 + self.gain * self.coupling)
            low = np.maximum(low, floor)
            self.request = (floating < floor) & ((low > original_low) | (not engaged))
            if self.request.any():
                engaged = True
                self.flush_diagnostic["quyết_định"] = False
        self.diag = dict(eligible=int(eligible), scheduled=int(self.original),
                         engaged=int(engaged), trigger=int(self.request.any()),
                         requested=int(self.request.sum()), raised=int((low > original_low).sum()),
                         original_c=float(original_low.min()-273.15), target_c=float(low.min()-273.15),
                         dispatch_on=0, coil_zones=0)
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        request = self.request[group]
        plan = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow,
                                 engaged and (self.original or request.any()))
        if request.any():
            self.diag["dispatch_on"] += int(plan["run"])
            self.diag["coil_zones"] += int(((plan["coil"] > 0) & request).sum())
        return plan

    def _decide(self, obs):
        action = super()._decide(obs)
        self.diag["heat"] = int(action["discrete_action"][-1] and
                                np.any(self.applied[-1][2][self.request] > 0))
        return action
