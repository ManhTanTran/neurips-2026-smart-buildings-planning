"""Chấm Smooth giữ bồn 2 giờ đủ 30 ngày và đo chi phí nạp bù cuối lượt."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys
from types import MethodType

import numpy as np

from .ablate_cold_tank import FINAL_TARGET_K, TANK_TOLERANCE_K, TOP_UP_STEPS, boiler
from .base_policy import HOT_LOOP_SHA256, ROOT, STARTER, SaturatedHotLoopPolicy, SmoothRefinedRecoveryPolicy
from .benchmark_p0 import COMPONENTS, STEPS, sha256, write_json


SCENARIOS = ROOT / "experiments/research-iteration-2/scenario-preflight-v1/scenarios"
CASES = ("building_0613/denver_1", "building_0633/fairbanks_6", "building_0615/phoenix_7")
OUTPUT = ROOT / "experiments/occupancy/smooth-two-hour-30d"
REPORT = ROOT / "reports/occupancy/smooth_two_hour_30d"
OCC_SEED = 41031
STEPS_PER_DAY = 288
SCORER_RESOLUTION = 0.00001
COLUMNS = (*COMPONENTS, "loss", "gas_kwh", "gas_usd")


class SmoothTwoHourPolicy(SmoothRefinedRecoveryPolicy):
    HOLD_STEPS = 24
    COAST_AFTER_EXPIRY = False


POLICIES = {"hot_loop": SaturatedHotLoopPolicy, "smooth_two_hour": SmoothTwoHourPolicy}


def receipt_path(case, variant):
    return OUTPUT / case / f"{variant}.json"


def provenance(case, variant):
    path = SCENARIOS / case
    station = path.name.rsplit("_", 1)[0]
    return {
        "case": case, "variant": variant, "occupancy_seed": OCC_SEED,
        "starter_commit": subprocess.check_output(
            ["git", "-C", str(STARTER), "rev-parse", "HEAD"], text=True).strip(),
        "policy_sha": HOT_LOOP_SHA256, "runner_sha": sha256(Path(__file__).read_bytes()),
        "scenario_sha": {p.name: sha256(p.read_bytes()) for p in sorted(path.iterdir()) if p.is_file()},
        "weather_sha": sha256((STARTER / f"smart_buildings/weather/csv/{station}.csv").read_bytes()),
    }


def evaluate_episode(case, variant):
    sys.path.insert(0, str(STARTER))
    from smart_buildings import evaluate

    audit = provenance(case, variant)
    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    scenario = SCENARIOS / case
    env = evaluate.load_hybrid_environment(scenario / "config.gin")
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.0
    if env._num_timesteps_in_episode != STEPS or not boiler(env).energy_balance:
        raise ValueError(f"{case} cần cấu hình 30 ngày và bồn cân bằng nhiệt.")
    env._num_timesteps_in_episode += TOP_UP_STEPS
    env.building._occupancy._random_state.seed(OCC_SEED)
    obs, _ = env.reset()
    policy = POLICIES[variant](evaluate.create_building_meta_data(env, scenario), env.action_spec())
    initial = sha256(obs.tobytes() + env.building.simulator.building.temp.tobytes())
    start = env.building.current_timestamp
    initial_tank = boiler(env).supply_water_temperature_sensor
    occupancy, tail_occupancy, actions = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    totals = np.zeros(len(COLUMNS))
    daily, day = [], np.zeros(len(COLUMNS))
    get_reward = env.get_reward_info_and_response

    def record_reward():
        # Giữ nguyên lần tính reward bên trong step(), dùng lại dữ liệu đo đó.
        nonlocal last_reward
        last_reward = get_reward()
        return last_reward

    last_reward = None
    env.get_reward_info_and_response = record_reward
    for step in range(STEPS + TOP_UP_STEPS):
        if step == STEPS:
            before_top_up = boiler(env).supply_water_temperature_sensor
            course = dict(zip(COLUMNS, totals.tolist()))
            totals.fill(0)
            # Cả hai nhánh dùng Smooth cho lệnh phòng và cùng yêu cầu bồn.
            policy.__class__ = SmoothRefinedRecoveryPolicy
            policy._water_target = MethodType(lambda _: FINAL_TARGET_K, policy)
        action = evaluate.validate_action(policy.get_action(obs), policy.action_spec)
        for array in action.values():
            actions.update(array.tobytes())
        last_reward = None
        obs, reward, done, truncated, _ = env.step(action)
        if done or truncated or not np.isfinite(reward) or last_reward is None:
            raise ValueError(f"{case} {variant} có bước lỗi hoặc kết thúc sớm tại {step + 1}.")
        info, response = last_reward
        parts = (-0.6 * response.normalized_productivity_regret,
                 0.2 * response.normalized_energy_cost, 0.2 * response.normalized_carbon_emission)
        if not np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6):
            raise ValueError(f"Ba thành phần không khớp reward ở bước {step + 1}.")
        gas = sum(b.natural_gas_heating_energy_rate for b in info.boiler_reward_infos.values())
        measured = np.array((*parts, -reward, gas / 12000.0, response.natural_gas_energy_cost))
        if not np.isfinite(measured).all():
            raise ValueError("Thành phần reward hoặc số đo gas không hữu hạn.")
        totals += measured
        if step < STEPS:
            occupancy.update(np.float64(response.total_occupancy).tobytes())
            day += measured
            if (step + 1) % STEPS_PER_DAY == 0:
                daily.append(dict(zip(COLUMNS, day.tolist())))
                day.fill(0)
                if len(daily) % 3 == 0:
                    print(f"{case} {variant} đã chạy {len(daily)}/30 ngày.", flush=True)
        else:
            tail_occupancy.update(np.float64(response.total_occupancy).tobytes())
    elapsed = (env.building.current_timestamp - start).total_seconds()
    final_tank = boiler(env).supply_water_temperature_sensor
    if len(daily) != 30 or elapsed != 300 * (STEPS + TOP_UP_STEPS):
        raise ValueError("Số ngày hoặc thời gian mô phỏng không khớp.")
    if abs(final_tank - FINAL_TARGET_K) > TANK_TOLERANCE_K:
        raise ValueError(f"{case} {variant} chưa nạp đủ bồn, mới đạt {final_tank:.3f} K.")
    result = dict(audit, start_timestamp=str(start), initial_sha=initial,
                  initial_tank_k=initial_tank, before_top_up_k=before_top_up, final_tank_k=final_tank,
                  steps=STEPS, top_up_steps=TOP_UP_STEPS, occupancy_sha=occupancy.hexdigest(),
                  top_up_occupancy_sha=tail_occupancy.hexdigest(), action_sha=actions.hexdigest(),
                  course=course, top_up=dict(zip(COLUMNS, totals.tolist())), daily=daily)
    write_json(receipt_path(case, variant), result)
    print(f"{case} {variant} xong 30 ngày, điểm {course['loss'] / STEPS:.8f}, "
          f"bồn cuối {final_tank:.3f} K.", flush=True)


def read_receipt(case, variant):
    data = json.loads(receipt_path(case, variant).read_text(encoding="utf-8"))
    if any(data.get(key) != value for key, value in provenance(case, variant).items()):
        raise ValueError(f"Kết quả đã lưu không khớp mã hoặc dữ liệu của {case} {variant}.")
    if (data["steps"], data["top_up_steps"]) != (STEPS, TOP_UP_STEPS):
        raise ValueError(f"Kết quả đã lưu thiếu bước ở {case} {variant}.")
    return data


def launch_job(case, variant):
    if receipt_path(case, variant).is_file():
        read_receipt(case, variant)
        print(f"Dùng kết quả đã xác minh cho {case} {variant}.", flush=True)
        return
    subprocess.run([sys.executable, "-X", "utf8", "-u", "-m", __spec__.name,
                    "--case", case, "--variant", variant], cwd=ROOT, check=True)


def summarize():
    rows = []
    for case in CASES:
        base, candidate = (read_receipt(case, variant) for variant in POLICIES)
        common = ("starter_commit", "scenario_sha", "weather_sha", "start_timestamp", "initial_sha",
                  "initial_tank_k", "occupancy_sha", "top_up_occupancy_sha")
        if any(base[key] != candidate[key] for key in common):
            raise ValueError(f"Điều kiện hai lượt không khớp ở {case}.")
        row = {"case": case, "steps": STEPS, "top_up_steps": TOP_UP_STEPS}
        for label, record in (("base", base), ("smooth", candidate)):
            for phase in ("course", "top_up"):
                for key, value in record[phase].items():
                    row[f"{label}_{phase}_{key}"] = value
            row[f"{label}_score"] = record["course"]["loss"] / STEPS
            row[f"{label}_score_with_top_up"] = (
                (record["course"]["loss"] + record["top_up"]["loss"]) / (STEPS + TOP_UP_STEPS)
            )
            row[f"{label}_before_top_up_k"] = record["before_top_up_k"]
            row[f"{label}_final_tank_k"] = record["final_tank_k"]
        for key in ("score", "score_with_top_up"):
            row[f"delta_{key}"] = row[f"smooth_{key}"] - row[f"base_{key}"]
        for key in ("gas_kwh", "gas_usd"):
            row[f"delta_total_{key}"] = sum(candidate[p][key] - base[p][key] for p in ("course", "top_up"))
        rows.append(row)
        print(f"{case} chênh điểm 30 ngày {row['delta_score']:+.8f}, "
              f"tính cả nạp cuối {row['delta_score_with_top_up']:+.8f}.", flush=True)
    REPORT.mkdir(parents=True, exist_ok=True)
    with (REPORT / "results.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    d30 = [r["delta_score"] for r in rows]
    adjusted = [r["delta_score_with_top_up"] for r in rows]
    wins = sum(a < -1e-9 and b < -1e-9 for a, b in zip(d30, adjusted))
    passes = (mean(d30) <= -SCORER_RESOLUTION and mean(adjusted) <= -SCORER_RESOLUTION
              and wins >= 2 and max(adjusted) <= SCORER_RESOLUTION)
    print(f"Trung bình 30 ngày {mean(d30):+.8f}, sau nạp cuối {mean(adjusted):+.8f}. "
          f"Thắng ở cả hai cách tính {wins}/{len(rows)}. "
          f"{'Đạt' if passes else 'Chưa đạt'} ngưỡng đề xuất nộp thử.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--variant", choices=POLICIES)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--summarize", action="store_true")
    args = parser.parse_args()
    if args.summarize:
        summarize()
    elif args.case and args.variant:
        evaluate_episode(args.case, args.variant)
    elif not args.case and not args.variant:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs = [pool.submit(launch_job, case, variant) for case in CASES for variant in POLICIES]
            for job in jobs:
                job.result()
        summarize()
    else:
        parser.error("Cần cung cấp đồng thời --case và --variant.")
