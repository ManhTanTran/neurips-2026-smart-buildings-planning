"""Điều chỉnh thời điểm làm lạnh bằng lịch sử lệnh và cảm biến công khai."""
from collections import deque

import numpy as np

from hvac.policies.v1_modular.schedule import HbdSchedule
from hvac.policies.v20_t6_base.policy import V20Policy

PARAMS = {
    "BASE_MARGIN": 0.020360496932592592,
    "COMFORT_W_PER_K": 35237.090026117505,
    "DISTURBANCE_RATE": 0.8259445016524578,
    "ELECTRIC_WEIGHT": 2.009121718601456,
    "GAIN_RATE": 0.006650783533799746,
    "LEAD_BASE_HOURS": 0.15637816981911082,
    "LEAD_HOURS_PER_K": 0.10568562980518825,
    "MARGIN_SIGMA": 2.3250934948652398,
}
V23c = type("V23c", (V20Policy,), PARAMS)


class Recovery:
    """Một mẫu mỗi bước, gộp theo trung vị các phòng chịu tải lạnh."""
    def __init__(self):
        self.rates = deque(maxlen=48)
        self.delays = deque(maxlen=12)
        self.drift = deque(maxlen=12)
        self.age = 0
        self.responded = False

    def update(self, drop, active, idle, noise, freq):
        if not active.any():
            self.age = 0
            self.responded = False
            if idle:
                d = float(np.median(drop))
                if abs(d) <= .1:
                    self.drift.append(d)
            return
        self.age += 1
        natural = max(0., float(np.median(self.drift))) if self.drift else 0.
        fall = float(np.median(drop[active])) - natural
        if max(.015, float(np.median(noise[active])) * .5) < fall <= 1.:
            if not self.responded:
                # Lệnh k-2 gây thay đổi đầu tiên ở k.
                self.delays.append((self.age + 1) / freq)
                self.responded = True
            self.rates.append(fall * freq)

    def predict(self, gap):
        rate = float(np.median(self.rates)) if self.rates else 0.
        delay = float(np.median(self.delays)) if self.delays else 0.
        if not np.isfinite(rate) or rate <= 0 or len(self.rates) < 4 or not self.delays:
            return rate, delay, None, 0.
        spread = float(np.median(np.abs(np.asarray(self.rates) - rate)))
        confidence = .8 * min(1., len(self.rates) / 16, len(self.delays) / 3) / (1 + spread / rate)
        return rate, delay, gap / rate + delay, confidence


class CoolingSchedule(HbdSchedule):
    def _targets(self, obs, estimate, hour, day):
        checked = self.morning_checked
        original = super()._targets(obs, estimate, hour, day)
        low, high, now, engaged = original
        wait = self._hours_to_start(hour, day)
        self.log = dict(hour=hour, day=day, wait=wait, now=now, engaged=engaged,
                        base_min=None, new_min=None, forecast_min=None, rate=None,
                        delay_min=None, confidence=0., gap=None, heating=False, changed=False)
        if now or not 0 < wait <= self.WINDOW_HOURS:
            return original
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise,
                         self.BASE_MARGIN, self.MAX_MARGIN)
        upper = self.comfort[1] - margin
        heat = float(np.max(self.comfort[0] + margin - estimate))
        gap = max(0., float(np.max(estimate - upper)))
        limits = self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS
        base = float(np.clip((self.LEAD_BASE_HOURS + self.LEAD_HOURS_PER_K * max(heat, gap))
                             * self.lead_scale, *limits))
        rate, delay, forecast, weight = self.recovery.predict(gap)
        new = base
        # Không hoãn khi mô hình dự báo có phòng sắp cần sưởi dù hiện tại còn trên cận.
        heating = heat > 0
        if not heating and self.mass is not None:
            mass = self.mass + self.MASS_RATE * (estimate - self.mass)
            floating = (estimate + self.gain * (self._mode_load(False) + self.coupling * mass)) / (
                1 + self.gain * self.coupling)
            heating = bool(np.any(floating < self.comfort[0] + margin))
        if self.mode != "v23c" and not heating and gap > 0 and weight:
            new = float(np.clip(base + weight * (forecast - base), *limits))
            if self.mode == "early":
                new = max(base, new)
        start = wait <= new
        self.log.update(base_min=base * 60, new_min=new * 60, rate=rate, delay_min=delay * 60,
                        forecast_min=None if forecast is None else forecast * 60,
                        gap=gap, confidence=weight, heating=heating, changed=start != engaged,
                        engaged=start)
        if start == engaged:
            return original
        if not start:
            self.morning_checked = checked
            return (np.full(self.nz, self.comfort[0] - self.SETBACK_COLD),
                    np.full(self.nz, self.comfort[1] + self.SETBACK_WARM), now, False)
        self.morning_checked = False
        steps = max(1., wait * self.STEPS_PER_HOUR - self.PREHEAT_RESERVE_STEPS)
        return low, np.maximum(upper, estimate - (estimate - upper) / steps), now, True


class LeadPolicy(V23c, CoolingSchedule):
    # MRO chèn CoolingSchedule ngay trước HbdSchedule, bên trong V2 và preflush.
    def __init__(self, meta, spec=None, mode="v23c"):
        if mode not in ("v23c", "early", "both"):
            raise ValueError("Chế độ không hợp lệ")
        self.mode = mode
        super().__init__(meta, spec)
        actual = {key: getattr(self, key) for key in PARAMS}
        print("Tham số v23c đang chạy", actual, flush=True)
        assert len(actual) == 8 and actual == PARAMS

    def reset(self):
        super().reset()
        self.last_action = None
        self.recovery = Recovery()
        self.commands = deque(maxlen=2)
        self.log = {}

    def _zone_temperatures(self, obs):
        self.valid = np.isfinite(obs[self.temp_col])
        return super()._zone_temperatures(obs)

    def _observe(self, reading):
        if len(self.commands) == 2:
            active, idle = self.commands[0]
            valid = self.valid & self.previous_valid
            self.recovery.update(self.seen - reading, active & valid, idle and valid.all(),
                                 self.noise, self.STEPS_PER_HOUR)
        self.previous_valid = self.valid.copy()
        super()._observe(reading)

    def _decide(self, obs):
        action = super()._decide(obs)
        g, supply, heat = self.applied[-1][:3]
        temp = self.debug[0]
        cooling = g * (temp - supply) - heat
        active = (cooling > 5 * self.area) & (temp > self.comfort[1]) & (heat <= 0)
        for plan in self.flush_plans:
            active[self.members[plan["ahu"]]] = False
        self.commands.append((active, not g.any()))
        self.log.update(flush=bool(self.flush_plans), loaded=bool(active.any()),
                        cold_command=bool(np.any((cooling > 0) & (heat <= 0))),
                        max_seen=float(self.seen.max()), upper=self.comfort[1])
        return action
