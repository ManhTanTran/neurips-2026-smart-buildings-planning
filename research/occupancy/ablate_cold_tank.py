"""Tách các thay đổi ColdTank từ cùng trạng thái và cân bằng nhiệt bồn cuối lượt."""

import argparse
from copy import deepcopy
import csv
from itertools import product
import json
import os
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys
from types import MethodType

import numpy as np
from numba import _helperlib

from .base_policy import (
    HOT_LOOP_SHA256, ROOT, STARTER, ColdTankPolicy, SaturatedHotLoopPolicy,
    SmoothRefinedRecoveryPolicy,
)
from .benchmark_p0 import COMPONENTS, OCC_SEED, SCENARIOS, sha256, write_json


CASES = ("building_train_8/fairbanks_8", "building_train_4/denver_2")
OUTPUT = ROOT / "experiments/occupancy/cold-tank-ablation"
REPORT = ROOT / "reports/occupancy/cold_tank_ablation"
DAY_STEPS = 168  # 18:30 tới 08:30 hôm sau, gồm lần sưởi sáng tự nhiên.
TOP_UP_STEPS = 24
FINAL_TARGET_K = 350.0
TANK_TOLERANCE_K = 0.01
SETTINGS = ("HOLD_STEPS", "COAST_AFTER_EXPIRY", "MIN_HEATING_TARGET_K")
SMOOTH_REFERENCE = "smooth"


def treatment_name(flags):
    return "smooth_" + "".join(str(flag) for flag in flags) if any(flags) else SMOOTH_REFERENCE


FACTORIAL = {treatment_name(flags): flags for flags in product((0, 1), repeat=3)}
ARMS = ("hot_loop", "no_extra_flow", "no_high_storage", *FACTORIAL)


def configure(policy, arm):
    if arm == "no_extra_flow":
        policy.LOOP_EXTRA_FLOW_FRACTION = 0.0
    elif arm == "no_high_storage":
        policy._water_target = MethodType(SmoothRefinedRecoveryPolicy._water_target, policy)
    elif arm in FACTORIAL:
        flags = FACTORIAL[arm]
        policy.__class__ = ColdTankPolicy if all(flags) else SmoothRefinedRecoveryPolicy
        for flag, name in zip(flags, SETTINGS):
            if flag:
                setattr(policy, name, getattr(ColdTankPolicy, name))


def recharge(policy):
    policy.__class__ = SaturatedHotLoopPolicy
    for name in (*SETTINGS, "LOOP_EXTRA_FLOW_FRACTION"):
        vars(policy).pop(name, None)
    policy._water_target = MethodType(lambda _: FINAL_TARGET_K, policy)


def boiler(env):
    return env.building.simulator.hvac.hot_water_system._heat_source


def fork(env, policy, obs):
    # SuperLU là phép phân tích ma trận chỉ đọc trong solve(). Tách bản sao
    # mọi trạng thái biến đổi, chỉ dùng chung phép phân tích không pickle được.
    lu = env.building.simulator._solver._factorization
    return deepcopy((env, policy, obs), {id(lu): lu})


def capture_rng():
    kernel = _helperlib.rnd_get_np_state_ptr()
    return random.getstate(), np.random.get_state(), _helperlib.rnd_get_state(kernel)


def restore_rng(snapshot):
    python_rng, numpy_rng, convection_rng = snapshot
    random.setstate(python_rng)
    np.random.set_state(numpy_rng)
    _helperlib.rnd_set_state(_helperlib.rnd_get_np_state_ptr(), convection_rng)


def initial_state(case, evaluate):
    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    directory = SCENARIOS / case
    env = evaluate.load_hybrid_environment(directory / "config.gin")
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.0
    env.building._occupancy._random_state.seed(OCC_SEED)
    obs, _ = env.reset()
    policy = SaturatedHotLoopPolicy(evaluate.create_building_meta_data(env, directory),
                                   env.action_spec())
    if not boiler(env).energy_balance:
        raise ValueError(f"{case} thiếu chế độ cân bằng nhiệt của bồn.")
    prefix_steps = 0
    start = env.building.current_timestamp
    while prefix_steps < 3 * 288:
        timestamp = env.building.current_timestamp
        if (timestamp.hour, timestamp.minute) == (18, 30) and obs[policy.comfort_now_index] > 0.5:
            break
        action = evaluate.validate_action(policy.get_action(obs), policy.action_spec)
        obs, _, done, truncated, _ = env.step(action)
        if done or truncated:
            raise ValueError("Kịch bản kết thúc trước điểm rẽ nhánh.")
        prefix_steps += 1
    else:
        raise ValueError(f"{case} không có mốc 18:30 trong giờ tiện nghi ở ba ngày đầu.")
    if (env.building.current_timestamp - start).total_seconds() != 300 * prefix_steps:
        raise ValueError("Sai thời gian mô phỏng ở điểm rẽ nhánh.")
    return env, policy, obs, prefix_steps


