"""Dự phòng hồi nhiệt trên v23c, chỉ dùng tín hiệu của policy."""
import numpy as np
from controller import SubmissionPolicy


class P1Policy(SubmissionPolicy):
    ENABLED = True

    def reset(self):
        super().reset()
        self.reserve = np.zeros(self.nz, dtype=int)
        self.used = np.zeros(self.nz, dtype=int)
        self.early = np.zeros(self.nz, dtype=int)
        self._cold = np.zeros(self.nz, dtype=int)
        self._valid = np.zeros(self.nz, dtype=int)
        self._last_sample = -100
        self._early_only = False

    def _learn(self, obs, hour):
        # Cảm biến trễ một bước. Lấy mẫu từ +5 tới +30 phút sau giờ bắt đầu.
        slot = int(round(((hour - self.day_start) % 24) * 12))
        if not 1 <= slot <= 6:
            return
        if slot == 1 or self._last_sample != self.k - 1:
            self._cold.fill(0)
            self._valid.fill(0)
        self._last_sample = self.k
        raw = obs[self.temp_col]
        valid = np.isfinite(raw) & (np.abs(raw) < 450)
        self._valid += valid
        self._cold += valid & (self.seen < self.comfort[0] - 0.25)
        if slot == 6:
            self.reserve[:] = np.where(self._valid == 6,
                                       (self._cold >= 2).astype(int) + (self._cold >= 4), 0)

    def _targets(self, obs, estimate, hour, day):
        base = super()._targets(obs, estimate, hour, day)
        low, high, now, engaged = base
        self.used.fill(0)
        self._early_only = False
        if not self.ENABLED:
            return base
        if now:
            self.early.fill(0)
            self._learn(obs, hour)
            return base
        wait = self._hours_to_start(hour, day)
        if wait > self.LEAD_MAX_HOURS + 2/12:
            self.early.fill(0)
            return base
        if wait <= 0 or not self.reserve.any() or self.flush_diagnostic["quyết_định"]:
            return base
        # Giữ nguyên thời gian khởi động chung, chỉ dịch đồng hồ sưởi của phòng chậm.
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA*self.noise,
                         self.BASE_MARGIN, self.MAX_MARGIN)
        goal = self.comfort[0] + margin
        mask = (self.reserve > 0) & (estimate < self.comfort[0]) & (self.seen < self.comfort[0])
        if not engaged:
            gap = np.maximum(goal-estimate, estimate-(self.comfort[1]-margin)).max()
            lead = np.clip((self.LEAD_BASE_HOURS+self.LEAD_HOURS_PER_K*max(gap, 0.))*self.lead_scale,
                           self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS)
            mask &= (12*(wait-lead) <= self.reserve+1e-6) & (self.early < self.reserve)
        steps = np.maximum(1., 12*wait - 3. - self.reserve)
        ramp = np.minimum(goal, estimate + (goal-estimate)/steps)
        mask &= ramp > low + 1e-10
        if not mask.any():
            return base
        self.used[mask] = self.reserve[mask]
        if not engaged:
            self._early_only = True
            self.early[mask] += 1
        return np.where(mask, ramp, low), high, now, True

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if self._early_only and not self.used[group].any():
            engaged = False
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)

