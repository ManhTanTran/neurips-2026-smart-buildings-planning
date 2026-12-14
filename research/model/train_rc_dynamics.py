"""Fit mô hình nhiệt bị chặn và so rollout trên các fold R6 đã khóa."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml
from scipy.optimize import lsq_linear
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from prepare_rc_dataset import CONFIG, ROOT, STEPS, check_arrays, hash_file, load_json, thermal_inputs, thermal_terms

MODELS = ("persistence", "ridge", "hist_gradient_boosting", "bounded_rc")


def load_case(record):
    path, metadata_path = (Path(p) for p in record["paths"])
    if hash_file(path) != record["dataset_sha256"] or hash_file(metadata_path) != record["metadata_sha256"]:
        raise ValueError(f"Checksum đầu vào R6 bị đổi: {record['scenario']}")
    meta = load_json(metadata_path)
    with np.load(path, allow_pickle=False) as data:
        obs, continuous, discrete = check_arrays(data, meta)
    by_name = {field: ix for ix, field in enumerate(meta["feature_names"])}
    return obs, continuous, discrete, meta, by_name


def build_training(cases, stride):
    samples = sum(case["design_rows"] for case in cases)
    matrix = np.empty((samples, 4), dtype=np.float32)
    targets = np.empty(samples, dtype=np.float32)
    stride_steps = np.arange(0, STEPS, stride)
    start = 0
    for case in cases:
        inputs = load_case(case)
        here = thermal_inputs(*inputs, stride_steps)
        following = thermal_inputs(*inputs, stride_steps + 1)
        x = thermal_terms(here).reshape(-1, 4)
        y = (following[0] - here[0]).ravel()
        end = start + len(x)
        matrix[start:end] = x
        targets[start:end] = y
        start = end
    if start != samples or not np.isfinite(targets).all():
        raise ValueError("Số hàng fit không khớp với inventory.")
    return matrix, targets


def fit_bounded(x, y, low, high):
    """Solve constrained least squares on the four-dimensional Gram matrix."""
    # QR keeps the residual norm equivalent while the constrained solve works
    # with a small matrix. Use float64 because the physical terms have different scales.
    gram = np.zeros((x.shape[1], x.shape[1]), dtype=float)
    cross = np.zeros(x.shape[1], dtype=float)
    for offset in range(0, len(x), 65536):
        block = x[offset:offset + 65536].astype(float)
        target = y[offset:offset + len(block)].astype(float)
        gram += block.T @ block
        cross += block.T @ target
    triangular = np.linalg.cholesky(gram).T
    right = np.linalg.solve(triangular.T, cross)
    result = lsq_linear(triangular, right, bounds=(low, high), tol=1e-11)
    if not result.success or not np.isfinite(result.x).all():
        raise RuntimeError("Không hội tụ khi fit RC bị chặn.")
    return result.x


def roll_forward(context, state, predictor):
    terms = thermal_terms(context, state)
    temperatures = state + predictor(terms.reshape(-1, 4)).reshape(state.shape)
    if not np.isfinite(temperatures).all():
        raise ValueError("Dự báo nhiệt không hữu hạn.")
    return temperatures


def score_case(case, predictors, horizons, stride):
    data = load_case(case)
    starts = np.arange(0, STEPS - max(horizons) + 1, stride)
    anchors = thermal_inputs(*data, starts)[0]
    current = {name: anchors.copy() for name in MODELS}
    within = {name: True for name in MODELS}
    rows = []
    for step in range(1, max(horizons) + 1):
        forcing = thermal_inputs(*data, starts + step - 1)
        for name, fn in predictors.items():
            current[name] = roll_forward(forcing, current[name], fn)
            within[name] &= bool(((current[name] >= 200) & (current[name] <= 400)).all())
        if step in horizons:
            truth = thermal_inputs(*data, starts + step)[0]
            for name, estimates in current.items():
                errors = estimates - truth
                rows.append({
                    "scenario": case["scenario"], "model": name, "horizon_steps": step,
                    "mae_k": float(np.abs(errors).mean()), "rmse_k": float(np.sqrt(np.mean(errors**2))),
                    "physically_bounded": within[name], "zone_predictions": int(errors.size),
                })
    return rows


def six_step_gate(rows, gain):
    folds = defaultdict(list)
    for row in rows:
        if row["horizon_steps"] == 6:
            folds[row["fold"]].append(row)
    result = {}
    for fold, values in folds.items():
        scores = {
            model: float(np.mean([x["mae_k"] for x in values if x["model"] == model]))
            for model in MODELS
        }
        candidate_safe = all(x["physically_bounded"] for x in values if x["model"] == "bounded_rc")
        p, ridge, rc = scores["persistence"], scores["ridge"], scores["bounded_rc"]
        checks = {
            "gain_vs_persistence": rc <= p * (1 - gain) and rc < p,
            "gain_vs_ridge": rc <= ridge * (1 - gain) and rc < ridge,
            "physical_range": candidate_safe,
        }
        result[fold] = {"mean_six_step_mae_k": scores, "checks": checks, "pass": all(checks.values())}
    return result


def historical_p6():
    source = ROOT / "experiments/model/dynamics-p6-v1/rollout_metrics.csv"
    summary = defaultdict(lambda: defaultdict(list))
    with source.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if int(row["horizon_steps"]) == 6:
                summary[row["fold"]][row["model"]].append(float(row["mae_k"]))
    return {
        "csv_sha256": hash_file(source),
        "six_step_means": {
            fold: {model: float(np.mean(values)) for model, values in models.items()}
            for fold, models in summary.items()
        },
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--audit", type=Path, default=ROOT / "reports/research_iteration_2/r6_1/dataset_audit.json")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    audit = load_json(args.audit)
    if hash_file(args.config) != audit["model_config_sha256"] or audit["episode_count"] != 30:
        raise ValueError("Dataset audit không khớp cấu hình fit.")
    cases = {case["scenario"]: case for case in audit["episodes"]}
    hgb_config = yaml.safe_load((ROOT / "configs/dynamics-p6-v1.yaml").read_text(encoding="utf-8"))[
        "models"
    ]["hist_gradient_boosting"]
    started = time.perf_counter()
    rows, fitted = [], {}
    with threadpool_limits(limits=1):
        for fold, split in audit["folds"].items():
            if set(split["train"]) & set(split["validation"]) or split["design_rank"] != 4:
                raise ValueError(f"Fold không hợp lệ: {fold}")
            x, y = build_training([cases[k] for k in split["train"]], config["train_stride_steps"])
            coef = fit_bounded(x, y, config["coefficient_lower"], config["coefficient_upper"])
            scale = np.maximum(np.sqrt(np.mean(x.astype(float)**2, axis=0)), 1e-8)
            ridge = Ridge(alpha=2.0, fit_intercept=False).fit(x / scale, y)
            hgb = HistGradientBoostingRegressor(**hgb_config).fit(x, y)
            fitted[fold] = {
                "rc_coefficients": coef.tolist(), "ridge_coefficients": (ridge.coef_ / scale).tolist(),
                "training_rows": len(x), "training_rmse_k": float(np.sqrt(np.mean((x @ coef - y)**2))),
            }
            del x, y
            for key in split["validation"]:
                per_case = score_case(
                    cases[key], {"ridge": lambda values: ridge.predict(values / scale),
                                 "hist_gradient_boosting": hgb.predict,
                                 "bounded_rc": lambda values: values @ coef},
                    config["rollout_horizons_steps"], config["rollout_start_stride_steps"],
                )
                rows.extend({**r, "fold": fold} for r in per_case)
            print(f"Hoàn tất fit và kiểm định {fold}.", flush=True)
    gate = six_step_gate(rows, config["minimum_six_step_gain"])
    if set(gate) != set(audit["folds"]):
        raise ValueError("Thiếu kết quả ở horizon 6.")
    result = {
        "task": "R6.2", "config_sha256": hash_file(args.config), "audit_sha256": hash_file(args.audit),
        "forcing_context": config["rollout_context"], "historical_p6": historical_p6(),
        "fit": fitted, "gate_by_fold": gate,
        "prediction_gate": "PASS" if all(r["pass"] for r in gate.values()) else "STOP",
        "wall_seconds": time.perf_counter() - started,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "rollout_metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.output / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Gate dự báo 6 bước: {result['prediction_gate']}.", flush=True)


if __name__ == "__main__":
    main()
