"""Đo dự báo một bước của Hot Loop gốc trên các quỹ đạo do chính nó điều khiển."""

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
SCENARIOS = STARTER / "smart_buildings/training_scenarios"
CACHE = ROOT / "experiments/model/hot-loop-wall-pilot"
NOTEBOOK = ROOT / "Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb"
POLICY_SHA = "eb3530ffb88603428689bb2b78b0c87bb0d83f63f2aefe317d4bda1473eaead2"
BUILDINGS = (1, 2, 4, 5, 7, 8)
CLIMATES = ("phoenix", "fairbanks")
STEPS = 288


def scenarios():
    for number in BUILDINGS:
        for climate in CLIMATES:
            (scenario,) = (SCENARIOS / f"building_train_{number}").glob(f"{climate}_*")
            yield scenario


def wall_lengths(metadata, zone_ids):
    from smart_buildings.smart_control.simulator import building_utils

    floor, _ = building_utils.guarantee_air_padding_in_frame(metadata["floor_plan"])
    zone_map, _ = building_utils.guarantee_air_padding_in_frame(metadata["zone_map"])
    labels = building_utils.process_and_run_connected_components(zone_map)
    ids = np.array([int(re.search(r"(\d+)$", name).group()) for name in zone_ids])
    if set(ids) != set(np.unique(labels[labels > 0])) or len(set(ids)) != len(ids):
        raise ValueError("Nhãn phòng trên bản đồ không khớp với cảm biến.")
    counts = np.zeros((ids.max()+1, ids.max()+1), dtype=np.int64)
    # Cả sáu bản đồ dùng tường dày một ô. Cửa mở và góc chéo không được tính.
    for rooms, cells in ((labels, floor), (labels.T, floor.T)):
        left, right = rooms[:, :-2], rooms[:, 2:]
        valid = (cells[:, 1:-1] == 1) & (left > 0) & (right > 0) & (left != right)
        np.add.at(counts, (left[valid], right[valid]), 1)
    adjacency = (counts + counts.T)[np.ix_(ids, ids)]
    if not np.all(adjacency.sum(axis=1) > 0):
        raise ValueError("Có phòng chưa xác minh được quan hệ chung tường.")
    return adjacency


def instrumented_policy():
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    source = "".join(cells[2]["source"])
    if hashlib.sha256(source.encode()).hexdigest() != POLICY_SHA:
        raise ValueError("Mã Hot Loop khác phiên bản đã kiểm tra.")
    definitions = {}
    exec(compile(source, str(NOTEBOOK), "exec"), definitions)

    class ForecastProbe(definitions["SaturatedHotLoopPolicy"]):
        def _band(self, obs, temperature):
            # Thời điểm notebook vừa bù trễ một bước, trước khi chọn action mới.
            self.forecast = temperature.copy()
            return super()._band(obs, temperature)

    return ForecastProbe


def collect(scenario):
    from smart_buildings import evaluate

    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    env = evaluate.load_hybrid_environment(scenario / "config.gin")
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.
    meta = evaluate.create_building_meta_data(env, scenario)
    spec = env.action_spec()
    policy = instrumented_policy()(meta, spec)
    assert int(policy.parameters["observation_delay"]) == 1
    walls = wall_lengths(meta, policy.zone_ids)
    obs, _ = env.reset()
    origins, forecasts, targets = [], [], []
    for step in range(STEPS):
        prior = policy._zone_temperatures(obs).copy()
        prior_time = env.building.current_timestamp
        policy.forecast = None
        action = evaluate.validate_action(policy.get_action(obs), spec)
        pred = policy.forecast
        obs, _, terminated, truncated, _ = env.step(action)
        elapsed = (env.building.current_timestamp - prior_time).total_seconds()
        if elapsed != 300 or pred is None or terminated or truncated:
            raise ValueError(f"Bước {step}: sai độ trễ hoặc kết thúc sớm.")
        if not np.isfinite(obs[policy.zone_obs]).all():
            raise ValueError("Cảm biến không hữu hạn.")
        target = policy._zone_temperatures(obs).copy()
        origins.append(prior)
        forecasts.append(pred)
        targets.append(target)
    arrays = [np.stack(rows) for rows in (origins, forecasts, targets)]
    if not np.isfinite(arrays).all() or not np.array_equal(arrays[0][1:], arrays[2][:-1]):
        raise ValueError("Sai căn chỉnh chuỗi nhiệt độ.")
    CACHE.mkdir(parents=True, exist_ok=True)
    output = CACHE / f"{scenario.parent.name}-{scenario.name}.npz"
    temporary = output.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, origin=arrays[0], forecast=arrays[1], target=arrays[2],
                        walls=walls, zone_ids=policy.zone_ids, policy_sha=POLICY_SHA)
    temporary.replace(output)
    print(f"Đã đo {scenario.parent.name}/{scenario.name}: {len(origins)} bước, "
          f"{policy.n_zones} phòng.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(STARTER))
    if args.scenario:
        collect(args.scenario.resolve())
    else:
        for case in scenarios():
            output = CACHE / f"{case.parent.name}-{case.name}.npz"
            if output.exists():
                with np.load(output, allow_pickle=False) as data:
                    if str(data["policy_sha"]) == POLICY_SHA and len(data["target"]) == STEPS:
                        continue
            subprocess.run([sys.executable, "-X", "utf8", __file__, "--scenario", str(case)], check=True)

