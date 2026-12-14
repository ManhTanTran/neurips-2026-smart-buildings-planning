"""Kiểm inventory P6 và khóa nhóm kiểm định theo từng episode cho R6."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs/research_iteration_2/r6-dynamics-v1.yaml"
PIN = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
STEPS = 8640
DAMPER = "supply_air_damper_percentage_command"
REHEAT = "reheat_valve_percentage_command"


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def split_folds(episodes, fold_specs):
    result = {}
    for spec in fold_specs:
        key, field = ("held_out_building", "building") if "held_out_building" in spec else ("held_out_station", "station")
        group = spec[key]
        train = sorted(row["scenario"] for row in episodes if row[field] != group)
        test = sorted(row["scenario"] for row in episodes if row[field] == group)
        if not train or not test or len(set(train + test)) != len(episodes):
            raise ValueError(f"Fold {spec['id']} thiếu nhóm hoặc lặp episode.")
        result[spec["id"]] = {"field": field, "held_out": group, "train": train, "validation": test}
    return result


def check_arrays(data, meta):
    obs, continuous, discrete = (data[key] for key in ("obs", "continuous_action", "discrete_action"))
    if obs.shape != tuple(meta["observation_shape"]) or obs.shape[0] != STEPS + 1:
        raise ValueError("Obs sai shape hoặc không có cả T[t] và T[t+1].")
    if continuous.shape != tuple(meta["continuous_action_shape"]) or continuous.shape[0] != STEPS:
        raise ValueError("Continuous action sai shape.")
    if discrete.shape != tuple(meta["discrete_action_shape"]) or discrete.shape[0] != STEPS:
        raise ValueError("Discrete action sai shape.")
    if not np.isfinite(obs).all() or not np.isfinite(continuous).all():
        raise ValueError("Có obs hoặc action không hữu hạn.")
    if np.any(np.abs(continuous) > 1.000001) or not np.isin(discrete, [0, 1]).all():
        raise ValueError("Action ngoài miền chuẩn hóa.")
    return obs, continuous, discrete


def thermal_inputs(obs, continuous, discrete, meta, indices, step_indices):
    """Chỉ lấy sensor/action tại t. Target t+1 được tạo ở hàm fit."""
    selected = obs[step_indices]
    act = continuous[step_indices]
    switches = discrete[step_indices]
    names = meta["action_indices"]["zone_action_indices"]
    zones = sorted(names)
    zone_column = {zone: i for i, zone in enumerate(zones)}
    normalization = meta["normalization"]["zone_air_temperature_sensor"]
    zone_t = selected[:, [indices[f"{vav}_zone_air_temperature_sensor"] for vav in zones]]
    zone_t = zone_t * normalization["sample_std"] + normalization["sample_mean"]
    if not ((zone_t >= 200) & (zone_t <= 400)).all():
        raise ValueError("Nhiệt độ zone đã giải chuẩn nằm ngoài miền Kelvin.")
    water = selected[:, indices["hws_supply_water_temperature_sensor"]]
    if not ((water >= 200) & (water <= 400)).all():
        raise ValueError("Sensor nước nóng phải ở Kelvin.")
    outside = np.empty_like(zone_t, dtype=np.float64)
    supply = np.empty_like(outside)
    airflow = np.zeros_like(outside)
    reheat = np.zeros_like(outside)
    vav_covered = set()
    assignments = meta["ahu_zone_assignments"]
    for position, ahu in enumerate(sorted(assignments, key=lambda name: int(name.rsplit("_", 1)[1]))):
        peers = [room.replace("room_", "VAV_") for room in assignments[ahu]]
        if len(set(peers)) != len(peers) or vav_covered.intersection(peers):
            raise ValueError("Trùng VAV trong mapping AHU.")
        vav_covered.update(peers)
        columns = [zone_column[zone] for zone in peers]
        prefix = f"ahs_{ahu}_"
        outdoor = selected[:, indices[prefix + "outside_air_temperature_sensor"]]
        sat = selected[:, indices[prefix + "supply_air_temperature_sensor"]]
        flow = selected[:, indices[prefix + "supply_air_flowrate_sensor"]]
        if not ((outdoor > 150) & (outdoor < 400) & (sat >= 200) & (sat <= 400) & (flow >= 0)).all():
            raise ValueError(f"Sensor AHU sai miền vật lý: {ahu}.")
        capacities = selected[:, [indices[f"{zone}_supply_air_flowrate_setpoint"] for zone in peers]]
        if np.any(capacities <= 0):
            raise ValueError(f"Proxy công suất gió không dương: {ahu}.")
        openings = (act[:, [names[zone][DAMPER] for zone in peers]] + 1) * .5
        share = (np.maximum(openings, 0) * capacities).astype(float)
        total = share.sum(axis=1, keepdims=True)
        share = np.divide(share, total, out=np.zeros_like(share), where=total > 1e-10)
        supplied = switches[:, position] * flow
        valves = (act[:, [names[zone][REHEAT] for zone in peers]] + 1) * .5
        outside[:, columns] = outdoor[:, None]
        supply[:, columns] = sat[:, None]
        airflow[:, columns] = share * supplied[:, None]
        reheat[:, columns] = np.maximum(valves, 0) * switches[:, -1:] * (supplied[:, None] > 0)
    if vav_covered != set(zones):
        raise ValueError("Mapping AHU không bao phủ tất cả zone.")
    return zone_t.astype(float), outside, supply, airflow, water.astype(float), reheat


def thermal_terms(inputs, zone_temperature=None):
    initial, outside, supply, flow, water, valve = inputs
    zone = initial if zone_temperature is None else zone_temperature
    return np.stack((
        outside - zone,
        np.minimum(flow, 4.0) * (supply - zone) / 4,
        np.minimum(flow, 4.0) * valve * np.maximum(water[:, None] - zone, 0) / 4,
        np.ones_like(zone),
    ), axis=-1)


def audit(manifest_path):
    manifest = load_json(manifest_path)
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    recorded_manifest = manifest_path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]
    if hash_file(manifest_path) != recorded_manifest or manifest["starter_kit_commit"] != PIN:
        raise ValueError("Manifest P6 hoặc commit không khớp.")
    if manifest["status"] != "complete" or len(manifest["scenarios"]) != 30:
        raise ValueError("Manifest P6 phải chứa đủ 30 episode.")
    summaries = []
    for row in manifest["scenarios"]:
        building, weather = row["building"], row["weather"]
        data_path = manifest_path.parent / "transitions" / building / f"{weather}.npz"
        meta_path = data_path.with_suffix(".json")
        meta = load_json(meta_path)
        scenario = f"{building}/{weather}"
        if meta["scenario"] != scenario or meta["policy"] != row["policy"] or meta["starter_kit_commit"] != PIN:
            raise ValueError(f"Provenance không khớp: {scenario}")
        digest = hash_file(data_path)
        if digest != meta["dataset_sha256"]:
            raise ValueError(f"Transition bị thay đổi: {scenario}")
        with np.load(data_path, allow_pickle=False) as data:
            obs, continuous, discrete = check_arrays(data, meta)
            locations = {name: i for i, name in enumerate(meta["feature_names"])}
            if len(locations) != obs.shape[1]:
                raise ValueError(f"Schema có trường trùng: {scenario}")
            step_indices = np.arange(0, STEPS, config["train_stride_steps"])
            features = thermal_terms(thermal_inputs(obs, continuous, discrete, meta, locations, step_indices))
            flat = features.reshape(-1, features.shape[-1])
            summaries.append({
                "scenario": scenario, "building": building, "station": weather.rsplit("_", 1)[0],
                "policy": row["policy"], "steps": STEPS, "paths": [str(data_path), str(meta_path)],
                "dataset_sha256": digest, "metadata_sha256": hash_file(meta_path),
                "design_gram": (flat.T @ flat).tolist(), "design_rows": flat.shape[0],
                "sampled_supply_heating_terms": int(np.count_nonzero(flat[:, 1] > 0)),
                "sampled_supply_cooling_terms": int(np.count_nonzero(flat[:, 1] < 0)),
                "sampled_reheat_terms": int(np.count_nonzero(flat[:, 2] > 0)),
            })
    folds = split_folds(summaries, config["folds"])
    for fold in folds.values():
        train = [row for row in summaries if row["scenario"] in fold["train"]]
        gram = np.sum([row["design_gram"] for row in train], axis=0)
        scale = np.sqrt(np.diag(gram))
        normalized = gram / np.maximum(np.outer(scale, scale), 1e-12)
        fold["design_rank"] = int(np.linalg.matrix_rank(normalized))
        fold["design_condition"] = float(np.linalg.cond(normalized)) if fold["design_rank"] == 4 else None
    return {
        "manifest_sha256": recorded_manifest, "model_config_sha256": hash_file(CONFIG),
        "episode_count": len(summaries), "policy_counts": dict(Counter(row["policy"] for row in summaries)),
        "episodes": summaries, "folds": folds,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "experiments/model/dynamics-p6-v1/manifest.json")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = audit(args.manifest.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Đã kiểm {report['episode_count']} episode P6 và khóa {len(report['folds'])} fold R6.")


if __name__ == "__main__":
    main()