def check_fork(env, policy, obs, rng, evaluate):
    original_tank = boiler(env).supply_water_temperature_sensor
    original_temp = env.building.simulator.building.temp.copy()
    original_policy_step = policy.step_count
    receipts = []
    for _ in range(2):
        restore_rng(rng)
        copy_env, copy_policy, copy_obs = fork(env, policy, obs)
        receipt = []
        for _ in range(12):
            action = evaluate.validate_action(copy_policy.get_action(copy_obs), copy_policy.action_spec)
            copy_obs, reward, *_ = copy_env.step(action)
            receipt.append((copy_obs.tobytes(), reward, tuple(a.tobytes() for a in action.values())))
        receipts.append(receipt)
        del copy_env, copy_policy
    if receipts[0] != receipts[1]:
        raise ValueError("Hai nhánh đối chứng khác lệnh, quan sát hoặc reward.")
    if (not np.array_equal(env.building.simulator.building.temp, original_temp)
            or boiler(env).supply_water_temperature_sensor != original_tank
            or policy.step_count != original_policy_step):
        raise ValueError("Chạy bản sao đã làm thay đổi trạng thái gốc.")


def trace_reference(arm):
    if arm == "hot_loop":
        return None
    if arm not in FACTORIAL or arm == SMOOTH_REFERENCE:
        return "hot_loop"
    flags = list(FACTORIAL[arm])
    flags[max(i for i, flag in enumerate(flags) if flag)] = 0
    return treatment_name(flags)


def same_actions(policy, arm, trace, evaluate):
    candidate = deepcopy(policy)
    configure(candidate, arm)
    for i, (obs, expected) in enumerate(trace):
        if i == DAY_STEPS:
            recharge(candidate)
        action = evaluate.validate_action(candidate.get_action(obs), candidate.action_spec)
        if any(not np.array_equal(action[key], expected[key]) for key in expected):
            return False
    return True


def run_arm(env, policy, obs, rng, arm, evaluate):
    restore_rng(rng)
    env, policy, obs = fork(env, policy, obs)
    configure(policy, arm)
    trace, occupancy = [], []
    phases = {"evening": [], "startup": [], "top_up": []}
    initial_day = env.building.current_timestamp.date()
    for i in range(DAY_STEPS + TOP_UP_STEPS):
        if i == DAY_STEPS:
            precharge_tank = boiler(env).supply_water_temperature_sensor
            recharge(policy)
        timestamp = env.building.current_timestamp
        if i >= DAY_STEPS:
            phase = "top_up"
        elif timestamp.date() != initial_day and timestamp.hour >= 5:
            phase = "startup"
        else:
            phase = "evening"
        action = evaluate.validate_action(policy.get_action(obs), policy.action_spec)
        trace.append((obs.copy(), {key: value.copy() for key, value in action.items()}))
        obs, reward, done, truncated, _ = env.step(action)
        info, response = env.get_reward_info_and_response()
        if done or truncated or not np.isfinite(reward):
            raise ValueError(f"Lượt {arm} kết thúc sớm hoặc reward không hợp lệ.")
        parts = (-0.6 * response.normalized_productivity_regret,
                 0.2 * response.normalized_energy_cost, 0.2 * response.normalized_carbon_emission)
        if not np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6):
            raise ValueError("Ba thành phần không khớp reward.")
        gas = sum(b.natural_gas_heating_energy_rate for b in info.boiler_reward_infos.values())
        occupancy.append(response.total_occupancy)
        phases[phase].append((*parts, -reward, gas / 12000.0, response.natural_gas_energy_cost))
    final_tank = boiler(env).supply_water_temperature_sensor
    if abs(final_tank - FINAL_TARGET_K) > TANK_TOLERANCE_K:
        raise ValueError(f"{arm} kết thúc với bồn {final_tank:.3f} K. Chưa nạp đủ nhiệt.")
    columns = (*COMPONENTS, "loss", "gas_kwh", "gas_usd")
    result = {
        name: dict(steps=len(points), **dict(zip(columns, np.asarray(points).sum(axis=0).tolist())))
        for name, points in phases.items()
    }
    result.update(precharge_tank_k=precharge_tank, final_tank_k=final_tank,
                  occupancy_sha=sha256(np.array(occupancy, dtype=np.float64).tobytes()),
                  trace_sha=sha256(b"".join(action.tobytes() for _, actions in trace
                                           for action in actions.values())))
    return result, trace


