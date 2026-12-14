"""Dự báo từ tín hiệu công khai. Không nhận reward hay đối tượng mô phỏng."""
from collections import Counter

import numpy as np

from hvac.policies.v20_t6_base.policy import V20Policy

PARAMS = dict(BASE_MARGIN=0.020360496932592592, COMFORT_W_PER_K=35237.090026117505,
              DISTURBANCE_RATE=0.8259445016524578, ELECTRIC_WEIGHT=2.009121718601456,
              GAIN_RATE=0.006650783533799746, LEAD_BASE_HOURS=0.15637816981911082,
              LEAD_HOURS_PER_K=0.10568562980518825, MARGIN_SIGMA=2.3250934948652398)
V23c = type("V23c", (V20Policy,), PARAMS)


def verify(policy):
    actual = {k: getattr(policy, k) for k in PARAMS}
    assert isinstance(policy, V23c) and len(actual) == 8 and actual == PARAMS
    print("Đã kiểm tra hvac:v20 với tám tham số g01-02", actual, flush=True)


class ZoneRLS:
    def __init__(self, n):
        self.beta = np.tile([0., .04, .4], (n, 1))
        self.P = np.tile(np.eye(3) / 3, (n, 1, 1))
        self.count = np.zeros(n, int)
        self.previous = np.full((n, 3), np.nan)
        self.errors = np.zeros((n, 2))
        self.stats = Counter()

    def check(self):
        p = self.P
        finite = np.isfinite(p).all((1, 2)) & np.isfinite(self.beta).all(1)
        finite &= (np.abs(p) <= 2).all((1, 2))
        p[~finite] = np.eye(3) / 3
        bad = ~finite | (np.abs(p - p.transpose(0, 2, 1)).max((1, 2)) > 1e-9)
        bad |= np.linalg.eigvalsh(p)[:, 0] <= 1e-10
        if bad.any():
            self.stats["reset_P"] += int(bad.sum())
            self.P[bad] = np.eye(3) / 3
            self.beta[bad] = [0., .04, .4]
            self.previous[bad] = np.nan
            self.count[bad] = 0
            self.errors[bad] = 0.

    def update(self, x, delta, error):
        self.check()
        valid = np.isfinite(x).all(1) & np.isfinite(delta) & np.isfinite(error).all(1)
        valid &= np.abs(delta) < 3
        # Đòi hỏi thay đổi ngoại lực, không tính hệ số chặn là kích thích.
        excited = (np.abs(x[:, 1:] - self.previous[:, 1:]) > .002).any(1)
        self.previous[:] = np.where(valid[:, None], x, np.nan)
        use = valid & excited
        self.stats["invalid"] += int((~valid).sum())
        self.stats["flat"] += int((valid & ~excited).sum())
        self.stats["updates"] += int(use.sum())
        if not use.any():
            return
        z, p = x[use], self.P[use]
        px = (p @ z[..., None])[..., 0]
        k = px / (.995 + (z * px).sum(1, keepdims=True))
        residual = delta[use] - (self.beta[use] * z).sum(1)
        self.beta[use] = np.clip(self.beta[use] + k * residual[:, None],
                                 [-.5, 0., 0.], [.5, .8, 1.5])
        p = (p - k[:, :, None] * px[:, None, :]) / .995
        p = (p + p.transpose(0, 2, 1)) / 2
        self.P[use] = p / np.maximum(1., p.trace(axis1=1, axis2=2))[:, None, None]
        self.errors[use] += .05 * (error[use] - self.errors[use])
        self.count[use] += 1
        self.check()

    def forecast(self, t, oat, record, gain0):
        g, supply, coil = record[:3]
        heat = (coil + g * (supply - t)) * gain0
        x = np.stack([np.ones_like(t), (oat - t) / 20., heat], axis=1)
        x = np.clip(x, -4., 4.)
        x[~np.isfinite(heat) | ~np.isfinite(oat)] = np.nan
        return t + np.clip((self.beta * x).sum(1), -3., 3.), x

    def confidence(self):
        base, rls = self.errors.T
        advantage = np.clip((base - rls) / (base + 1e-5), 0., 1.)
        return .35 * np.clip((self.count - 24) / 64, 0., 1.) * advantage


