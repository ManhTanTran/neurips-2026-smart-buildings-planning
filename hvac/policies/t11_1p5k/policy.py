"""T11 phòng trống · bổ sung lượt rời phòng vào v6, chỉ nới phía nóng."""
from collections import deque

import numpy as np


class T11Mixin:
    """Bọc policy nền. Giữ đúng lịch của các notebook nộp khi có thứ trong tuần."""

    name = "t11_occupancy"
    EXTRA_K = 1.5
    MIN_PEOPLE = 5
    HISTORY = 6
    ENABLED = True

    def reset(self):
        super().reset()
        self.history = deque(maxlen=self.HISTORY)
        self.partial = np.zeros(self.nz, dtype=int)
        self.extra = np.zeros(self.nz, dtype=bool)
        self.relaxed = np.zeros(self.nz, dtype=bool)
        self.missed = 0
        self.active = self.ENABLED

    def _sense(self, obs):
        # Đọc bộ đếm trước khi v6 dịch hai quan sát. Không ghi vào số lượt của v6.
        previous, older = self.count_1, self.count_2
        credits = self.stats["departures_credited"]
        self.missed = 0
        super()._sense(obs)
        if (previous is not None and older is not None and previous < older
                and credits == self.stats["departures_credited"]):
            self.missed = int(older - previous)

    def _signature(self):
        if self.innovation is None or self.sensitivity is None:
            return np.zeros(self.nz)
        raw = -self.innovation / (self.PERSON_W * self.sensitivity)
        relative = raw - np.median(raw)
        for g in self.members:
            if g.size >= self.OCC_MIN_GROUP:
                relative[g] = raw[g] - np.median(raw[g])
        return relative / (np.median(self.samples) if self.samples else 1.)

    def _update_partial(self, hour):
        self.extra.fill(False)
        self.relaxed.fill(False)
        self.allow_relax = False
        if self.sense_dead or self.count_1 is None or self.day_off or not self.OCC_ENABLED:
            self.partial.fill(0)
            self.history.clear()
            return
        # Làm tròn 5 phút tránh sai số lượng giác ở 13h và 19h.
        minute = (round(hour * 12) * 5) % 1440
        if not 750 <= minute < 1140:
            self.partial.fill(0)
            self.history.clear()
            return
        x = self._signature()
        capacity = self._capacity()
        if minute < 780 or self.count_1 <= 0 or len(self.samples) < self.OCC_MIN_SAMPLES:
            self.partial.fill(0)
        elif self.missed and len(self.history) == self.HISTORY:
            quiet = np.max(np.abs(self.history), axis=0) < 0.30
            available = quiet & (self.partial + self.departures < capacity)
            if np.count_nonzero(available & (x >= 0.50)) <= self.missed:
                self.partial += available & (np.abs(x - 1.0) <= 0.15)
        self.history.append(x)
        self.extra[:] = ((self.partial > 0) & ~self.released
                         & (self.partial + self.departures == capacity))
        self.allow_relax = self.active and self.count_1 >= self.MIN_PEOPLE and self.extra.any()

    def _enabled(self, day):
        return self.ENABLED and day in (0, 1, 2, 3)

    def _targets(self, obs, estimate, hour, day):
        self.active = self._enabled(day)
        result = super()._targets(obs, estimate, hour, day)
        self._update_partial(hour)
        self.allow_relax = self.allow_relax and result[2] and result[3]
        return result

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        args = (load, mass, outside, water, max_flow, engaged)
        parent = super()._dispatch
        if not self.allow_relax or not self.extra[group].any():
            return parent(group, temp, low, high, *args)

        # Chọn phòng theo lệnh v6 trên cùng trạng thái, không cần đọc công tơ simulator.
        saturation = self.cooling_pressure_saturation[group].copy()
        guards = self.energy_cooling_guard_steps
        plan = parent(group, temp, low, high, *args)
        eligible = (self.extra[group] & (plan["damper"] > self.DAMPER_FLOOR + 1e-5)
                    & (plan["coil"] <= 1e-6) & (plan["conductance"] > 0)
                    & (plan["supply"] < temp))
        if not plan["run"] or not eligible.any():
            return plan

        # V2 cập nhật chốt áp suất khi tính lệnh. Chỉ giữ cập nhật của lần tính cuối.
        self.cooling_pressure_saturation[group] = saturation
        self.energy_cooling_guard_steps = guards
        widened = high.copy()
        widened[eligible] += self.EXTRA_K
        self.relaxed[group] = eligible
        self.debug[2][group] = widened
        return parent(group, temp, low, widened, *args)
