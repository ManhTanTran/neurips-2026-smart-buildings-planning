"""Thử nghiệm dự báo OAT của v23c. Không phụ thuộc bộ chấm điểm."""
from collections import deque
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


class Oat(V23c):
    def __init__(self, meta, spec=None, arm="v23c", enabled=True):
        if arm not in ("v23c", "H"):
            raise ValueError("Biến thể không hợp lệ")
        self.arm = arm if enabled else "v23c"
        super().__init__(meta, spec)
        actual = {k: getattr(self, k) for k in PARAMS}
        print("Đã nạp tham số g01-02 cho", self.arm, actual)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None

        self.forecast = Forecast()
        self.diag = {}

    def _targets(self, obs, estimate, hour, day):
        values = [self._kelvin(obs[c], "outside_air_temperature_sensor", np.nan)
                  if c is not None else np.nan for c in self.outside_col]
        oat = float(np.array(values)[self.zone_ahu].mean()) if values else np.nan
        wait = self._hours_to_start(hour, day)
        self.diag = self.forecast.update(oat, 0 < wait <= self.WINDOW_HOURS)
        self.diag.update(oat=oat, wait=wait, eligible=0, changed=0, gap=float(self.comfort[1]-max(estimate)))
        return super()._targets(obs, estimate, hour, day)

    def _choose_preflush(self, obs, estimate, outside, hour, day, wait):
        pick, reason = super()._choose_preflush(obs, estimate, outside, hour, day, wait)
        d = self.diag
        d["eligible"] = 1
        if self.arm == "H" and d["trusted"] and wait >= .5:
            gap = self.comfort[1] - max(estimate)
            if not pick and d["rise"] >= .2 and gap <= 1.25:
                d["changed"] = 1
                return True, "Tận dụng gió trước khi trời nóng hơn"
            if pick and d["rise"] <= -.2 and gap > 0:
                d["changed"] = 1
                return False, "Đợi gió mát hơn"
        return pick, reason


class Forecast:
    def __init__(self):
        self.history = deque(maxlen=7)
        self.errors = deque(maxlen=24)
        self.pending = {h: deque() for h in (3, 6, 12)}

    def update(self, x, near):
        d = dict(trusted=0, rise=0.)
        for h, queue in self.pending.items():
            d.update({f"{k}{h}": None for k in ("persist", "trend", "near")})
        if not np.isfinite(x):
            self.__init__()
            return d
        # Chấm các dự báo đã phát trước khi thêm mẫu hiện tại.
        for h, queue in self.pending.items():
            if len(queue) == h:
                old, pred, flag = queue.popleft()
                d.update({f"persist{h}": old-x, f"trend{h}": pred-x, f"near{h}": int(flag)})
                if h == 6:
                    self.errors.append((abs(old-x), abs(pred-x)))
        self.history.append(x)
        stable = len(self.history) == 7 and max(abs(np.diff(self.history))) <= .6
        slope = (x-self.history[0])/6 if stable else 0.
        for h, queue in self.pending.items():
            rise = slope*(1-.90**h)/.10
            queue.append((x, x+rise, near))
            if h == 6:
                d["rise"] = rise
        if stable and len(self.errors) == 24:
            base, model = np.mean(self.errors, axis=0)
            d["trusted"] = int(model < min(.55, .95*base))
        return d
