"""Pure-NumPy runtime Value & Shadow-Price models for Phase 5.

Supports serialization/deserialization to JSON for zero-dependency deployment
inside the offline Kaggle v3 notebook:
  - SplinePolyRidge : Sobolev-trained smooth spline + polynomial interaction Ridge
                      with exact analytical (J_z, dJ/dT_z) evaluation (< 0.05 ms).
  - EntityMLPModel  : Pure-NumPy inference & analytical tanh backprop gradient for
                      sklearn MLPRegressor (plus optional direct shadow-price head).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from research.value.features import (
    IDX_D_AIR,
    IDX_D_MASS,
    IDX_ECON,
    IDX_S_HI,
    IDX_S_LO,
    VALUE_FEATURE_NAMES,
)

# Non-temperature context column indices inside VALUE_FEATURE_NAMES
CTX_INDICES: tuple[int, ...] = tuple(
    i
    for i in range(len(VALUE_FEATURE_NAMES))
    if i not in (IDX_D_AIR, IDX_D_MASS, IDX_S_LO, IDX_S_HI, IDX_ECON)
)

AIR_KNOTS: tuple[float, ...] = (-4.0, -2.0, -1.0, 0.0, 1.0, 2.0, 4.0)


def build_sobolev_basis_and_grad(
    X: np.ndarray,
    ctx_mean: np.ndarray,
    ctx_scale: np.ndarray,
    alpha_m: float = 0.022,
) -> tuple[np.ndarray, np.ndarray]:
    """Build smooth spline+poly feature matrix Phi (N, D) and exact dPhi/dT_z (N, D).

    Every feature in Phi depends on T_z only through:
      x0 = d_air, x1 = d_mass, x2 = s_lo, x3 = s_hi, x8 = econ_headroom
    so exact Sobolev derivative w.r.t. one-step/slow temperature perturbation (1, alpha_m)
    is closed-form and zero-error.
    """
    n = X.shape[0]
    d_air = X[:, IDX_D_AIR]
    d_mass = X[:, IDX_D_MASS]
    s_lo = X[:, IDX_S_LO]
    s_hi = X[:, IDX_S_HI]
    econ = X[:, IDX_ECON]

    # Exact chain-rule partial derivatives wrt T_z (normalized by /5.0 where noted)
    g_air = np.ones(n, dtype=np.float64)
    g_mass = np.full(n, float(alpha_m), dtype=np.float64)
    g_slo = np.where(s_lo > 0.0, -1.0, 0.0)
    g_shi = np.where(s_hi > 0.0, 1.0, 0.0)
    g_econ = np.where(econ > 0.0, 1.0, 0.0)

    # Temperature-invariant standardized context vector
    z_ctx = (X[:, CTX_INDICES] - ctx_mean) / np.maximum(ctx_scale, 1e-6)

    # Extra nonlinear context drivers (also T_z-invariant)
    d_oat = X[:, 4] / 15.0
    d_oat_ema = X[:, 5] / 15.0
    swing24 = X[:, 7] / 10.0
    now_f = X[:, 9]
    h_start = X[:, 10]
    h_end = X[:, 11]
    w_peak_d = X[:, 16]
    released = X[:, 23]
    not_rel = 1.0 - released

    nl_ctx = np.column_stack([
        np.maximum(d_oat, 0.0),
        np.maximum(-d_oat, 0.0),
        np.maximum(d_oat_ema, 0.0),
        np.maximum(-d_oat_ema, 0.0),
        np.maximum(d_oat_ema, 0.0) ** 2,
        np.maximum(-d_oat_ema, 0.0) ** 2,
        swing24 * now_f,
        swing24 * (1.0 - now_f),
        now_f * h_end,
        (1.0 - now_f) * h_start,
        now_f * d_oat * not_rel,
        now_f * h_end * d_oat_ema * not_rel,
        (1.0 - now_f) * h_start * swing24,
        now_f * w_peak_d * not_rel,
        not_rel * np.maximum(-d_oat_ema, 0.0),
        not_rel * np.maximum(d_oat_ema, 0.0),
    ])
    full_ctx = np.hstack([np.ones((n, 1), dtype=np.float64), z_ctx, nl_ctx])  # (N, C)
    n_c = full_ctx.shape[1]

    # Scaled thermal states
    u_air = d_air / 5.0
    u_mass = d_mass / 5.0
    u_slo = s_lo / 5.0
    u_shi = s_hi / 5.0
    u_econ = econ / 10.0

    du_air = g_air / 5.0
    du_mass = g_mass / 5.0
    du_slo = g_slo / 5.0
    du_shi = g_shi / 5.0
    du_econ = g_econ / 10.0

    # Smooth C1 hinge splines on d_air
    spline_vals = []
    spline_grads = []
    for k in AIR_KNOTS:
        p = np.maximum(d_air - k, 0.0) / 5.0
        dp = np.where(d_air > k, 2.0 * p / 5.0, 0.0)
        spline_vals.append(p * p)
        spline_grads.append(dp)
        m = np.maximum(k - d_air, 0.0) / 5.0
        dm = np.where(d_air < k, -2.0 * m / 5.0, 0.0)
        spline_vals.append(m * m)
        spline_grads.append(dm)

    # Thermal nonlinear state vector (N, S) and exact d/dT_z (N, S)
    therm_poly = np.column_stack([
        u_air * u_air,
        u_mass * u_mass,
        u_air * u_mass,
        u_slo * u_slo,
        u_shi * u_shi,
        u_econ * u_econ,
        *spline_vals,
    ])
    dtherm_poly = np.column_stack([
        2.0 * u_air * du_air,
        2.0 * u_mass * du_mass,
        du_air * u_mass + u_air * du_mass,
        2.0 * u_slo * du_slo,
        2.0 * u_shi * du_shi,
        2.0 * u_econ * du_econ,
        *spline_grads,
    ])

    # Bilinear thermal-context interactions: u_k * full_ctx
    # Blocks: u_air * full_ctx, u_mass * full_ctx, u_slo * full_ctx, u_shi * full_ctx, u_econ * full_ctx
    n_therm_poly = therm_poly.shape[1]
    total_cols = n_c + n_therm_poly + 5 * n_c

    Phi = np.empty((n, total_cols), dtype=np.float64)
    dPhi = np.zeros((n, total_cols), dtype=np.float64)

    pos = 0
    Phi[:, pos : pos + n_c] = full_ctx
    pos += n_c

    Phi[:, pos : pos + n_therm_poly] = therm_poly
    dPhi[:, pos : pos + n_therm_poly] = dtherm_poly
    pos += n_therm_poly

    for u_vec, du_vec in (
        (u_air, du_air),
        (u_mass, du_mass),
        (u_slo, du_slo),
        (u_shi, du_shi),
        (u_econ, du_econ),
    ):
        Phi[:, pos : pos + n_c] = full_ctx * u_vec[:, None]
        dPhi[:, pos : pos + n_c] = full_ctx * du_vec[:, None]
        pos += n_c

    return Phi, dPhi


class ZoneValueModel:
    """Unified pure-NumPy evaluator for serialized Phase 5 Value & Shadow-Price models."""

    def __init__(self, spec: dict[str, Any]):
        self.spec = spec
        self.kind = str(spec["kind"])
        self.feature_names = tuple(spec["feature_names"])
        self.alpha_m = float(spec.get("alpha_m", 0.022))

        if self.kind == "spline_poly_ridge":
            self.ctx_mean = np.asarray(spec["ctx_mean"], dtype=np.float64)
            self.ctx_scale = np.asarray(spec["ctx_scale"], dtype=np.float64)
            self.weights = np.asarray(spec["weights"], dtype=np.float64)
        elif self.kind == "entity_mlp":
            self.scaler_mean = np.asarray(spec["scaler_mean"], dtype=np.float64)
            self.scaler_scale = np.maximum(np.asarray(spec["scaler_scale"], dtype=np.float64), 1e-6)
            self.coefs = [np.asarray(w, dtype=np.float64) for w in spec["coefs"]]
            self.intercepts = [np.asarray(b, dtype=np.float64) for b in spec["intercepts"]]
            self.direct_lambda = spec.get("direct_lambda")
            if self.direct_lambda is not None:
                self.lam_coefs = [np.asarray(w, dtype=np.float64) for w in self.direct_lambda["coefs"]]
                self.lam_intercepts = [np.asarray(b, dtype=np.float64) for b in self.direct_lambda["intercepts"]]
        else:
            raise ValueError(f"Unsupported ZoneValueModel kind: {self.kind!r}")

    @classmethod
    def from_json(cls, path: Path | str) -> "ZoneValueModel":
        with Path(path).open("r", encoding="utf-8") as f:
            return cls(json.load(f))

    def predict_value_and_lambda(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return (J_per_m2, lambda_per_m2) arrays of shape (N,)."""
        X_arr = np.asarray(X, dtype=np.float64)
        if self.kind == "spline_poly_ridge":
            Phi, dPhi = build_sobolev_basis_and_grad(
                X_arr,
                self.ctx_mean,
                self.ctx_scale,
                alpha_m=self.alpha_m,
            )
            val = Phi @ self.weights
            lam = dPhi @ self.weights
            return val, lam

        # EntityMLP: exact forward pass + tanh analytical backpropagation dJ/dT_z
        x_std = (X_arr - self.scaler_mean) / self.scaler_scale
        acts = [x_std]
        cur = x_std
        for idx, (W, b) in enumerate(zip(self.coefs, self.intercepts)):
            z = cur @ W + b
            if idx < len(self.coefs) - 1:
                cur = np.tanh(z)
            else:
                cur = z
            acts.append(cur)
        val = cur.reshape(-1)

        if self.direct_lambda is not None:
            lcur = x_std
            for idx, (W, b) in enumerate(zip(self.lam_coefs, self.lam_intercepts)):
                lz = lcur @ W + b
                lcur = np.tanh(lz) if idx < len(self.lam_coefs) - 1 else lz
            return val, lcur.reshape(-1)

        # Backprop scalar output gradient to standardized input
        grad = np.ones((X_arr.shape[0], 1), dtype=np.float64)
        for idx in range(len(self.coefs) - 1, -1, -1):
            grad = grad @ self.coefs[idx].T
            if idx > 0:
                a = acts[idx]
                grad = grad * (1.0 - a * a)
        grad_x = grad / self.scaler_scale

        # Chain rule wrt T_z
        lam = (
            grad_x[:, IDX_D_AIR]
            + self.alpha_m * grad_x[:, IDX_D_MASS]
            - np.where(X_arr[:, IDX_S_LO] > 0.0, grad_x[:, IDX_S_LO], 0.0)
            + np.where(X_arr[:, IDX_S_HI] > 0.0, grad_x[:, IDX_S_HI], 0.0)
            + np.where(X_arr[:, IDX_ECON] > 0.0, grad_x[:, IDX_ECON], 0.0)
        )
        return val, lam
