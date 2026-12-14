"""So sánh ghép cặp Hot Loop gốc và phần bù gió hồi trên simulator."""

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

from hot_loop_flow_return import FlowWeightedReturn

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
NOTEBOOK = ROOT / "Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb"
SOURCE = Path(__file__).with_name("hot_loop_flow_return.py")
BASE_SHA = "eb3530ffb88603428689bb2b78b0c87bb0d83f63f2aefe317d4bda1473eaead2"
RUN_DIR = ROOT / "experiments/controllers/hot-loop-flow-return"
REPORT_DIR = ROOT / "reports/controllers/hot_loop_flow_return"
SCREEN = ("building_train_8/phoenix_4", "building_train_1/fairbanks_1",
          "building_train_4/denver_2", "building_train_8/singapore_7")
CONFIRM = ("building_train_7/atlanta_8",)
WEIGHTS = np.array((.6, .2, .2))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_hot_loop():
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    source = "".join(cells[2]["source"])
    if digest(source.encode()) != BASE_SHA:
        raise ValueError("Sai phiên bản Hot Loop gốc.")
    definitions = {}
    exec(compile(source, str(NOTEBOOK), "exec"), definitions)
    return definitions["SaturatedHotLoopPolicy"]


def policy_classes():
    base = load_hot_loop()

    class Candidate(FlowWeightedReturn, base):
        pass

    return base, Candidate


def output_path(case, variant, steps):
    return RUN_DIR / case / f"{variant}-{steps}.json"


def simulate_case(case, variant, steps, base, candidate, neutralize):
    from smart_buildings import evaluate

    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    directory = STARTER / "smart_buildings/training_scenarios" / case
    config = directory / "config.gin"
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.0
    spec = env.action_spec()
    meta = evaluate.create_building_meta_data(env, directory)
    policy = (base if variant == "base" else candidate)(meta, spec)
    if variant == "base":
        zero = candidate(meta, spec)
        neutralize(zero)
    obs, _ = env.reset()
    initial = digest(np.asarray(obs).tobytes())
    occupancy = hashlib.sha256()
    total_reward = 0.0
    components = np.zeros(3)
    action_log = hashlib.sha256()
    start_time = env.building.current_timestamp
    for step in range(steps):
        action = evaluate.validate_action(policy.get_action(obs), spec)
        if variant == "base" and step < 72:
            zero_action = evaluate.validate_action(zero.get_action(obs), spec)
            if any(not np.array_equal(val, zero_action[key]) for key, val in action.items()):
                raise ValueError(f"Bản hiệu chỉnh bằng 0 không tái tạo action ở bước {step}.")
        for key, val in action.items():
            if not (np.isfinite(val).all() and (val >= spec[key].low).all()
                    and (val <= spec[key].high).all()):
                raise ValueError(f"Action không hợp lệ ở bước {step}.")
            action_log.update(val.tobytes())
        obs, reward, terminal, truncated, _ = env.step(action)
        _, record = env.get_reward_info_and_response()
        parts = WEIGHTS * [-record.normalized_productivity_regret, record.normalized_energy_cost,
                           record.normalized_carbon_emission]
        if not np.isclose(parts.sum(), -float(reward), atol=1e-8, rtol=1e-6):
            raise ValueError(f"Không tái lập reward chính thức ở bước {step}.")
        if (terminal or truncated) and step + 1 != steps:
            raise ValueError("Episode kết thúc trước horizon.")
        total_reward += float(reward)
        components += parts
        occupancy.update(np.float64(record.total_occupancy).tobytes())
    if (env.building.current_timestamp-start_time).total_seconds() != 300 * steps:
        raise ValueError("Horizon mô phỏng không khớp.")
    return dict(case=case, variant=variant, steps=steps, score=abs(total_reward/steps),
                comfort=components[0]/steps, energy=components[1]/steps, carbon=components[2]/steps,
                total_reward=total_reward, occupancy_sha=occupancy.hexdigest(), initial_sha=initial,
                action_sha=action_log.hexdigest(), base_sha=BASE_SHA,
                config_sha=digest(config.read_bytes())), policy


def run_case(case, variant, steps):
    base, candidate = policy_classes()
    result, _ = simulate_case(case, variant, steps, base, candidate,
                              lambda policy: setattr(policy, "return_limit_k", 0))
    result["candidate_sha"] = digest(SOURCE.read_bytes())
    path = output_path(case, variant, steps)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tmp.replace(path)
    print(f"Đã chạy {case} ({variant}): {steps} bước, điểm {result['score']:.8f}.", flush=True)


def paired(cases, steps, stage):
    rows = []
    for case in cases:
        pair = []
        for variant in ("base", "flow"):
            out = output_path(case, variant, steps)
            if not out.exists():
                subprocess.run([sys.executable, "-X", "utf8", __file__, "--case", case,
                                "--variant", variant, "--steps", str(steps)], check=True)
            record = json.loads(out.read_text(encoding="utf-8"))
            if (record["case"], record["variant"], record["steps"], record["base_sha"], record["candidate_sha"]) != (
                    case, variant, steps, BASE_SHA, digest(SOURCE.read_bytes())):
                raise ValueError("Kết quả cache khác cấu hình hiện tại.")
            pair.append(record)
        base, flow = pair
        if any(base[k] != flow[k] for k in ("occupancy_sha", "initial_sha", "config_sha")):
            raise ValueError("Hai lượt không có cùng điều kiện đầu vào.")
        row = dict(case=case, steps=steps, actions_differ=base["action_sha"]!=flow["action_sha"])
        for key in ("score", "comfort", "energy", "carbon"):
            row[f"base_{key}"] = base[key]
            row[f"flow_{key}"] = flow[key]
            row[f"delta_{key}"] = flow[key]-base[key]
        rows.append(row)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    with (REPORT_DIR / f"{stage}.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--case")
    args.add_argument("--variant", choices=("base","flow"))
    args.add_argument("--steps", type=int)
    options = args.parse_args()
    sys.path.insert(0, str(STARTER))
    if options.case:
        run_case(options.case, options.variant, options.steps)
    else:
        rows = paired(SCREEN, 576, "pilot_48h")
        passes = sum(row["delta_score"] < 0 for row in rows) >= 3 and sum(row["delta_score"] for row in rows) < 0
        print(f"Thử nghiệm 48 giờ: {'đạt' if passes else 'dừng'} theo tiêu chí đã chọn.", flush=True)
        if passes:
            paired(CONFIRM, 8640, "confirmation_30d")