class Experiment(V23c):
    enabled = False
    diagnostics = True

    def reset(self):
        super().reset()
        self.last_action = None
        self.model = ZoneRLS(self.nz)
        self.pending = {}
        self.metrics = Counter()
        self.offset = np.zeros(self.nz)

    def _targets(self, obs, estimate, hour, day):
        result = super()._targets(obs, estimate, hour, day)
        self.offset.fill(0.)
        self.eligible = np.zeros(self.nz, bool)
        self.ready = np.zeros(self.nz, bool)
        if self.applied:
            self._predict(obs, estimate, hour, result[2], result[3])
        return result

    def _predict(self, obs, estimate, hour, now, engaged):
        t = self.seen.copy()
        raw = obs[self.temp_col]
        t[~np.isfinite(raw) | ((np.abs(raw) > 50) & ((raw < 150) | (raw > 450)))] = np.nan
        outside = np.array([self._kelvin(obs[c], "outside_air_temperature_sensor", np.nan)
                            if c is not None else np.nan for c in self.outside_col])[self.zone_ahu]
        # Chấm dự báo đã đóng băng ở thời điểm phát hành, rồi mới học mẫu vừa tới.
        jump = np.zeros(self.nz, bool)
        for h in (6, 1):
            old = self.pending.pop((self.k, h), None)
            if old is None:
                continue
            labels, predictions, x, eligible = old
            errors = np.abs(predictions - t[:, None])
            if self.diagnostics:
                good = np.isfinite(errors).all(1)
                for label in [*labels, "eligible"]:
                    if label == "eligible":
                        good = good & eligible
                    key = f"{label}_{h}"
                    self.metrics[key + "_n"] += int(good.sum())
                    for name, total in zip(("observer", "rls", "persistence"), errors[good].sum(0)):
                        self.metrics[key + "_" + name] += float(total)
            if h == 1:
                delta = t - predictions[:, 2]
                jump = np.abs(delta) >= 3.
                self.model.update(x, delta, errors[:, :2])
        record = self.applied[-1]
        pred, x = self.model.forecast(t, outside, record, self.gain0)
        # Cách ly cả hai đầu một bước nhảy bất thường khỏi dữ liệu học.
        x[jump] = np.nan
        labels = ["all"]
        if engaged and not now:
            labels.append("startup")
        if self.count_col is not None and obs[self.count_col] > 0:
            labels.append("occupied")
        if 6 <= hour < 10:
            labels.append("06_10")
        self.pending[self.k + 1, 1] = labels, np.column_stack((estimate, pred, t)), x, self.eligible
        confidence = self.model.confidence()
        self.ready = (confidence > 0) & np.isfinite(x).all(1)
        if self.enabled:
            diff = np.where(self.ready & np.isfinite(pred), pred - estimate, 0.)
            self.offset = np.clip(confidence * diff, -.2, .2)
        if self.diagnostics:
            # Sau bước bù trễ, giữ nguyên lệnh, chế độ, tải và nhiệt ngoài.
            base, mass = estimate, record[4]
            for _ in range(5):
                mass = mass + self.MASS_RATE * (base - mass)
                base = self._step_model(base, (*record[:4], mass), self._mode_load(record[3]))
                pred, _ = self.model.forecast(pred, outside, record, self.gain0)
            self.pending[self.k + 6, 6] = labels, np.column_stack((base, pred, t)), None, self.eligible

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if engaged and not self.flush_diagnostic["quyết_định"]:
            tie, gain = self.coupling[group], self.gain[group]
            free = (temp + gain * (load + tie * mass)) / (1 + gain * tie)
            cool = free > high
            self.model.stats["cooling"] += int(cool.sum())
            if cool.any() and np.all(free >= low):
                # Không để hiệu chỉnh biến yêu cầu lạnh thành yêu cầu sưởi.
                self.eligible[group] = cool & self.ready[group]
                change = np.where(cool, np.maximum(self.offset[group], (low-free)*(1+gain*tie)), 0.)
                self.model.stats["blended"] += int(np.count_nonzero(change))
                if self.enabled:
                    temp = temp + change
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
