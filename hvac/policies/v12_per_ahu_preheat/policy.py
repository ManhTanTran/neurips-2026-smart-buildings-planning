# Phát triển từ Heat-Balance Dispatch của nmindui (phiên bản 2, Apache-2.0).
"""Giới hạn pha khởi động CMA theo các phòng mà từng AHU phục vụ."""

import numpy as np

from ..v6_preflush.policy import V6Policy


def ahu_leads(policy, estimate):
    """Dùng cùng dải tiện nghi, hệ số và giới hạn CMA cho từng nhóm phòng."""
    margin = np.clip(policy.BASE_MARGIN + policy.MARGIN_SIGMA * policy.noise,
                     policy.BASE_MARGIN, policy.MAX_MARGIN)
    gap = np.maximum(policy.comfort[0] + margin - estimate,
                     estimate - (policy.comfort[1] - margin))
    lead = np.full(policy.na, np.nan)
    for a, group in enumerate(policy.members):
        if group.size:
            group_gap = max(float(np.max(gap[group])), 0.0)
            lead[a] = np.clip((policy.LEAD_BASE_HOURS + policy.LEAD_HOURS_PER_K * group_gap)
                             * policy.lead_scale, policy.LEAD_MIN_HOURS, policy.LEAD_MAX_HOURS)
    return lead


class V12Policy(V6Policy):
    """Giữ lịch chung của v6 cho preflush và dùng lead riêng khi điều phối CMA."""

    PER_AHU_PREHEAT_ENABLED = True

    def reset(self):
        super().reset()
        self.deferred_ahus = None

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self.deferred_ahus = None
        if self.PER_AHU_PREHEAT_ENABLED and self.na > 1 and engaged and not now:
            wait = self._hours_to_start(hour, day)
            self.deferred_ahus = wait > ahu_leads(self, estimate)
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if self.deferred_ahus is not None:
            ahu = self.zone_ahu[group[0]]
            if self.deferred_ahus[ahu]:
                gain, tie = self.gain[group], self.coupling[group]
                floating = (temp + gain * (load + tie * mass)) / (1.0 + gain * tie)
                # Giữ quyết định v6 nếu việc hoãn có thể làm phòng xuống dưới sàn.
                self.deferred_ahus[ahu] = np.all(np.minimum(self.seen[group], floating) >= 274.0)
                if self.deferred_ahus[ahu]:
                    low = np.full_like(low, self.comfort[0] - self.SETBACK_COLD)
                    high = np.full_like(high, self.comfort[1] + self.SETBACK_WARM)
                    engaged = False
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
