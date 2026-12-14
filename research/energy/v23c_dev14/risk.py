"""Dự báo theo lịch, chỉ đọc quan sát mà v23c nhận được."""
from collections import Counter, deque

import numpy as np

from hvac.policies.v20_t6_base.policy import V20Policy
from hvac.policies.v1_modular.dispatch import HbdDispatch

PARAMS = dict(BASE_MARGIN=0.020360496932592592, COMFORT_W_PER_K=35237.090026117505,
              DISTURBANCE_RATE=0.8259445016524578, ELECTRIC_WEIGHT=2.009121718601456,
              GAIN_RATE=0.006650783533799746, LEAD_BASE_HOURS=0.15637816981911082,
              LEAD_HOURS_PER_K=0.10568562980518825, MARGIN_SIGMA=2.3250934948652398)
V23c = type("V23c", (V20Policy,), PARAMS.copy())


class Risk(V23c):
    enabled = False
    threshold = .25
    fraction = .20
    cap = .15

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actual = {k: getattr(self, k) for k in PARAMS}
        print("Tham số v23c trên bộ điều khiển", actual, flush=True)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None
        self.recent = deque(maxlen=3)
        self.morning = []
        self.was_now = None
        self.history = np.zeros(self.nz)
        self.counts = Counter()
        self.events = []

    def _forecast(self, obs, now, wait):
        # Không dùng giá trị thay thế của observer để tạo nhãn.
        raw = obs[self.temp_col]
        norm = self.obs_norm.get("zone_air_temperature_sensor", {})
        decoded = np.where((raw > 150) & (raw < 450), raw,
                           raw * norm.get("sample_std", np.sqrt(norm.get("sample_variance", 25)))
                           + norm.get("sample_mean", self.DEFAULT_ZONE_K))
        self.gap = np.where((decoded > 150) & (decoded < 450), self.seen - self.comfort[1], np.nan)
        if now and self.was_now is False:
            self.morning = [self.gap]
        elif now and 0 < len(self.morning) < 6:
            self.morning.append(self.gap)
            if len(self.morning) == 6:
                peak = np.max(self.morning, axis=0)
                self.history = np.where(np.isfinite(peak),
                                        .6 * self.history + .4 * np.clip(peak, -1, 1), self.history)
        elif not now:
            self.morning = []
        self.was_now = now
        self.minutes = round(wait * 60)
        self.risk = np.full(self.nz, np.nan)
        if not now and 0 < self.minutes <= 60:
            outside = np.array([self._kelvin(obs[c], "outside_air_temperature_sensor", np.nan)
                                if c is not None else np.nan for c in self.outside_col])[self.zone_ahu]
            trend = self.gap - self.recent[0] if len(self.recent) == 3 else np.zeros(self.nz)
            trend = np.clip(np.nan_to_num(trend), -.5, .5)
            weather = np.clip(np.nan_to_num(outside - self.seen), -15, 15)
            self.risk = self.gap + (trend + .02 * weather) * self.minutes / 60 + .5 * self.history
        self.recent.append(self.gap)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self._forecast(obs, now, self._hours_to_start(hour, day))
        self.original_high = high
        self.selected = np.zeros(self.nz, dtype=bool)
        self.startup = engaged and not now
        if self.startup:
            self.counts["startup"] += 1
            margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise,
                             self.BASE_MARGIN, self.MAX_MARGIN)
            room = np.maximum(high - (self.comfort[1] - margin), 0.)
            alert = self.risk >= self.threshold
            self.counts["alerts"] += int(alert.sum())
            self.selected = alert & (room > 1e-8)
            self.counts["eligible"] += int(self.selected.sum())
            if self.enabled:
                high = high - self.selected * np.minimum(self.cap, self.fraction * room)
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, *args):
        mask = self.selected[group]
        if not self.enabled or not mask.any():
            return super()._dispatch(group, temp, low, high, *args)
        # Ngoài chế độ tiện nghi, chốt v2 và preflush đều không can thiệp khi engaged.
        # Đối chiếu cùng trạng thái bằng hàm thuần, không cập nhật chốt hai lần.
        ref = HbdDispatch._dispatch(self, group, temp, low, self.original_high[group], *args)
        if not ref["run"]:
            self.counts["blocked_off"] += 1
            return super()._dispatch(group, temp, low, self.original_high[group], *args)
        plan = super()._dispatch(group, temp, low, high, *args)
        shared = any(plan[k] != ref[k] for k in ("run", "pressure", "setpoint", "recirc"))
        diff = (np.abs(plan["damper"] - ref["damper"]) > 1e-7) | (np.abs(plan["coil"] - ref["coil"]) > 1e-6)
        self.counts["treated"] += int(mask.sum())
        self.counts["changed_ahu_steps"] += int(shared or diff.any())
        self.counts["shared_setpoint_steps"] += int(shared)
        self.counts["other_zone_changes"] += int((diff & ~mask).sum())
        self.events.append(dict(step=self.k, ahu=self.ahus[self.zone_ahu[group[0]]],
                                zones="|".join(self.zones[i] for i in group[mask]),
                                shared=shared, other=int((diff & ~mask).sum()),
                                pressure_delta=plan["pressure"] - ref["pressure"],
                                sat_delta=plan["setpoint"] - ref["setpoint"]))
        return plan
