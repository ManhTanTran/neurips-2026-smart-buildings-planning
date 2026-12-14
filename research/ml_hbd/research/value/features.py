"""Causal per-zone feature builder and rolling OAT tracker for Phase 5 Value Models."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from research.policies.hbd_aligned_policy import AlignedCostModel

VALUE_FEATURE_NAMES: tuple[str, ...] = (
    "d_air",
    "d_mass",
    "s_lo",
    "s_hi",
    "d_oat",
    "d_oat_ema24",
    "oat_trend6",
    "oat_swing24",
    "econ_headroom",
    "now_flag",
    "hours_to_start",
    "hours_to_end",
    "hod_sin",
    "hod_cos",
    "is_weekday",
    "elec_weight_now",
    "elec_weight_peak_delta",
    "u_ext_per_m2",
    "k_mass_per_m2",
    "cap_per_m2",
    "u_int_per_m2",
    "ext_perim_ratio",
    "is_corner",
    "is_released",
    "occ_frac",
)

IDX_D_AIR = VALUE_FEATURE_NAMES.index("d_air")
IDX_D_MASS = VALUE_FEATURE_NAMES.index("d_mass")
IDX_S_LO = VALUE_FEATURE_NAMES.index("s_lo")
IDX_S_HI = VALUE_FEATURE_NAMES.index("s_hi")
IDX_ECON = VALUE_FEATURE_NAMES.index("econ_headroom")


class OATRollingTracker:
    """Causal 24h (288-step) and 6h (72-step) rolling OAT statistics tracker."""

    def __init__(self, window_24h: int = 288, window_6h: int = 72):
        self.window_24h = int(window_24h)
        self.window_6h = int(window_6h)
        self._buf = np.zeros(self.window_24h, dtype=np.float64)
        self._pos = 0
        self._count = 0

    def reset(self) -> None:
        self._buf.fill(0.0)
        self._pos = 0
        self._count = 0

    def update(self, oat_mean: float) -> tuple[float, float, float]:
        """Record scalar OAT (K) and return (oat_ema24, oat_trend6, oat_swing24)."""
        val = float(oat_mean) if np.isfinite(oat_mean) else 290.0
        self._buf[self._pos] = val
        self._pos = (self._pos + 1) % self.window_24h
        if self._count < self.window_24h:
            self._count += 1

        if self._count < self.window_24h:
            hist = self._buf[: self._count]
            ema24 = float(np.mean(hist))
            swing24 = float(np.max(hist) - np.min(hist))
        else:
            ema24 = float(np.mean(self._buf))
            swing24 = float(np.max(self._buf) - np.min(self._buf))

        n6 = min(self._count, self.window_6h)
        if self._pos >= n6:
            ema6 = float(np.mean(self._buf[self._pos - n6 : self._pos]))
        else:
            tail = n6 - self._pos
            ema6 = float(
                (np.sum(self._buf[self.window_24h - tail :]) + np.sum(self._buf[: self._pos])) / max(n6, 1)
            )
        return ema24, float(val - ema6), swing24


def extract_geom_context(geom: Any, nz: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (ext_perim_ratio, is_corner) arrays of shape (nz,) from BuildingGeometry."""
    if geom is None:
        return np.zeros(nz, dtype=np.float64), np.zeros(nz, dtype=np.float64)
    if hasattr(geom, "feature_names") and "ext_perimeter_frac" in geom.feature_names:
        idx = geom.feature_names.index("ext_perimeter_frac")
        ext_ratio = np.asarray(geom.zone_features[:, idx], dtype=np.float64)
    else:
        ext_ratio = np.zeros(nz, dtype=np.float64)
    if hasattr(geom, "is_corner"):
        corner = np.asarray(geom.is_corner, dtype=np.float64)
    else:
        corner = np.zeros(nz, dtype=np.float64)
    return ext_ratio, corner


def build_zone_value_features(
    temp: np.ndarray,
    mass: np.ndarray,
    comfort: tuple[float, float],
    oat_z: np.ndarray,
    oat_ema24: float,
    oat_trend6: float,
    oat_swing24: float,
    now_flag: bool,
    wait_hours: float,
    hour: float,
    day: int | None,
    day_end: float,
    n_ahus: int,
    gain: np.ndarray,
    u_ext: np.ndarray,
    k_mass: np.ndarray,
    u_int: np.ndarray,
    area: np.ndarray,
    ext_perim_ratio: np.ndarray,
    is_corner: np.ndarray,
    released: np.ndarray,
    current_occ: float,
    peak_occ: float,
    elec_weight_now: float | None = None,
) -> np.ndarray:
    """Build causal (nz, F) feature matrix matching VALUE_FEATURE_NAMES cleanly."""
    nz = temp.size
    t_lo = float(comfort[0])
    t_hi = float(comfort[1])
    t_mid = 0.5 * (t_lo + t_hi)

    t_vec = np.asarray(temp, dtype=np.float64)
    m_vec = np.asarray(mass, dtype=np.float64)
    o_vec = np.asarray(oat_z, dtype=np.float64)
    area_safe = np.maximum(np.asarray(area, dtype=np.float64), 1e-3)
    gain_safe = np.maximum(np.asarray(gain, dtype=np.float64), 1e-9)

    w_now = (
        AlignedCostModel.marginal_weights(hour, day, n_ahus)[2]
        if elec_weight_now is None
        else float(elec_weight_now)
    )
    w_peak = AlignedCostModel.marginal_weights(14.0, day, n_ahus)[2]

    h_rad = 2.0 * math.pi * (float(hour) % 24.0) / 24.0
    now_f = 1.0 if now_flag else 0.0
    h_start = 0.0 if now_flag else min(max(float(wait_hours), 0.0), 6.0) / 6.0
    h_end = float(np.clip(float(day_end) - float(hour), 0.0, 13.0) / 13.0) if now_flag else 0.0
    wkday = 1.0 if (day is None or int(day) % 7 <= 4) else 0.0
    occ_frac = float(np.clip(float(current_occ) / max(float(peak_occ), 1.0), 0.0, 1.0))

    X = np.empty((nz, len(VALUE_FEATURE_NAMES)), dtype=np.float64)
    X[:, 0] = t_vec - t_mid
    X[:, 1] = m_vec - t_mid
    X[:, 2] = np.maximum(t_lo - t_vec, 0.0)
    X[:, 3] = np.maximum(t_vec - t_hi, 0.0)
    X[:, 4] = o_vec - t_mid
    X[:, 5] = float(oat_ema24) - t_mid
    X[:, 6] = float(oat_trend6)
    X[:, 7] = float(oat_swing24)
    X[:, 8] = np.maximum(t_vec - o_vec, 0.0)
    X[:, 9] = now_f
    X[:, 10] = h_start
    X[:, 11] = h_end
    X[:, 12] = math.sin(h_rad)
    X[:, 13] = math.cos(h_rad)
    X[:, 14] = wkday
    X[:, 15] = w_now
    X[:, 16] = w_peak - w_now
    X[:, 17] = np.asarray(u_ext, dtype=np.float64) / area_safe
    X[:, 18] = np.asarray(k_mass, dtype=np.float64) / area_safe
    X[:, 19] = np.clip((300.0 / gain_safe) / area_safe, 500.0, 15000.0) / 5000.0
    X[:, 20] = np.asarray(u_int, dtype=np.float64) / area_safe
    X[:, 21] = np.asarray(ext_perim_ratio, dtype=np.float64)
    X[:, 22] = np.asarray(is_corner, dtype=np.float64)
    X[:, 23] = np.asarray(released, dtype=np.float64)
    X[:, 24] = occ_frac
    return np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
