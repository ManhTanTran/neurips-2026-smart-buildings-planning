"""Thử nghiệm sưởi sớm của v23c. Không phụ thuộc bộ chấm điểm."""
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



CAP = {"v23c": 0., "G1": .25, "G2": .5}


class Heating(V23c):
    def __init__(self, meta, spec=None, arm="v23c", enabled=True):
        self.arm = arm if enabled else "v23c"
        self.cap = CAP[self.arm]
        super().__init__(meta, spec)
        actual = {k: getattr(self, k) for k in PARAMS}
        print("Đã nạp tham số g01-02 cho", self.arm, actual)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None
        self.history = [[] for _ in self.zones]
        self.prev_delta = np.full(self.nz, np.nan)
        self.started = False
        self.valid = np.zeros(self.nz, bool)
        self.diag = {}

    def _zone_temperatures(self, obs):
        raw = obs[self.temp_col]
        info = self.obs_norm.get("zone_air_temperature_sensor", {})
        std = info.get("sample_std", np.sqrt(info.get("sample_variance", 25.)))
        val = np.where((raw > 150) & (raw < 450), raw,
                       raw * std + info.get("sample_mean", self.DEFAULT_ZONE_K))
        self.new_valid = np.isfinite(val) & (val > 250) & (val < 335)
        return super()._zone_temperatures(obs)

    def _observe(self, reading):
        if self.seen is not None and len(self.applied) >= 2:
            flow, supply, coil, mode, _ = self.applied[-2]
            delta = reading - self.seen
            net = coil + flow * (supply - self.seen)
            # Hai khoảng liên tiếp có sưởi ròng, trước giờ tiện nghi, không chồng mẫu.
            ok = (self.valid & self.new_valid & (not mode) & (flow > 0) &
                  (coil > 100) & (net > 100) & (self.seen < self.comfort[0]) &
                  (delta > -.02) & (delta < 2.))
            paired = ok & np.isfinite(self.prev_delta)
            for i in np.flatnonzero(paired):
                rate = (delta[i] + self.prev_delta[i]) * self.STEPS_PER_HOUR / 2
                if .3 <= rate <= 18:
                    self.history[i] = (self.history[i] + [float(rate)])[-12:]
            self.prev_delta = np.where(ok & ~paired, delta, np.nan)
        self.valid = self.new_valid
        super()._observe(reading)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        wait = self._hours_to_start(hour, day)
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise,
                         self.BASE_MARGIN, self.MAX_MARGIN)
        target = self.comfort[0] + margin
        gap = target - estimate
        warm = estimate - (self.comfort[1] - margin)
        base = float(np.clip((self.LEAD_BASE_HOURS + self.LEAD_HOURS_PER_K *
                              max(0., gap.max(), warm.max())) * self.lead_scale,
                             self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS))
        i = int(gap.argmax())
        samples = self.history[i]
        rate = confidence = eta = 0.
        lead = base
        if len(samples) >= 2:
            rate = float(np.median(samples))
            mad = float(np.median(np.abs(np.array(samples) - rate)))
            confidence = min(1., len(samples) / 5) / (1 + 3 * mad / rate)
            eta = max(0., float(gap[i])) / rate
            extra = confidence * (eta + self.PREHEAT_RESERVE_STEPS / self.STEPS_PER_HOUR - base)
            lead = min(self.LEAD_MAX_HOURS, base + max(0., min(self.cap, extra)))
        flush = self.flush_diagnostic
        if now or wait > self.LEAD_MAX_HOURS:
            self.started = False
        eligible = (not now and not engaged and not flush["quyết_định"] and
                    flush.get("oat_k", np.inf) < self.comfort[0] - 2 and
                    self.valid.all() and warm.max() <= 0 and gap[i] > .25 and
                    self.count_col is not None and obs[self.count_col] == 0)
        changed = bool(self.cap and eligible and (wait <= lead or self.started))
        if changed:
            self.started = True
            self.morning_checked = False
            steps = max(1., wait * self.STEPS_PER_HOUR - self.PREHEAT_RESERVE_STEPS)
            low = np.where(gap > 0, estimate + gap / steps, target)
            engaged = True
        self.diag = dict(now=int(now), engaged=int(engaged), changed=int(changed),
                         eligible=int(eligible), flush=int(flush["quyết_định"]),
                         zone=i, samples=len(samples), rate=rate, confidence=confidence,
                         eta_min=60*eta, gap_k=gap[i], wait_h=wait, base_h=base,
                         lead_h=lead, scale=self.lead_scale, mixed_need=int(
                             gap.max() > 0 and warm.max() > 0))
        return low, high, now, engaged

    def get_action(self, obs):
        action = super().get_action(obs)
        if self.stats.get("guarded_steps") or not self.diag:
            raise RuntimeError("Lỗi trong đường gọi policy")
        for key, size, minimum in (("continuous_action", self.n_continuous, -1),
                                   ("discrete_action", self.n_discrete, 0)):
            a = action[key]
            if a.shape != (size,) or not np.all((minimum <= a) & (a <= 1)):
                raise ValueError("Lệnh không hợp lệ " + key)
        return action
