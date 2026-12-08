"""Nhận biết phòng trống theo từng bước, chờ nhiệt độ phản ứng sau khi tổng người đổi.

Tổng người đổi ở quan sát t nhưng nhiệt độ phòng chỉ phản ứng từ t+1. Vì vậy mỗi
biến cố được xét sau DELAY bước. Huấn luyện và policy dùng chung lớp Sensor và Belief.
"""

from collections import deque

import numpy as np

from .base_policy import ColdTankPolicy, bounded_rls, storage_temperature_step
from .features import observed_hvac
from .rollout import AHU_FIELDS, ZONE_FIELDS, exterior_fraction

DELAY = 3
BEFORE = 3
WINDOWS = (6, 18, 48)
AFTERNOON = (780, 1140)
CAPACITY = 2
OCCUPANCY_NORM = 125.0


def geometry(zone_map, cell_m2=0.04):
    """Diện tích và tỉ lệ tường ngoài từng phòng, theo thứ tự phòng trong bản đồ công khai."""
    from scipy.ndimage import label

    labels, count = label(zone_map == 0)
    coords = [np.argwhere(labels == i) for i in range(1, count + 1)]
    return (np.array([len(c) * cell_m2 for c in coords]),
            np.array([exterior_fraction(zone_map, c) for c in coords]))


