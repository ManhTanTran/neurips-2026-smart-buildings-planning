"""Train and validate pooled zone-temperature dynamics on grouped holdouts."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import yaml
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = ROOT / "experiments/model/dynamics-p6-v1"
DATA_DIR = RUN_DIR / "transitions"
CONFIG_PATH = ROOT / "configs/dynamics-p6-v1.yaml"
REPORT_DIR = ROOT / "reports/model"
ZONE_TEMP_PATTERN = re.compile(r"^(VAV_\d+)_zone_air_temperature_sensor$")
NUMBER_PATTERN = re.compile(r"(\d+)$")

ZONE_SUFFIXES = (
    "zone_air_temperature_sensor",
    "zone_air_heating_temperature_setpoint_sensor",
    "zone_air_cooling_temperature_setpoint_sensor",
    "supply_air_damper_percentage_command",
    "reheat_valve_percentage_command",
    "supply_air_flowrate_setpoint",
)
AHU_SUFFIXES = (
    "supply_air_temperature_sensor",
    "supply_air_temperature_setpoint",
    "supply_air_flowrate_sensor",
    "supply_air_flowrate_setpoint",
    "supply_air_static_pressure_sensor",
    "supply_air_static_pressure_setpoint",
    "recirculation_percentage_command",
    "supervisor_run_command",
    "cooling_request_count",
    "outside_air_temperature_sensor",
)
HWS_SUFFIXES = (
    "supply_water_temperature_sensor",
    "supply_water_temperature_setpoint",
    "differential_pressure_sensor",
    "differential_pressure_setpoint",
    "heating_request_count",
    "run_status",
)
GLOBAL_FIELDS = (
    "hod_sin_000",
    "hod_cos_000",
    "hod_sin_001",
    "hod_cos_001",
    "dow_sin_000",
    "dow_cos_000",
    "comfort_mode_now",
    "comfort_mode_soon",
    "num_occupants",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def numeric_id(name: str) -> int:
    match = NUMBER_PATTERN.search(name)
    if match is None:
        raise ValueError(f"Không đọc được ID số từ {name!r}")
    return int(match.group(1))


def metric(values: np.ndarray) -> tuple[float, float]:
    values = np.asarray(values, dtype=np.float64).reshape(-1)
    if values.size == 0 or not np.all(np.isfinite(values)):
        raise ValueError("Metric nhận tập rỗng hoặc có NaN/Inf.")
    return float(np.mean(np.abs(values))), float(np.sqrt(np.mean(values**2)))


@dataclass
class Episode:
    key: str
    building: str
    weather: str
    station: str
    obs: np.ndarray
    continuous_action: np.ndarray
    discrete_action: np.ndarray
    feature_names: list[str]
    index: dict[str, int]
    metadata: dict[str, Any]
    zone_ids: list[str]
    zone_temp_indices: list[int]
    zone_temp_std: float
    zone_to_ahu: dict[str, str]
    ahu_ids: list[str]

    @property
    def steps(self) -> int:
        return int(self.continuous_action.shape[0])


def load_episode(item: dict[str, str]) -> Episode:
    building, weather = item["building"], item["weather"]
    key = f"{building}/{weather}"
    path = DATA_DIR / building / f"{weather}.npz"
    meta_path = path.with_suffix(".json")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("scenario") != key or meta.get("policy") != item["policy"]:
        raise ValueError(f"Provenance không khớp ở {key}")
    if meta.get("dataset_sha256") != sha256(path):
        raise ValueError(f"Checksum transition data không khớp ở {key}")
    with np.load(path, allow_pickle=False) as data:
        obs = data["obs"].astype(np.float32, copy=False)
        continuous_action = data["continuous_action"].astype(np.float32, copy=False)
        discrete_action = data["discrete_action"].astype(np.int32, copy=False)
    if obs.shape[0] != continuous_action.shape[0] + 1:
        raise ValueError(f"Observation/action không căn hàng ở {key}")
    names = list(meta["feature_names"])
    if len(names) != obs.shape[1] or not np.all(np.isfinite(obs)):
        raise ValueError(f"Schema observation sai hoặc không hữu hạn ở {key}")
    index = {name: i for i, name in enumerate(names)}
    temp_fields = {
        match.group(1): position
        for position, name in enumerate(names)
        if (match := ZONE_TEMP_PATTERN.fullmatch(name)) is not None
    }
    zone_ids = sorted(temp_fields, key=numeric_id)
    if not zone_ids:
        raise ValueError(f"Không tìm thấy sensor nhiệt độ zone ở {key}")
    zone_temp_indices = [temp_fields[zone] for zone in zone_ids]
    zone_temp_std = float(
        meta["normalization"]["zone_air_temperature_sensor"]["sample_std"]
    )
    assignments = meta["ahu_zone_assignments"]
    zone_to_ahu: dict[str, str] = {}
    for ahu_id, zones in assignments.items():
        for zone in zones:
            vav_id = str(zone).replace("room_", "VAV_")
            zone_to_ahu[vav_id] = ahu_id
    if set(zone_ids) != set(zone_to_ahu):
        raise ValueError(f"Mapping zone–AHU không bao phủ đúng zones tại {key}")
    ahu_ids = sorted(assignments, key=numeric_id)
    return Episode(
        key=key,
        building=building,
        weather=weather,
        station=weather.rsplit("_", 1)[0],
        obs=obs,
        continuous_action=continuous_action,
        discrete_action=discrete_action,
        feature_names=names,
        index=index,
        metadata=meta,
        zone_ids=zone_ids,
        zone_temp_indices=zone_temp_indices,
        zone_temp_std=zone_temp_std,
        zone_to_ahu=zone_to_ahu,
        ahu_ids=ahu_ids,
    )


def _column(values: np.ndarray, column: int | None) -> np.ndarray:
    if column is None:
        return np.zeros(values.shape[0], dtype=np.float32)
    return values[:, column].astype(np.float32, copy=False)


def _find_ahu_obs_index(episode: Episode, ahu_id: str, suffix: str) -> int | None:
    numeric = numeric_id(ahu_id)
    primary_name = f"ahs_ahu_{numeric}_{suffix}"
    if primary_name in episode.index:
        return episode.index[primary_name]
    return episode.index.get(f"ahu_{numeric}_{suffix}")


def feature_schema() -> list[str]:
    names = [f"zone_obs:{suffix}" for suffix in ZONE_SUFFIXES]
    names.extend(f"ahu_obs:{suffix}" for suffix in AHU_SUFFIXES)
    names.extend(f"hws_obs:{suffix}" for suffix in HWS_SUFFIXES)
    names.extend(f"global_obs:{name}" for name in GLOBAL_FIELDS)
    names.extend(
        [
            "ahu_group:mean_zone_temp_normalized",
            "ahu_group:min_zone_temp_normalized",
            "ahu_group:max_zone_temp_normalized",
            "ahu_group:std_zone_temp_normalized",
            "ahu_group:mean_heating_error_normalized",
            "ahu_group:mean_cooling_error_normalized",
            "ahu_group:zone_fraction",
        ]
    )
    names.extend(
        [
            "action:ahu_supply_temp",
            "action:ahu_pressure",
            "action:ahu_recirculation",
            "action:ahu_run",
            "action:zone_damper",
            "action:zone_reheat",
            "action:hws_run",
            "action:hws_water_temp",
            "action:hws_pressure",
        ]
    )
    names.extend(
        [
            "metadata:zone_count_log",
            "metadata:ahu_count_log",
            "metadata:zones_per_ahu_log",
            "metadata:relative_zone_index",
            "metadata:relative_zone_count_within_ahu",
        ]
    )
    return names


def features_for_steps(
    episode: Episode,
    step_indices: np.ndarray,
    obs_override: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """Return zone-major pooled features/targets and per-zone row slices."""
    step_indices = np.asarray(step_indices, dtype=np.int64)
    current_obs = (
        episode.obs[step_indices]
        if obs_override is None
        else np.asarray(obs_override, dtype=np.float32)
    )
    if current_obs.shape[0] != len(step_indices):
        raise ValueError("obs_override không khớp số bước.")
    continuous = episode.continuous_action[step_indices]
    discrete = episode.discrete_action[step_indices]
    rows: list[np.ndarray] = []
    targets: list[np.ndarray] = []
    zone_slices: list[tuple[int, int]] = []
    row_start = 0
    actions = episode.metadata["action_indices"]
    temp_indices = actions["temp_indices"]
    pressure_indices = actions["pressure_indices"]
    recirc_indices = actions["recirculation_indices"]
    water_indices = actions["water_indices"]
    zone_action_indices = actions["zone_action_indices"]
    n_zones = len(episode.zone_ids)
    n_ahus = len(episode.ahu_ids)
    for zone_position, zone_id in enumerate(episode.zone_ids):
        ahu_id = episode.zone_to_ahu[zone_id]
        ahu_position = episode.ahu_ids.index(ahu_id)
        ahu_number = numeric_id(ahu_id)
        zone_num = numeric_id(zone_id)

        zone_columns = [
            episode.index.get(f"{zone_id}_{suffix}") for suffix in ZONE_SUFFIXES
        ]
        ahu_columns = [
            _find_ahu_obs_index(episode, ahu_id, suffix) for suffix in AHU_SUFFIXES
        ]
        hws_columns = [episode.index.get(f"hws_{suffix}") for suffix in HWS_SUFFIXES]
        global_columns = [episode.index.get(name) for name in GLOBAL_FIELDS]

        columns: list[np.ndarray] = [
            *[_column(current_obs, column) for column in zone_columns],
            *[_column(current_obs, column) for column in ahu_columns],
            *[_column(current_obs, column) for column in hws_columns],
            *[_column(current_obs, column) for column in global_columns],
        ]

        served_zone_positions = [
            index
            for index, candidate in enumerate(episode.zone_ids)
            if episode.zone_to_ahu[candidate] == ahu_id
        ]
        served_temp_indices = [episode.zone_temp_indices[i] for i in served_zone_positions]
        group_temp = current_obs[:, served_temp_indices]
        group_heat_cols = [
            episode.index.get(
                f"{episode.zone_ids[i]}_zone_air_heating_temperature_setpoint_sensor"
            )
            for i in served_zone_positions
        ]
        group_cool_cols = [
            episode.index.get(
                f"{episode.zone_ids[i]}_zone_air_cooling_temperature_setpoint_sensor"
            )
            for i in served_zone_positions
        ]
        group_heat = np.column_stack([_column(current_obs, x) for x in group_heat_cols])
        group_cool = np.column_stack([_column(current_obs, x) for x in group_cool_cols])
        group_temp_zone = current_obs[:, episode.zone_temp_indices[zone_position]]
        columns.extend(
            [
                np.mean(group_temp, axis=1),
                np.min(group_temp, axis=1),
                np.max(group_temp, axis=1),
                np.std(group_temp, axis=1),
                np.mean(group_heat - group_temp, axis=1),
                np.mean(group_cool - group_temp, axis=1),
                np.full(len(step_indices), len(served_zone_positions) / max(n_zones, 1)),
            ]
        )

        zone_action = zone_action_indices.get(zone_id, {})
        damper_index = zone_action.get("supply_air_damper_percentage_command")
        reheat_index = zone_action.get("reheat_valve_percentage_command")
        if damper_index is None or reheat_index is None:
            raise ValueError(f"Thiếu action damper/reheat cho {zone_id} trong {episode.key}")
        hws_disc_index = n_ahus
        action_cols: list[np.ndarray] = [
            continuous[:, temp_indices[ahu_position]],
            continuous[:, pressure_indices[ahu_position]],
            continuous[:, recirc_indices[ahu_position]],
            discrete[:, ahu_position].astype(np.float32),
            continuous[:, damper_index],
            continuous[:, reheat_index],
            discrete[:, hws_disc_index].astype(np.float32),
            continuous[:, water_indices[0]],
            continuous[:, pressure_indices[n_ahus]],
        ]
        columns.extend(action_cols)

        zones_per_ahu = len(served_zone_positions)
        static = [
            math.log1p(n_zones),
            math.log1p(n_ahus),
            math.log1p(zones_per_ahu),
            zone_num / max(n_zones, 1),
            (served_zone_positions.index(zone_position) + 1) / max(zones_per_ahu, 1),
        ]
        columns.extend(
            [np.full(len(step_indices), value, dtype=np.float32) for value in static]
        )

        matrix = np.column_stack(columns).astype(np.float32, copy=False)
        if not np.all(np.isfinite(matrix)):
            raise ValueError(f"Feature không hữu hạn tại {episode.key}/{zone_id}")
        rows.append(matrix)
        if obs_override is None:
            next_temp = episode.obs[step_indices + 1, episode.zone_temp_indices[zone_position]]
            target = (next_temp - group_temp_zone) * episode.zone_temp_std
            targets.append(target.astype(np.float32, copy=False))
        row_end = row_start + len(step_indices)
        zone_slices.append((row_start, row_end))
        row_start = row_end

    X = np.concatenate(rows, axis=0)
    y = np.concatenate(targets, axis=0) if targets else np.empty(0, dtype=np.float32)
    return X, y, zone_slices


def scenarios_for_fold(
    scenarios: list[dict[str, str]], fold: dict[str, Any]
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    if "held_out_building" in fold:
        heldout = [x for x in scenarios if x["building"] == fold["held_out_building"]]
    else:
        heldout = [
            x
            for x in scenarios
            if x["weather"].rsplit("_", 1)[0] == fold["held_out_station"]
        ]
    train = [x for x in scenarios if x not in heldout]
    if not heldout or not train or set(map(id, train)) & set(map(id, heldout)):
        raise ValueError(f"Split group không hợp lệ: {fold}")
    return train, heldout


def fit_models(
    train_items: list[dict[str, str]], config: dict[str, Any], fold_id: str
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    stride = int(config["features"]["train_stride_steps"])
    X_parts: list[np.ndarray] = []
    y_parts: list[np.ndarray] = []
    row_counts: list[int] = []
    for item in train_items:
        episode = load_episode(item)
        indices = np.arange(0, episode.steps, stride, dtype=np.int64)
        X_i, y_i, _ = features_for_steps(episode, indices)
        X_parts.append(X_i)
        y_parts.append(y_i)
        row_counts.append(len(y_i))
        print(
            f"  train {episode.key}: {len(y_i):,} zone-transition mẫu, "
            f"{episode.metadata['zone_count']} zone / {len(episode.ahu_ids)} AHU",
            flush=True,
        )
        del episode, X_i, y_i

    X_train = np.concatenate(X_parts, axis=0)
    y_train = np.concatenate(y_parts, axis=0)
    scenario_weight = np.concatenate(
        [
            np.full(count, len(y_train) / (len(row_counts) * count), dtype=np.float32)
            for count in row_counts
        ]
    )
    ridge_scaler = StandardScaler()
    X_scaled = ridge_scaler.fit_transform(X_train)
    ridge = Ridge(alpha=float(config["models"]["ridge_alpha"]))
    ridge.fit(X_scaled, y_train, sample_weight=scenario_weight)
    hgb_config = dict(config["models"]["hist_gradient_boosting"])
    hgb = HistGradientBoostingRegressor(**hgb_config)
    hgb.fit(X_train, y_train, sample_weight=scenario_weight)
    models = {"persistence": None, "ridge": (ridge_scaler, ridge), "hist_gradient_boosting": hgb}

    fitted_dir = RUN_DIR / "fitted"
    fitted_dir.mkdir(parents=True, exist_ok=True)
    model_path = fitted_dir / f"{fold_id}.joblib"
    joblib.dump(
        {
            "fold": fold_id,
            "feature_names": feature_schema(),
            "ridge_scaler": ridge_scaler,
            "ridge": ridge,
            "hist_gradient_boosting": hgb,
            "fit_scenario_keys": [f"{x['building']}/{x['weather']}" for x in train_items],
            "training_row_count": int(len(y_train)),
        },
        model_path,
        compress=3,
    )
    diagnostics = {
        "training_scenario_count": len(train_items),
        "training_zone_transition_rows": int(len(y_train)),
        "training_feature_count": int(X_train.shape[1]),
        "training_feature_mean": X_train.mean(axis=0).astype(float).tolist(),
        "training_feature_std": X_train.std(axis=0).astype(float).tolist(),
        "model_path": str(model_path.relative_to(ROOT)),
        "model_sha256": sha256(model_path),
        "fit_scenario_keys": [f"{x['building']}/{x['weather']}" for x in train_items],
    }
    del X_parts, y_parts, X_train, y_train, X_scaled, scenario_weight
    return models, feature_schema(), diagnostics


def predict_model(model: Any, X: np.ndarray) -> np.ndarray:
    if model is None:
        return np.zeros(X.shape[0], dtype=np.float32)
    if isinstance(model, tuple):
        scaler, estimator = model
        return estimator.predict(scaler.transform(X)).astype(np.float32)
    return model.predict(X).astype(np.float32)


def one_step_scores(
    episode: Episode, models: dict[str, Any], stride: int
) -> tuple[list[dict[str, Any]], dict[str, np.ndarray]]:
    indices = np.arange(0, episode.steps, stride, dtype=np.int64)
    X, y, zone_slices = features_for_steps(episode, indices)
    model_predictions = {name: predict_model(model, X) for name, model in models.items()}
    scenario_rows: list[dict[str, Any]] = []
    zone_rows: list[dict[str, Any]] = []
    predictions_for_rollout: dict[str, np.ndarray] = {}
    for name, prediction in model_predictions.items():
        delta = y - prediction
        mae, rmse = metric(delta)
        scenario_rows.append(
            {
                "scenario": episode.key,
                "building": episode.building,
                "weather_station": episode.station,
                "policy": episode.metadata["policy"],
                "model": name,
                "mae_k": mae,
                "rmse_k": rmse,
                "sample_count": int(len(y)),
            }
        )
        for zone_position, (start, end) in enumerate(zone_slices):
            zone_mae, zone_rmse = metric(y[start:end] - prediction[start:end])
            zone_rows.append(
                {
                    "scenario": episode.key,
                    "weather_station": episode.station,
                    "zone_id": episode.zone_ids[zone_position],
                    "model": name,
                    "mae_k": zone_mae,
                    "rmse_k": zone_rmse,
                    "sample_count": end - start,
                }
            )
        predictions_for_rollout[name] = prediction
    del X, y
    return scenario_rows, {"zones": zone_rows, **predictions_for_rollout}


def rollout_scores(
    episode: Episode,
    models: dict[str, Any],
    horizons: list[int],
    start_stride: int,
) -> list[dict[str, Any]]:
    maximum = max(horizons)
    starts = np.arange(0, max(0, episode.steps - maximum), start_stride, dtype=np.int64)
    if not len(starts):
        starts = np.asarray([0], dtype=np.int64)
    error_accumulator: dict[tuple[str, int], list[np.ndarray]] = {
        (name, horizon): [] for name in models for horizon in horizons
    }
    temp_indices = np.asarray(episode.zone_temp_indices, dtype=np.int64)
    std = episode.zone_temp_std
    for start in starts:
        current_norm = {
            name: episode.obs[start, temp_indices].astype(np.float32, copy=True)
            for name in models
        }
        for offset in range(maximum):
            step = int(start + offset)
            truth_context = episode.obs[step]
            for name, model in models.items():
                context = truth_context.copy()
                context[temp_indices] = current_norm[name]
                X, _, _ = features_for_steps(
                    episode,
                    np.asarray([step]),
                    obs_override=context.reshape(1, -1),
                )
                delta = predict_model(model, X)
                current_norm[name] = current_norm[name] + delta / std
                horizon = offset + 1
                if horizon in horizons:
                    actual_norm = episode.obs[step + 1, temp_indices]
                    error_k = (current_norm[name] - actual_norm) * std
                    error_accumulator[(name, horizon)].append(error_k.astype(np.float32))
                del X

    rows: list[dict[str, Any]] = []
    for (name, horizon), errors in error_accumulator.items():
        if not errors:
            continue
        values = np.concatenate(errors)
        mae, rmse = metric(values)
        rows.append(
            {
                "scenario": episode.key,
                "building": episode.building,
                "weather_station": episode.station,
                "policy": episode.metadata["policy"],
                "model": name,
                "horizon_steps": horizon,
                "horizon_minutes": horizon * 5,
                "mae_k": mae,
                "rmse_k": rmse,
                "rollout_window_count": int(len(starts)),
                "zone_prediction_count": int(len(values)),
                "future_action_and_exogenous_context_replayed": True,
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if fields:
            writer.writeheader()
            writer.writerows(rows)


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    manifest_path = RUN_DIR / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") != "complete" or manifest.get("completed_episode_count") != 30:
        raise RuntimeError("Cần đủ 30 episode transition đã hoàn tất trước khi train.")
    manifest_hash = sha256(manifest_path)
    all_scenarios = manifest["scenarios"]
    one_step_rows: list[dict[str, Any]] = []
    zone_rows: list[dict[str, Any]] = []
    rollout_rows: list[dict[str, Any]] = []
    fold_diagnostics: dict[str, Any] = {}
    started = time.perf_counter()

    for fold in config["validation"]["grouped_folds"]:
        fold_id = fold["id"]
        train_items, heldout_items = scenarios_for_fold(all_scenarios, fold)
        train_keys = {f"{x['building']}/{x['weather']}" for x in train_items}
        heldout_keys = {f"{x['building']}/{x['weather']}" for x in heldout_items}
        if train_keys & heldout_keys:
            raise ValueError(f"Rò rỉ scenario giữa train/test ở {fold_id}")
        print(
            f"Huấn luyện fold {fold_id}: {len(train_items)} train, "
            f"{len(heldout_items)} held-out; Ridge + HistGradientBoosting.",
            flush=True,
        )
        models, feature_names, diagnostics = fit_models(train_items, config, fold_id)
        fold_rows: list[dict[str, Any]] = []
        for item in heldout_items:
            episode = load_episode(item)
            scenario_rows, extra = one_step_scores(
                episode,
                models,
                stride=int(config["features"]["one_step_eval_stride_steps"]),
            )
            for row in scenario_rows:
                row["fold"] = fold_id
            one_step_rows.extend(scenario_rows)
            zone_rows.extend(extra["zones"])
            rollout = rollout_scores(
                episode,
                models,
                list(config["rollout"]["horizons_steps"]),
                start_stride=int(config["features"]["rollout_start_stride_steps"]),
            )
            for row in rollout:
                row["fold"] = fold_id
            rollout_rows.extend(rollout)
            fold_rows.extend(scenario_rows)
            print(
                f"  held-out {episode.key}: one-step HistGradientBoosting "
                f"MAE={next(x['mae_k'] for x in scenario_rows if x['model']=='hist_gradient_boosting'):.4f} K; "
                f"rollout up to 120 min done.",
                flush=True,
            )
            del episode
        diagnostics.update(
            {
                "fold": fold_id,
                "held_out_scenario_count": len(heldout_items),
                "held_out_scenario_keys": sorted(heldout_keys),
                "fit_heldout_disjoint": not (train_keys & heldout_keys),
                "feature_names": feature_names,
            }
        )
        fold_diagnostics[fold_id] = diagnostics
        print(f"Xong fold {fold_id}.", flush=True)

    one_step_path = RUN_DIR / "one_step_metrics.csv"
    zone_path = RUN_DIR / "per_zone_metrics.csv"
    rollout_path = RUN_DIR / "rollout_metrics.csv"
    write_csv(one_step_path, one_step_rows)
    write_csv(zone_path, zone_rows)
    write_csv(rollout_path, rollout_rows)

    fold_summary: dict[str, Any] = {}
    gate_pass = True
    for fold in config["validation"]["grouped_folds"]:
        fold_id = fold["id"]
        one_rows = [row for row in one_step_rows if row["fold"] == fold_id]
        roll_rows = [row for row in rollout_rows if row["fold"] == fold_id]
        one_means = {
            name: float(
                np.mean(
                    [row["mae_k"] for row in one_rows if row["model"] == name]
                )
            )
            for name in ("persistence", "ridge", "hist_gradient_boosting")
        }
        six_means = {
            name: float(
                np.mean(
                    [
                        row["mae_k"]
                        for row in roll_rows
                        if row["model"] == name and row["horizon_steps"] == 6
                    ]
                )
            )
            for name in ("persistence", "ridge", "hist_gradient_boosting")
        }
        one_step_pass = one_means["hist_gradient_boosting"] < min(
            one_means["persistence"], one_means["ridge"]
        )
        rollout_pass = six_means["hist_gradient_boosting"] < min(
            six_means["persistence"], six_means["ridge"]
        )
        fold_pass = one_step_pass and rollout_pass
        gate_pass = gate_pass and fold_pass
        fold_summary[fold_id] = {
            "one_step_mae_k_equal_scenario_weight": one_means,
            "six_step_rollout_mae_k_equal_scenario_weight": six_means,
            "one_step_beats_persistence_and_ridge": one_step_pass,
            "six_step_rollout_beats_persistence_and_ridge": rollout_pass,
            "gate_pass": fold_pass,
        }

    summary = {
        "schema_version": 1,
        "run_id": "dynamics-p6-v1",
        "completed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "trainer_sha256": sha256(Path(__file__).resolve()),
        "dataset_manifest_sha256": manifest_hash,
        "protocol_sha256": sha256(CONFIG_PATH),
        "folds": fold_diagnostics,
        "fold_metrics": fold_summary,
        "acceptance_gate_pass": gate_pass,
        "p7_mpc_decision": "eligible_for_spike" if gate_pass else "stop_mpc_no_heldout_dynamics_gate",
        "metrics_files": {
            "one_step": str(one_step_path.relative_to(ROOT)),
            "per_zone": str(zone_path.relative_to(ROOT)),
            "rollout": str(rollout_path.relative_to(ROOT)),
        },
        "training_wall_seconds": round(time.perf_counter() - started, 3),
        "metric_definition": "MAE/RMSE in Kelvin of next-step zone temperature change; rollout compares absolute zone temperature to simulator truth.",
        "rollout_limitations": "At each rollout step, replay future observed actions, weather, schedule, and non-zone temperature sensors; only zone temperatures are recursively predicted. This is an action/exogenous replay diagnostic, not closed-loop policy rollout.",
    }
    summary_path = RUN_DIR / "validation_metrics.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"P6 gate: {'PASS' if gate_pass else 'FAIL'}.", flush=True)
    for fold, values in fold_summary.items():
        print(f"  {fold}: {values}", flush=True)
    print(f"Lưu metrics: {summary_path.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
