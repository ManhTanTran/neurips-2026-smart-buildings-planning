"""Thử nghiệm biên trên của v23c. Không phụ thuộc bộ chấm điểm."""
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


class Margin(V23c):
    def __init__(self, meta, spec=None, arm="v23c", enabled=True):
        if arm not in ("v23c", "D1", "D2"):
            raise ValueError("Biến thể không hợp lệ")
        self.arm = arm if enabled else "v23c"
        super().__init__(meta, spec)
        actual = {k: getattr(self, k) for k in PARAMS}
        print("Đã nạp tham số g01-02 cho", self.arm, actual)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None
        self.offset = np.zeros(self.nz)
        self.duration = np.zeros(self.nz)
        self.excess = np.zeros(self.nz)
        self.events = np.zeros(self.nz, dtype=int)
        self.minutes = np.zeros(self.nz)
        self.area_hot = np.zeros(self.nz)
        self.diag = {}
        self.zone_diag = {}

    def _recover(self, active):
        lo, hi = self.comfort
        hot = active & (self.seen > hi)
        done = active & (self.duration > 0) & (self.seen <= hi) & (self.seen >= lo)
        # Chỉ học khi trở vào vùng tiện nghi. Bỏ sự kiện đứt đoạn.
        alpha = np.where(self.events[done] == 0, 1., .3)
        for avg, sample in ((self.minutes, self.duration), (self.area_hot, self.excess)):
            avg[done] += alpha * (sample[done] - avg[done])
        self.events[done] += 1
        dt = 60 / self.STEPS_PER_HOUR
        self.duration = np.where(hot, self.duration + dt, 0.)
        self.excess = np.where(hot, self.excess + dt * (self.seen - hi), 0.)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        upper = self.comfort[1]
        base = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise,
                       self.BASE_MARGIN, self.MAX_MARGIN)
        present = self.count_col is None or obs[self.count_col] > 0
        eligible = (now and engaged and present and not self.day_off
                    and (day is None or day < 5))
        active = (high == upper - base) & eligible & ~self.released
        self._recover(active)
        elapsed = (hour - self.day_start + 1e-6) % 24
        target = np.full(self.nz, .025 if elapsed < 4 else -.015)
        ready = active & (self.arm != "v23c")
        if self.arm == "D2":
            ready &= self.events >= 2
            risk = np.maximum(self.minutes / 15, self.area_hot / 3)
            target += np.clip(.06 * (risk - 1), -.04, .05)
        diff = target - self.offset
        step = np.where(abs(diff) < .003, 0., np.clip(diff, -.01, .01))
        proposal = base + self.offset + step
        ceiling = np.minimum(self.MAX_MARGIN, upper - low - .001)
        bounded = np.minimum(np.maximum(proposal, self.BASE_MARGIN), ceiling)
        self.offset = np.where(ready, bounded - base, 0.)
        new = np.where(ready, bounded, base)
        high = np.where(ready, upper - new, high)
        if np.any(low >= high):
            raise ValueError("Hai cận nhiệt độ giao nhau")
        self.zone_diag = dict(base_by_zone=base, new_by_zone=new, offset_by_zone=self.offset,
                              minutes_by_zone=self.minutes, excess_by_zone=self.area_hot,
                              events_by_zone=self.events)
        self.diag = dict(hour_policy=hour, elapsed=elapsed, now=int(now),
                         active=int(active.sum()), ready=int(ready.sum()),
                         changed=int((abs(self.offset) > 1e-9).sum()),
                         limited=int((ready & ((proposal <= self.BASE_MARGIN) |
                                              (proposal >= ceiling))).sum()),
                         slew=int((ready & (abs(diff) > .01)).sum()),
                         events=int(self.events.sum()), base_k=float(base.mean()),
                         new_k=float(new.mean()))
        return low, high, now, engaged

    def get_action(self, obs):
        action = super().get_action(obs)
        if self.stats.get("guarded_steps") or not self.diag:
            raise RuntimeError("Lỗi trong đường gọi policy hoặc thiếu chẩn đoán")
        for name, size, lower in (("continuous_action", self.n_continuous, -1),
                                  ("discrete_action", self.n_discrete, 0)):
            a = action[name]
            if a.shape != (size,) or not np.all((lower <= a) & (a <= 1)):
                raise ValueError(f"Lệnh sai kích thước hoặc giới hạn ở {name}")
        return action