def run_case(case):
    sys.path.insert(0, str(STARTER))
    from smart_buildings import evaluate

    env, policy, obs, prefix_steps = initial_state(case, evaluate)
    rng = capture_rng()
    check_fork(env, policy, obs, rng, evaluate)
    start_tank = boiler(env).supply_water_temperature_sensor
    timestamp = env.building.current_timestamp
    print(f"{case} đã kiểm tra phân nhánh sau {prefix_steps} bước, bồn {start_tank:.3f} K.",
          flush=True)
    records, traces = {}, {}
    for arm in ARMS:
        reference = trace_reference(arm)
        if reference and same_actions(policy, arm, traces[reference], evaluate):
            records[arm] = {**records[reference], "same_actions_as": reference}
            traces[arm] = traces[reference]
        else:
            result, traces[arm] = run_arm(env, policy, obs, rng, arm, evaluate)
            records[arm] = {**result, "same_actions_as": None}
        if records[arm]["occupancy_sha"] != records["hot_loop"]["occupancy_sha"]:
            raise ValueError(f"Nhánh {arm} có chuỗi số người khác đối chứng.")
        r = records[arm]
        loss = sum(r[phase]["loss"] for phase in ("evening", "startup", "top_up"))
        print(f"{case} {arm} điểm {loss / (DAY_STEPS + TOP_UP_STEPS):.8f}, "
              f"gas bước nạp cuối {r['top_up']['gas_kwh']:.2f} kWh.", flush=True)
    commit = subprocess.check_output(["git", "-C", str(STARTER), "rev-parse", "HEAD"],
                                     text=True).strip()
    write_json(OUTPUT / case / "results.json", {
        "case": case, "start_timestamp": str(timestamp), "start_tank_k": start_tank,
        "initial_observation_sha": sha256(obs.tobytes()), "prefix_steps": prefix_steps,
        "starter_commit": commit, "policy_sha": HOT_LOOP_SHA256, "occupancy_seed": OCC_SEED,
        "config_sha": sha256((SCENARIOS / case / "config.gin").read_bytes()),
        "runner_sha": sha256(Path(__file__).read_bytes()), "arms": records,
    })


def summarize():
    rows = []
    for case in CASES:
        result = json.loads((OUTPUT / case / "results.json").read_text(encoding="utf-8"))
        if result["runner_sha"] != sha256(Path(__file__).read_bytes()):
            raise ValueError(f"Mã chạy đã đổi kể từ lượt {case}.")
        phase_names = ("evening", "startup", "top_up")
        steps = DAY_STEPS + TOP_UP_STEPS
        baseline = result["arms"]["hot_loop"]
        baseline_score = sum(baseline[p]["loss"] for p in phase_names) / steps
        for arm, r in result["arms"].items():
            row = {k: v for k, v in result.items() if k != "arms"}
            row.update(arm=arm, same_actions_as=r["same_actions_as"], baseline_score=baseline_score,
                       precharge_tank_k=r["precharge_tank_k"], final_tank_k=r["final_tank_k"])
            for phase in phase_names:
                for key, value in r[phase].items():
                    row[f"{phase}_{key}"] = value
                    row[f"delta_{phase}_{key}"] = value - baseline[phase][key]
            row["score"] = sum(r[p]["loss"] for p in phase_names) / steps
            row["delta_score"] = row["score"] - baseline_score
            rows.append(row)
    REPORT.mkdir(parents=True, exist_ok=True)
    with (REPORT / "results.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for arm in ARMS:
        delta = mean(r["delta_score"] for r in rows if r["arm"] == arm)
        print(f"{arm} chênh điểm trung bình so với Hot Loop {delta:+.8f}.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    if args.case:
        run_case(args.case)
    else:
        summarize()
