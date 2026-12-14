"""Train and evaluate 6-fold Leave-One-Building-Out (LOBO) Geometry ML Priors.

Compares hbd_default, train_mean, Ridge (linear), RandomForestRegressor, and
HistGradientBoostingRegressor on the 323-zone thermal ID dataset from Phase 3 step 1.
Saves per-fold anti-leakage priors in experiments/phase3/lobo_priors/, the final
6-building deployment prior in research/models/geometry_prior_v1.json, and full
CV metrics in reports/phase3/lobo_prior_metrics.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

TARGETS = [
    "cap_j_per_m2k",
    "u_ext_per_m",
    "u_int_per_m",
    "k_mass_per_m2",
    "q_mode_w_per_m2",
]

TARGET_BOUNDS: dict[str, tuple[float, float]] = {
    "cap_j_per_m2k": (3200.0, 4800.0),
    "u_ext_per_m": (0.5, 18.0),
    "u_int_per_m": (0.5, 18.0),
    "k_mass_per_m2": (3.0, 25.0),
    "q_mode_w_per_m2": (6.0, 10.0),
}

HBD_DEFAULTS: dict[str, float] = {
    "cap_j_per_m2k": 3620.0,
    "u_ext_per_m": 0.0,
    "u_int_per_m": 0.0,
    "k_mass_per_m2": 8.0,
    "q_mode_w_per_m2": 8.0,
}

# Target-level linear feature subset reduces overfitting risk across only 6 buildings.
RIDGE_ALPHAS = np.logspace(0, 4, 21)
SEED = 72001


def _build_model(model_name: str):
    if model_name == "ridge":
        return Pipeline([
            ("scaler", StandardScaler()),
            ("ridge", Ridge(alpha=100.0)),
        ])
    if model_name == "random_forest":
        return RandomForestRegressor(
            n_estimators=200,
            max_depth=5,
            min_samples_leaf=4,
            random_state=SEED,
            n_jobs=1,
        )
    if model_name == "hist_gbdt":
        return HistGradientBoostingRegressor(
            max_depth=4,
            max_iter=150,
            learning_rate=0.05,
            min_samples_leaf=8,
            l2_regularization=2.0,
            random_state=SEED,
        )
    raise ValueError(f"Unknown model: {model_name}")


def _fit_group_ridge(X_tr: np.ndarray, y_tr: np.ndarray, groups_tr: np.ndarray) -> Pipeline:
    """Tune Ridge alpha using strict GroupKFold by building inside the training fold."""
    unique_g = np.unique(groups_tr)
    n_splits = min(5, len(unique_g))
    best_alpha = float(RIDGE_ALPHAS[len(RIDGE_ALPHAS) // 2])
    if n_splits >= 2:
        gkf = GroupKFold(n_splits=n_splits)
        best_loss = float("inf")
        for alpha in RIDGE_ALPHAS:
            errs = []
            for tr_i, va_i in gkf.split(X_tr, y_tr, groups_tr):
                pipe = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=float(alpha)))])
                pipe.fit(X_tr[tr_i], y_tr[tr_i])
                errs.append(np.abs(pipe.predict(X_tr[va_i]) - y_tr[va_i]))
            loss = float(np.mean(np.concatenate(errs)))
            if loss < best_loss:
                best_loss = loss
                best_alpha = float(alpha)
    pipe = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=best_alpha))])
    pipe.fit(X_tr, y_tr)
    return pipe


def _extract_ridge_weights(pipe: Pipeline, lo: float, hi: float) -> dict[str, Any]:
    scaler: StandardScaler = pipe.named_steps["scaler"]
    ridge: Ridge = pipe.named_steps["ridge"]
    return {
        "kind": "ridge_linear",
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "coef": ridge.coef_.tolist(),
        "intercept": float(ridge.intercept_),
        "alpha": float(ridge.alpha),
        "clip_bounds": [float(lo), float(hi)],
    }


def _export_rf_json(rf: RandomForestRegressor, lo: float, hi: float) -> dict[str, Any]:
    """Export RandomForestRegressor trees to pure JSON so inference needs only NumPy."""
    trees = []
    for est in rf.estimators_:
        t = est.tree_
        trees.append({
            "children_left": t.children_left.tolist(),
            "children_right": t.children_right.tolist(),
            "feature": t.feature.tolist(),
            "threshold": np.round(t.threshold, 6).tolist(),
            "value": np.round(t.value[:, 0, 0], 6).tolist(),
        })
    return {
        "kind": "rf_trees",
        "n_estimators": len(trees),
        "trees": trees,
        "clip_bounds": [float(lo), float(hi)],
    }


def _fit_and_predict_target(
    model_name: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    X_test: np.ndarray,
    target_name: str,
) -> tuple[np.ndarray, dict[str, Any], Any]:
    lo, hi = TARGET_BOUNDS[target_name]
    if model_name == "hbd_default":
        val = float(HBD_DEFAULTS[target_name])
        pred = np.full(X_test.shape[0], val, dtype=np.float64)
        return pred, {"kind": "constant", "value": val, "clip_bounds": [lo, hi]}, None
    if model_name == "train_mean":
        val = float(np.clip(np.mean(y_train), lo, hi))
        pred = np.full(X_test.shape[0], val, dtype=np.float64)
        return pred, {"kind": "constant", "value": val, "clip_bounds": [lo, hi]}, None

    if model_name == "ridge":
        est = _fit_group_ridge(X_train, y_train, groups_train)
        pred = np.clip(est.predict(X_test), lo, hi)
        return pred, _extract_ridge_weights(est, lo, hi), None

    est = _build_model(model_name)
    est.fit(X_train, y_train)
    pred = np.clip(est.predict(X_test), lo, hi)
    if model_name == "random_forest":
        return pred, _export_rf_json(est, lo, hi), est
    spec = {"kind": f"joblib:{model_name}", "clip_bounds": [lo, hi]}
    return pred, spec, est


def _evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    nmae = float(mae / max(float(np.mean(np.abs(y_true))), 1e-6))
    return {"mae": round(mae, 5), "rmse": round(rmse, 5), "nmae": round(nmae, 5)}


def _fit_full_model_spec(
    model_name: str,
    X: np.ndarray,
    groups: np.ndarray,
    targets_dict: dict[str, np.ndarray],
    feature_names: list[str],
    held_out: str | None,
    joblib_dir: Path | None = None,
    tag: str = "full",
) -> dict[str, Any]:
    target_specs: dict[str, Any] = {}
    for tgt in TARGETS:
        y_all = targets_dict[tgt]
        valid = np.isfinite(y_all)
        lo, hi = TARGET_BOUNDS[tgt]
        if model_name == "train_mean":
            val = float(np.clip(np.mean(y_all[valid]), lo, hi))
            target_specs[tgt] = {"kind": "constant", "value": val, "clip_bounds": [lo, hi]}
        elif model_name == "ridge":
            est = _fit_group_ridge(X[valid], y_all[valid], groups[valid])
            target_specs[tgt] = _extract_ridge_weights(est, lo, hi)
        elif model_name == "random_forest":
            est = _build_model("random_forest")
            est.fit(X[valid], y_all[valid])
            target_specs[tgt] = _export_rf_json(est, lo, hi)
        else:
            est = _build_model(model_name)
            est.fit(X[valid], y_all[valid])
            assert joblib_dir is not None
            joblib_dir.mkdir(parents=True, exist_ok=True)
            jb_path = joblib_dir / f"{tag}_{model_name}_{tgt}.joblib"
            joblib.dump(est, jb_path)
            target_specs[tgt] = {
                "kind": f"joblib:{model_name}",
                "joblib_path": str(jb_path),
                "clip_bounds": [lo, hi],
            }

    return {
        "version": "geometry_prior_v1",
        "model_family": model_name,
        "held_out_building": held_out,
        "feature_names": feature_names,
        "targets": target_specs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="6-fold LOBO CV for Geometry ML Prior.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "experiments" / "phase3" / "thermal_id_dataset.json",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "experiments" / "phase3",
    )
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=REPO_ROOT / "reports" / "phase3",
    )
    parser.add_argument(
        "--models-dir",
        type=Path,
        default=REPO_ROOT / "research" / "models",
    )
    args = parser.parse_args()

    with args.dataset.open("r", encoding="utf-8") as f:
        dataset = json.load(f)

    feature_names: list[str] = dataset["feature_names"]
    records: list[dict[str, Any]] = dataset["zones"]
    buildings = np.array([r["building"] for r in records])
    unique_buildings = sorted(set(buildings.tolist()))

    X = np.array([[r["features"][fn] for fn in feature_names] for r in records], dtype=np.float64)
    targets_arr: dict[str, np.ndarray] = {}
    for tgt in TARGETS:
        vals = [r["targets"][tgt] if r["targets"][tgt] is not None else np.nan for r in records]
        targets_arr[tgt] = np.array(vals, dtype=np.float64)

    candidate_models = ["hbd_default", "train_mean", "ridge", "random_forest", "hist_gbdt"]
    cv_results: dict[str, Any] = {}

    for mname in candidate_models:
        oof_preds = {tgt: np.full(len(records), np.nan, dtype=np.float64) for tgt in TARGETS}
        fold_metrics: dict[str, dict[str, Any]] = {}
        for held_out in unique_buildings:
            te_mask = buildings == held_out
            tr_mask = ~te_mask
            fold_metrics[held_out] = {}
            for tgt in TARGETS:
                y_all = targets_arr[tgt]
                valid = np.isfinite(y_all)
                tr_idx = tr_mask & valid
                te_idx = te_mask & valid
                if not np.any(te_idx):
                    continue
                pred, _, _ = _fit_and_predict_target(
                    mname, X[tr_idx], y_all[tr_idx], buildings[tr_idx], X[te_idx], tgt
                )
                oof_preds[tgt][te_idx] = pred
                fold_metrics[held_out][tgt] = _evaluate_predictions(y_all[te_idx], pred)

        overall: dict[str, Any] = {}
        nmaes = []
        for tgt in TARGETS:
            valid = np.isfinite(targets_arr[tgt]) & np.isfinite(oof_preds[tgt])
            overall[tgt] = _evaluate_predictions(targets_arr[tgt][valid], oof_preds[tgt][valid])
            nmaes.append(overall[tgt]["nmae"])
        cv_results[mname] = {
            "overall": overall,
            "mean_nmae_all_5": round(float(np.mean(nmaes)), 5),
            "mean_nmae_core_4": round(
                float(np.mean([overall[t]["nmae"] for t in ["cap_j_per_m2k", "u_ext_per_m", "u_int_per_m", "k_mass_per_m2"]])),
                5,
            ),
            "per_building": fold_metrics,
        }
        print(
            f"[LOBO] {mname:14s} | mean_nmae_5={cv_results[mname]['mean_nmae_all_5']:.4f} | "
            + " | ".join(
                f"{t}={overall[t]['mae']:.3f} ({overall[t]['nmae']*100:.1f}%)"
                for t in TARGETS
            ),
            flush=True,
        )

    # Selection rule: pick lowest mean_nmae_all_5 among ML models + train_mean,
    # preferring Ridge if within 2% relative error of the best tree model.
    ml_candidates = ["train_mean", "ridge", "random_forest", "hist_gbdt"]
    best_any = min(ml_candidates, key=lambda m: cv_results[m]["mean_nmae_all_5"])
    best_err = cv_results[best_any]["mean_nmae_all_5"]
    ridge_err = cv_results["ridge"]["mean_nmae_all_5"]
    if ridge_err <= 1.02 * best_err:
        winner = "ridge"
    else:
        winner = best_any
    print(f"[LOBO] Selected winner: {winner} (best_any={best_any} @ {best_err:.5f}, ridge @ {ridge_err:.5f})")

    # Save held-out fold priors (for unbiased evaluation on every building, especially building_train_8).
    lobo_dir = args.out_dir / "lobo_priors"
    lobo_dir.mkdir(parents=True, exist_ok=True)
    for held_out in unique_buildings:
        tr_mask = buildings != held_out
        fold_targets = {tgt: targets_arr[tgt][tr_mask] for tgt in TARGETS}
        spec = _fit_full_model_spec(
            winner,
            X[tr_mask],
            buildings[tr_mask],
            fold_targets,
            feature_names,
            held_out=held_out,
            joblib_dir=lobo_dir / "artifacts",
            tag=f"fold_{held_out}",
        )
        fold_path = lobo_dir / f"fold_{held_out}.json"
        with fold_path.open("w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)

    # Save full 6-building deployment prior for Phase 6 OOD & Kaggle submission.
    args.models_dir.mkdir(parents=True, exist_ok=True)
    full_spec = _fit_full_model_spec(
        winner,
        X,
        buildings,
        targets_arr,
        feature_names,
        held_out=None,
        joblib_dir=args.models_dir / "artifacts",
        tag="full_v1",
    )
    deploy_path = args.models_dir / "geometry_prior_v1.json"
    with deploy_path.open("w", encoding="utf-8") as f:
        json.dump(full_spec, f, indent=2)

    args.report_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = args.report_dir / "lobo_prior_metrics.json"
    summary_payload = {
        "n_zones": len(records),
        "buildings": unique_buildings,
        "targets": TARGETS,
        "winner": winner,
        "best_any": best_any,
        "selection_rule": "Prefer ridge if within 2% relative MAE of best tree model",
        "models": cv_results,
    }
    with metrics_path.open("w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2)
    print(f"Saved LOBO priors to {lobo_dir}, deployment prior to {deploy_path}, metrics to {metrics_path}")


if __name__ == "__main__":
    main()
