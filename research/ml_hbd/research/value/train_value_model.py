"""Train and benchmark 3 Phase 5 Value / Shadow-Price model families under LOBO & LOWO CV."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.value.features import (
    IDX_D_AIR,
    IDX_D_MASS,
    IDX_ECON,
    IDX_S_HI,
    IDX_S_LO,
    VALUE_FEATURE_NAMES,
)
from research.value.models import CTX_INDICES, ZoneValueModel, build_sobolev_basis_and_grad

ALPHA_M = 0.022


def _perturb_temp_features(X: np.ndarray, delta: float, alpha_m: float = ALPHA_M) -> np.ndarray:
    """Shift temperature-dependent features by delta (K) consistently."""
    Xp = X.astype(np.float64).copy()
    t_mid_est = 295.5  # cancels cleanly in T_lo / T_hi recovery when s_lo/s_hi inactive
    t_air_new = Xp[:, IDX_D_AIR] + delta
    # Recover local bounds relative to T_mid: T_lo - T_mid = d_air + s_lo (active when s_lo > 0), etc.
    # For small delta around interior, s_lo and s_hi adjust linearly where active; exact shift on comfort=[294, 297]:
    # T_air = 295.5 + d_air, so s_lo' = max(294 - (295.5 + d_air + delta), 0) = max(-1.5 - d_air - delta, 0)
    # Wait: compute robustly using per-row comfort bounds only when comfort=[294,297] or fallback locally:
    t_new = t_mid_est + t_air_new
    Xp[:, IDX_D_AIR] = t_air_new
    Xp[:, IDX_D_MASS] = Xp[:, IDX_D_MASS] + alpha_m * delta
    Xp[:, IDX_S_LO] = np.maximum(294.0 - t_new, 0.0)
    Xp[:, IDX_S_HI] = np.maximum(t_new - 297.0, 0.0)
    # econ_headroom = max(T_z - oat, 0); note oat_z = T_mid + X[:, 4]
    t_oat = t_mid_est + Xp[:, 4]
    Xp[:, IDX_ECON] = np.maximum(t_new - t_oat, 0.0)
    return Xp


def _fit_sobolev_spline_ridge(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    lam_tr: np.ndarray,
    groups_tr: np.ndarray,
) -> dict[str, Any]:
    """Fit Sobolev-regularized SplinePolyRidge with inner GroupKFold on alpha & beta_sob."""
    ctx_tr = X_tr[:, CTX_INDICES]
    ctx_mean = np.mean(ctx_tr, axis=0)
    ctx_scale = np.maximum(np.std(ctx_tr, axis=0), 1e-6)

    Phi, dPhi = build_sobolev_basis_and_grad(X_tr, ctx_mean, ctx_scale, alpha_m=ALPHA_M)
    n_cols = Phi.shape[1]
    eye = np.eye(n_cols, dtype=np.float64)
    eye[0, 0] = 1e-6  # minimal regularization on intercept

    # Inner GroupKFold selection over (alpha, beta_sob)
    unique_g = np.unique(groups_tr)
    n_splits = min(3, len(unique_g))
    if n_splits >= 2:
        gkf = GroupKFold(n_splits=n_splits)
        fold_stats = []
        for tr_i, va_i in gkf.split(Phi, y_tr, groups_tr):
            P_tr, dP_tr = Phi[tr_i], dPhi[tr_i]
            P_va, dP_va = Phi[va_i], dPhi[va_i]
            fold_stats.append((
                P_tr.T @ P_tr,
                P_tr.T @ y_tr[tr_i],
                dP_tr.T @ dP_tr,
                dP_tr.T @ lam_tr[tr_i],
                P_va,
                y_tr[va_i],
                dP_va,
                lam_tr[va_i],
            ))
        best_score = float("inf")
        best_params = (100.0, 100.0)
        y_scale = max(float(np.std(y_tr)), 1.0)
        lam_scale = max(float(np.std(lam_tr)), 1.0)
        for beta_sob in (25.0, 100.0, 300.0):
            for alpha in (10.0, 100.0, 1000.0, 3000.0):
                losses = []
                for A_v, b_v, A_d, b_d, Pv, yv, dPv, lv in fold_stats:
                    w = np.linalg.solve(A_v + beta_sob * A_d + alpha * eye, b_v + beta_sob * b_d)
                    e_v = np.mean(np.abs(Pv @ w - yv)) / y_scale
                    e_l = np.mean(np.abs(dPv @ w - lv)) / lam_scale
                    losses.append(0.3 * e_v + 0.7 * e_l)
                mean_loss = float(np.mean(losses))
                if mean_loss < best_score:
                    best_score = mean_loss
                    best_params = (alpha, beta_sob)
        best_alpha, best_beta = best_params
    else:
        best_alpha, best_beta = 100.0, 100.0

    A = Phi.T @ Phi + best_beta * (dPhi.T @ dPhi) + best_alpha * eye
    b = Phi.T @ y_tr + best_beta * (dPhi.T @ lam_tr)
    weights = np.linalg.solve(A, b)

    return {
        "kind": "spline_poly_ridge",
        "feature_names": list(VALUE_FEATURE_NAMES),
        "alpha_m": ALPHA_M,
        "alpha": float(best_alpha),
        "beta_sob": float(best_beta),
        "ctx_mean": ctx_mean.tolist(),
        "ctx_scale": ctx_scale.tolist(),
        "weights": weights.tolist(),
    }


def _fit_entity_mlp(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    lam_tr: np.ndarray,
    max_samples: int = 80000,
) -> dict[str, Any]:
    """Fit EntityMLP (value + analytical tanh grad AND direct shadow-price head)."""
    rng = np.random.RandomState(72001)
    if X_tr.shape[0] > max_samples:
        idx = rng.choice(X_tr.shape[0], size=max_samples, replace=False)
        X_fit, y_fit, l_fit = X_tr[idx], y_tr[idx], lam_tr[idx]
    else:
        X_fit, y_fit, l_fit = X_tr, y_tr, lam_tr

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X_fit)

    mlp_val = MLPRegressor(
        hidden_layer_sizes=(64, 32),
        activation="tanh",
        alpha=1e-2,
        early_stopping=True,
        max_iter=150,
        batch_size=1024,
        random_state=72001,
    )
    mlp_val.fit(Xs, y_fit)

    mlp_lam = MLPRegressor(
        hidden_layer_sizes=(64, 32),
        activation="tanh",
        alpha=1e-2,
        early_stopping=True,
        max_iter=150,
        batch_size=1024,
        random_state=72001,
    )
    mlp_lam.fit(Xs, l_fit)

    return {
        "kind": "entity_mlp",
        "feature_names": list(VALUE_FEATURE_NAMES),
        "alpha_m": ALPHA_M,
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "coefs": [c.tolist() for c in mlp_val.coefs_],
        "intercepts": [b.tolist() for b in mlp_val.intercepts_],
        "direct_lambda": {
            "coefs": [c.tolist() for c in mlp_lam.coefs_],
            "intercepts": [b.tolist() for b in mlp_lam.intercepts_],
        },
    }


def _fit_hist_gbdt(
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    lam_tr: np.ndarray,
) -> tuple[HistGradientBoostingRegressor, HistGradientBoostingRegressor]:
    reg_val = HistGradientBoostingRegressor(
        max_depth=6,
        max_iter=200,
        l2_regularization=1.0,
        random_state=72001,
    )
    reg_val.fit(X_tr, y_tr)

    reg_lam = HistGradientBoostingRegressor(
        max_depth=6,
        max_iter=200,
        l2_regularization=1.0,
        random_state=72001,
    )
    reg_lam.fit(X_tr, lam_tr)
    return reg_val, reg_lam


def _compute_metrics(
    y_true: np.ndarray,
    lam_true: np.ndarray,
    y_pred: np.ndarray,
    lam_pred: np.ndarray,
) -> dict[str, float]:
    sig_mask = np.abs(lam_true) > 2.0
    sign_acc = float(np.mean(np.sign(lam_pred[sig_mask]) == np.sign(lam_true[sig_mask]))) if np.any(sig_mask) else 0.0
    return {
        "val_mae": float(mean_absolute_error(y_true, y_pred)),
        "val_rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "val_r2": float(r2_score(y_true, y_pred)),
        "lam_mae": float(mean_absolute_error(lam_true, lam_pred)),
        "lam_rmse": float(np.sqrt(mean_squared_error(lam_true, lam_pred))),
        "lam_r2": float(r2_score(lam_true, lam_pred)),
        "lam_sign_acc": sign_acc,
        "n_eval": int(y_true.size),
    }


def _aggregate_fold_metrics(fold_list: list[dict[str, float]]) -> dict[str, float]:
    keys = ("val_mae", "val_rmse", "val_r2", "lam_mae", "lam_rmse", "lam_r2", "lam_sign_acc")
    return {k: float(np.mean([f[k] for f in fold_list])) for k in keys}


def _run_cv_suite(
    X: np.ndarray,
    y: np.ndarray,
    lam: np.ndarray,
    groups: np.ndarray,
    suite_name: str,
    cv_models: set[str],
) -> dict[str, Any]:
    unique_groups = sorted(np.unique(groups).tolist())
    all_keys = ("spline_poly_ridge", "hist_gbdt_fd", "hist_gbdt_direct", "entity_mlp_grad", "entity_mlp_direct")
    active_keys = [k for k in all_keys if k in cv_models]
    per_model: dict[str, list[dict[str, float]]] = {k: [] for k in active_keys}
    latencies_ms: dict[str, list[float]] = {k: [] for k in active_keys}

    X_30 = X[:30].astype(np.float64)
    for g in unique_groups:
        va_mask = groups == g
        tr_mask = ~va_mask
        X_tr, y_tr, lam_tr, grp_tr = X[tr_mask], y[tr_mask], lam[tr_mask], groups[tr_mask]
        X_va, y_va, lam_va = X[va_mask], y[va_mask], lam[va_mask]

        # 1. Sobolev SplinePolyRidge
        if "spline_poly_ridge" in cv_models:
            spec_sp = _fit_sobolev_spline_ridge(X_tr, y_tr, lam_tr, grp_tr)
            mdl_sp = ZoneValueModel(spec_sp)
            yv_sp, lv_sp = mdl_sp.predict_value_and_lambda(X_va)
            per_model["spline_poly_ridge"].append(_compute_metrics(y_va, lam_va, yv_sp, lv_sp))
            t0 = time.perf_counter()
            for _ in range(20):
                mdl_sp.predict_value_and_lambda(X_30)
            latencies_ms["spline_poly_ridge"].append((time.perf_counter() - t0) * 1000.0 / 20.0)

        # 2. HistGBDT (finite-diff & direct)
        if "hist_gbdt_fd" in cv_models or "hist_gbdt_direct" in cv_models:
            hgb_v, hgb_l = _fit_hist_gbdt(X_tr, y_tr, lam_tr)
            yv_hgb = hgb_v.predict(X_va)
            t0 = time.perf_counter()
            for _ in range(10):
                hgb_v.predict(X_30)
                hgb_l.predict(X_30)
            hgb_ms = (time.perf_counter() - t0) * 1000.0 / 10.0
            if "hist_gbdt_fd" in cv_models:
                lv_fd = hgb_v.predict(_perturb_temp_features(X_va, 0.5)) - hgb_v.predict(_perturb_temp_features(X_va, -0.5))
                per_model["hist_gbdt_fd"].append(_compute_metrics(y_va, lam_va, yv_hgb, lv_fd))
                latencies_ms["hist_gbdt_fd"].append(hgb_ms)
            if "hist_gbdt_direct" in cv_models:
                lv_dir = hgb_l.predict(X_va)
                per_model["hist_gbdt_direct"].append(_compute_metrics(y_va, lam_va, yv_hgb, lv_dir))
                latencies_ms["hist_gbdt_direct"].append(hgb_ms)

        # 3. EntityMLP (analytical tanh backprop & direct head)
        if "entity_mlp_grad" in cv_models or "entity_mlp_direct" in cv_models:
            spec_mlp = _fit_entity_mlp(X_tr, y_tr, lam_tr)
            if "entity_mlp_grad" in cv_models:
                spec_mlp_grad = dict(spec_mlp)
                spec_mlp_grad.pop("direct_lambda", None)
                mdl_mlp_g = ZoneValueModel(spec_mlp_grad)
                yv_mg, lv_mg = mdl_mlp_g.predict_value_and_lambda(X_va)
                per_model["entity_mlp_grad"].append(_compute_metrics(y_va, lam_va, yv_mg, lv_mg))
                t0 = time.perf_counter()
                for _ in range(20):
                    mdl_mlp_g.predict_value_and_lambda(X_30)
                latencies_ms["entity_mlp_grad"].append((time.perf_counter() - t0) * 1000.0 / 20.0)
            if "entity_mlp_direct" in cv_models:
                mdl_mlp_d = ZoneValueModel(spec_mlp)
                yv_md, lv_md = mdl_mlp_d.predict_value_and_lambda(X_va)
                per_model["entity_mlp_direct"].append(_compute_metrics(y_va, lam_va, yv_md, lv_md))
                t0 = time.perf_counter()
                for _ in range(20):
                    mdl_mlp_d.predict_value_and_lambda(X_30)
                latencies_ms["entity_mlp_direct"].append((time.perf_counter() - t0) * 1000.0 / 20.0)

        parts = [f"{k}(lamMAE={per_model[k][-1]['lam_mae']:5.2f}, sign={per_model[k][-1]['lam_sign_acc']:.3f})" for k in active_keys]
        print(f"  [{suite_name}:{g}] " + " | ".join(parts), flush=True)

    summary = {}
    for m_name, folds in per_model.items():
        agg = _aggregate_fold_metrics(folds)
        agg["ms_per_30zones"] = float(np.mean(latencies_ms[m_name]))
        summary[m_name] = agg
    return summary


def _load_and_merge_datasets(
    dataset_path: Path,
    extra_dataset_paths: list[Path],
    r0_model_path: Path | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    paths = [dataset_path, *extra_dataset_paths]
    X_list, y_list, lam_list, b_list, c_list = [], [], [], [], []
    mdl_r0 = ZoneValueModel.from_json(r0_model_path) if (r0_model_path is not None and r0_model_path.exists()) else None

    for p in paths:
        d = np.load(p, allow_pickle=False)
        X_list.append(d["X"].astype(np.float64))
        lam_list.append(d["lambda_cf"].astype(np.float64))
        b_list.append(d["buildings"].astype(str))
        c_list.append(d["climates"].astype(str))
        if mdl_r0 is not None:
            gamma = float(d["gamma"])
            v_next, _ = mdl_r0.predict_value_and_lambda(d["next_X"].astype(np.float64))
            y_td = d["c_step"].astype(np.float64) + gamma * np.maximum(v_next, 0.0)
            y_list.append(0.5 * d["y_mc"].astype(np.float64) + 0.5 * y_td)
        else:
            y_list.append(d["y_mc"].astype(np.float64))

    return (
        np.vstack(X_list),
        np.concatenate(y_list),
        np.concatenate(lam_list),
        np.concatenate(b_list),
        np.concatenate(c_list),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--extra-dataset", type=Path, nargs="*", default=[])
    parser.add_argument("--r0-model", type=Path, default=None)
    parser.add_argument("--out-model", type=Path, required=True)
    parser.add_argument("--out-metrics", type=Path, default=None)
    parser.add_argument("--fit-only", action="store_true")
    parser.add_argument("--cv-models", type=str, default="all")
    parser.add_argument("--force-kind", choices=["auto", "spline_poly_ridge", "entity_mlp_direct", "entity_mlp_grad"], default="auto")
    args = parser.parse_args()

    X, y, lam, buildings, climates = _load_and_merge_datasets(args.dataset, args.extra_dataset, args.r0_model)
    print(f"Loaded {X.shape[0]} samples from {args.dataset}" + (f" + {[str(x) for x in args.extra_dataset]}" if args.extra_dataset else ""))

    all_keys = ("spline_poly_ridge", "hist_gbdt_fd", "hist_gbdt_direct", "entity_mlp_grad", "entity_mlp_direct")
    cv_models = set(all_keys) if args.cv_models == "all" else {m.strip() for m in args.cv_models.split(",") if m.strip()}
    selected_kind = args.force_kind
    metrics_payload: dict[str, Any] = {}

    if not args.fit_only:
        print(f"Running 5-fold LOBO CV ({sorted(cv_models)})...")
        lobo = _run_cv_suite(X, y, lam, buildings, "LOBO", cv_models)
        print(f"Running 5-fold LOWO CV ({sorted(cv_models)})...")
        lowo = _run_cv_suite(X, y, lam, climates, "LOWO", cv_models)

        deployable = [k for k in ("spline_poly_ridge", "entity_mlp_grad", "entity_mlp_direct") if k in lobo]
        if selected_kind == "auto":
            selected_kind = min(
                deployable,
                key=lambda k: (0.5 * (lobo[k]["lam_mae"] + lowo[k]["lam_mae"]), -0.5 * (lobo[k]["lam_sign_acc"] + lowo[k]["lam_sign_acc"])),
            )
        metrics_payload = {
            "n_samples": int(X.shape[0]),
            "lobo": lobo,
            "lowo": lowo,
            "selected_deployable_model": selected_kind,
        }
        print("\n=== CV SUMMARY (Mean LOBO / LOWO) ===")
        for m in [k for k in all_keys if k in lobo]:
            print(
                f"  {m:18s} | "
                f"LOBO valMAE={lobo[m]['val_mae']:6.1f} R2={lobo[m]['val_r2']:.3f} lamMAE={lobo[m]['lam_mae']:5.2f} sign={lobo[m]['lam_sign_acc']:.3f} | "
                f"LOWO valMAE={lowo[m]['val_mae']:6.1f} R2={lowo[m]['val_r2']:.3f} lamMAE={lowo[m]['lam_mae']:5.2f} sign={lowo[m]['lam_sign_acc']:.3f} | "
                f"{lobo[m]['ms_per_30zones']:.3f}ms"
            )
        print(f"Selected deployable model: {selected_kind}")

    # Fit final exported model on full provided dataset
    if selected_kind in ("auto", "spline_poly_ridge"):
        spec = _fit_sobolev_spline_ridge(X, y, lam, buildings)
    elif selected_kind == "entity_mlp_grad":
        spec = _fit_entity_mlp(X, y, lam)
        spec.pop("direct_lambda", None)
    else:
        spec = _fit_entity_mlp(X, y, lam)

    args.out_model.parent.mkdir(parents=True, exist_ok=True)
    with args.out_model.open("w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1)
    print(f"Exported pure-NumPy ValueModel ({spec['kind']}) -> {args.out_model} ({args.out_model.stat().st_size} bytes)")

    if args.out_metrics is not None and metrics_payload:
        args.out_metrics.parent.mkdir(parents=True, exist_ok=True)
        with args.out_metrics.open("w", encoding="utf-8") as f:
            json.dump(metrics_payload, f, indent=2)
        print(f"Saved CV metrics -> {args.out_metrics}")


if __name__ == "__main__":
    main()
