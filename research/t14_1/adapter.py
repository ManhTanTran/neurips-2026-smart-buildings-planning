"""Hiệu chỉnh sau lead_scale, trước khi giới hạn thời gian khởi động."""
import numpy as np

OFFSETS = {"base": 0, "zero": 0, "late15": -15, "early15": 15, "early30": 30}


def adjust(p, gap, wait):
    raw = (p.LEAD_BASE_HOURS + p.LEAD_HOURS_PER_K * max(gap, 0.0)) * p.lead_scale
    minutes = p.delta_min
    requested = raw + minutes / 60.
    lead = float(np.clip(requested, p.LEAD_MIN_HOURS, p.LEAD_MAX_HOURS))
    p.t14 = (int(0 < wait <= p.LEAD_MAX_HOURS), wait, raw*60, lead*60,
             int(requested != lead), int(wait <= lead), gap)
    return lead


def make_policy(cls, arm):
    class Probe(cls):
        delta_min = OFFSETS[arm]

        def get_action(self, obs):
            self.t14 = (0, -1, 0., 0., 0, 0, 0.)
            return super().get_action(obs)
    return Probe