def log_odds(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Sensor:
    """Phần dư nhiệt từng phòng, chỉ dùng quan sát đã có."""

    def __init__(self, area, exterior, groups, ahu_ids):
        self.area, self.exterior = np.asarray(area, float), np.asarray(exterior, float)
        self.groups, self.ahu_ids, self.n = np.asarray(groups), list(ahu_ids), len(area)
        self.members = [np.flatnonzero(self.groups == g) for g in np.unique(self.groups)]
        self.names = [*(f"ahs_{a}_recirculation_percentage_command" for a in self.ahu_ids),
                      "hws_supply_water_temperature_sensor", "hws_differential_pressure_sensor"]
        gain = np.clip(300000. / (3800. * self.area + 21000. * np.sqrt(self.area)), .08, 2.5) * .825
        ua = 18. + 3. * np.sqrt(self.area) * self.exterior
        self.theta = np.stack((gain * self.area * .002, gain * ua * .02, np.full(self.n, .7), -.7 * gain,
                               gain * self.area * .008, gain), axis=1)
        self.covariance = np.broadcast_to(np.diag([.12, .2, .15, .3, .16, .8]), (self.n, 6, 6)).copy()
        self.lower = np.column_stack((np.tile([-2., 0., 0., -4., 0.], (self.n, 1)), .25 * gain))
        self.upper = np.column_stack((np.tile([2., 10., .99, 0., 2.], (self.n, 1)), 4 * gain))
        self.drift = np.zeros(self.n)
        self.noise = np.full(self.n, .01)
        self.last = None
        self.rows = deque(maxlen=BEFORE + DELAY + 1)
        self.recent = deque(maxlen=max(WINDOWS))
        self.t = -1

    def centered(self, values):
        out = np.array(values, float)
        for members in self.members:
            out[members] -= np.median(out[members])
        return out

    def residual(self, now, delta, conductance, supply, reheat):
        p = self.last
        predicted = storage_temperature_step(p["temp"], p["delta"], p["conductance"], p["supply"], p["reheat"],
                                             conductance, supply, reheat, p["outside"], p["comfort"],
                                             self.theta, self.drift)
        prior = p["conductance"] * (p["supply"] - p["temp"]) + p["reheat"]
        power = conductance * (supply - now) + reheat
        x = np.column_stack((np.ones(self.n), np.clip((p["outside"] - now) / 20., -5., 5.),
                             np.clip(p["delta"], -8., 8.), np.clip(prior / 1000., -100., 100.),
                             np.full(self.n, float(p["comfort"])), power / 1000.))
        largest = np.abs(self.covariance).sum(axis=2).max(axis=1).clip(1.e-12)
        self.covariance *= np.minimum(1., 10. / largest)[:, None, None]
        forgetting = float(ColdTankPolicy.DEFAULTS.get("forgetting_factor", .997))
        rate = float(ColdTankPolicy.DEFAULTS["disturbance_rate"])
        self.theta, self.covariance = bounded_rls(self.theta, self.covariance, x, delta - self.drift,
                                                  self.lower, self.upper, forgetting)
        self.theta[:, 3] = np.maximum(self.theta[:, 3], -.99 * self.theta[:, 5])
        error = np.clip(delta - np.einsum("ij,ij->i", x, self.theta), -5., 5.)
        self.drift = (1. - rate) * self.drift + rate * error
        return now - predicted

    def step(self, zone, ahu, plant, total, minute, comfort):
        """Trả về biến cố đã chờ đủ (hoặc None) và đặc trưng nền của bước hiện tại."""
        self.t += 1
        flow, reheat, supply, outside, _ = (v[0] for v in observed_hvac(
            plant[None], self.names, self.ahu_ids, self.groups, self.area, zone[None], ahu[None]))
        temp = np.asarray(zone[:, 0], float)
        conductance = flow * ColdTankPolicy.AIR_CAPACITY
        delta = temp - (self.last["temp"] if self.last else temp)
        residual = self.residual(temp, delta, conductance, supply, reheat) if self.last else np.zeros(self.n)
        kw = reheat / 1000.
        d, r = self.centered(delta), self.centered(residual)
        flow_step, heat_step = (flow - self.last["flow"], kw - self.last["kw"]) if self.last else (0 * flow, 0 * kw)
        change = total - (self.last["total"] if self.last else 0)
        static = (self.area, self.exterior, temp, outside, supply, flow, kw)
        row = dict(channels=(d, r, flow_step, heat_step), change=change, noise=self.noise.copy(), static=static,
                   before=total - change, total=total)
        if not self.rows:
            self.rows.extend([row | dict(change=0)] * (BEFORE + DELAY))
        self.rows.append(row)
        self.noise = .98 * self.noise + .02 * np.minimum(np.abs(d), .1)
        self.recent.append(np.clip(r, -.1, .1))
        self.last = dict(temp=temp, delta=delta, conductance=conductance, supply=supply, reheat=reheat,
                         outside=outside, comfort=comfort, flow=flow, kw=kw, total=total)
        event = self.event() if self.t > DELAY and self.rows[BEFORE]["change"] else None
        recent = np.array(self.recent)
        mean_temp = np.empty(self.n)
        for members in self.members:
            mean_temp[members] = np.average(temp[members], weights=self.area[members])
        fill = np.ones(self.n)
        context = np.column_stack((*(recent[-k:].sum(axis=0) / k for k in WINDOWS), fill * total / self.n,
                                   fill * self.rows[BEFORE]["total"] / self.n, fill * minute,
                                   fill * min(self.t / 288, 3), fill * self.n, temp, r, temp - mean_temp,
                                   outside, supply, self.area, self.exterior, flow, kw))
        return event, context.astype(np.float32)

    def event(self):
        at = self.rows[BEFORE]
        sign = np.sign(at["change"])
        columns = []
        for row in self.rows:
            columns.extend(sign * c for c in row["channels"])
            signed = sign * row["channels"][0]
            columns.append(np.argsort(np.argsort(-signed)) / max(self.n - 1, 1))
            columns.append(signed / (at["noise"] + .002))
            columns.append(np.full(self.n, sign * row["change"]))
        columns.extend(at["static"])
        columns.extend((at["noise"], np.full(self.n, sign), np.full(self.n, at["before"] / self.n)))
        return int(at["change"]), np.stack(columns, axis=-1).astype(np.float32)


class Belief:
    """Phân phối số người từng phòng, khớp với tổng người quan sát được."""

    def __init__(self, n):
        self.n, self.t = n, -1
        self.state = np.zeros((n, CAPACITY + 1))
        self.state[:, 0] = 1.
        self.new_day()

    def new_day(self):
        self.evidence = np.zeros((4, self.n))
        self.left_at = np.full(self.n, -999.)

    def step(self, event, p_event, delayed_total, minute):
        self.t += 1
        if minute == 0:
            self.new_day()
        if event is not None:
            change = event
            self.move(change, p_event)
            first = 0 if change > 0 else 2
            self.evidence[first] += p_event
            self.evidence[first + 1] = np.maximum(self.evidence[first + 1], p_event)
            if change < 0:
                self.left_at = np.where(p_event > .5, self.t, self.left_at)
        if self.t >= DELAY and delayed_total == 0:
            self.state[:] = 0.
            self.state[:, 0] = 1.

    def move(self, change, p_event):
        people = np.arange(CAPACITY + 1)
        rate = (CAPACITY - people) if change > 0 else people
        count = min(abs(change), self.n)
        prior = self.state @ rate
        odds = np.maximum(prior, 1e-12) * np.exp(log_odds(p_event) - log_odds(min(count / self.n, .9)))
        low, high = -40., 40.
        for _ in range(45):
            middle = (low + high) / 2
            weight = 1 / (1 + np.exp(-middle) / odds)
            low, high = (middle, high) if weight.sum() < count else (low, middle)
        moving = self.state * rate
        moving /= np.maximum(moving.sum(axis=1, keepdims=True), 1e-12)
        shifted = np.zeros_like(moving)
        if change > 0:
            shifted[:, 1:] = moving[:, :-1]
        else:
            shifted[:, :-1] = moving[:, 1:]
        self.state = (1 - weight)[:, None] * self.state + weight[:, None] * shifted

    def features(self, context):
        up, up_max, down, down_max = self.evidence
        since = np.minimum(self.t - self.left_at, 200)
        return np.column_stack((log_odds(self.state[:, 0]), up, up_max, down, down_max, up - down, since,
                                context)).astype(np.float32)


class Detector:
    """Ghép cảm biến, hai mô hình và hiệu chỉnh xác suất. Trả về P(phòng trống)."""

    def __init__(self, sensor, models):
        self.sensor, self.models, self.belief = sensor, models, Belief(sensor.n)

    def step(self, zone, ahu, plant, total, minute, comfort):
        event, context = self.sensor.step(zone, ahu, plant, total, minute, comfort)
        p_event = None if event is None else self.models["event"].predict_proba(event[1])[:, 1]
        self.belief.step(event and event[0], p_event, self.sensor.rows[BEFORE]["total"], minute)
        if not AFTERNOON[0] <= minute < AFTERNOON[1] or total == 0:
            return np.zeros(self.sensor.n)
        raw = self.models["empty"].predict_proba(self.belief.features(context))[:, 1]
        return np.interp(log_odds(raw), self.models["calibration_x"], self.models["calibration_y"])


class OccupancyPolicy(ColdTankPolicy):
    """ColdTank nới dải nhiệt ở phòng có khả năng cao đã trống."""

    MODELS = None
    SETBACK_K = 1.5
    KEEP = 2.0
    FULL_BENEFIT = 1.6e-4 * 30

    def __init__(self, meta, spec):
        super().__init__(meta, spec)
        area, exterior = geometry(np.asarray(meta["zone_map"]))
        if len(area) != self.n_zones:
            raise ValueError("Bản đồ phòng không khớp số phòng điều khiển.")
        names = self.field_names
        norm = self.obs_norm
        self.zone_cols = np.array([[names.index(f"{z}_{f}") for f in ZONE_FIELDS] for z in self.zone_ids])
        self.zone_scale = np.array([(norm.get(f, {}).get("sample_std", 1.), norm.get(f, {}).get("sample_mean", 0.))
                                    for f in ZONE_FIELDS]).T
        self.ahu_cols = np.array([[names.index(f"ahs_{a}_{f}") for f in AHU_FIELDS] for a in self.ahu_ids])
        sensor = Sensor(area, exterior, self.zone_ahu, self.ahu_ids)
        self.plant_cols = np.array([names.index(name) for name in sensor.names])
        self.detector = Detector(sensor, self.MODELS)
        self.relaxed = np.zeros(self.n_zones, bool)
        self.normalized_people = False
        self.log = []

    def get_action(self, obs):
        flat = np.asarray(obs, dtype=float).reshape(-1)
        people = float(flat[self.occupancy_index])
        # Bản chấm hiện gửi thẳng số người. Giá trị âm chỉ có khi kênh được chuẩn hóa.
        self.normalized_people |= people < 0
        total = round(people * (OCCUPANCY_NORM + 1) + OCCUPANCY_NORM) if self.normalized_people else round(people)
        minute = round(self._hour(flat) * 60) % 1440
        p = self.detector.step(flat[self.zone_cols] * self.zone_scale[0] + self.zone_scale[1],
                               flat[self.ahu_cols], flat[self.plant_cols], total, minute,
                               flat[self.comfort_now_index] > .5)
        gain = p * self.FULL_BENEFIT / self.n_zones / 4
        risk = (1 - p) * .12 / max(total, 1)
        self.relaxed = (gain > risk) | (self.relaxed & (self.KEEP * gain > risk))
        self.log.append((p.astype(np.float32), self.relaxed.copy()))
        return super().get_action(obs)

    def _band(self, obs, temperature):
        low, high, comfort = super()._band(obs, temperature)
        extra = self.relaxed * self.SETBACK_K
        return low - extra, high + extra, comfort
