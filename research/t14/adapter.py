"""Hiệu chỉnh biên trong nhánh đang hoạt động của v23c."""
import numpy as np

ARMS = {"base": (0., 0.), "zero": (0., 0.), "heat_plus": (.1, 0.),
        "heat_minus": (-.1, 0.), "cool_plus": (0., .1), "cool_minus": (0., -.1)}


def adjust(p, low, high, margin):
    dh, dc = p.offset
    mask = np.ones(p.nz, dtype=bool)
    if p.OCC_ENABLED and not p.sense_dead and not p.day_off and p.leaving:
        mask &= ~p.released
    if not mask.any():
        return low, high
    raw = np.stack((margin + dh, margin + dc))
    effective = np.clip(raw, p.BASE_MARGIN, p.MAX_MARGIN)
    a = np.where(mask, p.comfort[0] + effective[0], low) if dh else low
    b = np.where(mask, p.comfort[1] - effective[1], high) if dc else high
    if not np.isfinite([a, b]).all() or np.any(a >= b):
        p.t14_fallback = True
        return low, high
    h, c = (effective[:, mask] - margin[mask]).mean(axis=1)
    clipped = np.any(raw[:, mask] != effective[:, mask], axis=0).mean()
    p.t14 = (1, mask.sum(), h, c, clipped)
    return a, b


def make_policy(cls, arm):
    class Probe(cls):
        offset = ARMS[arm]

        def get_action(self, obs):
            self.t14 = (0, 0, 0., 0., 0.)
            self.t14_fallback = False
            return super().get_action(obs)

    return Probe
