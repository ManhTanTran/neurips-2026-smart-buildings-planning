"""Chạy pilot 4C theo manifest đã khóa và lưu số đo theo ca."""

import argparse
from contextlib import chdir
import gc
import hashlib
import json
from pathlib import Path
import random
import subprocess
from time import perf_counter

import numpy as np
from smart_buildings import evaluate
from smart_buildings.smart_control.utils import constants
from threadpoolctl import threadpool_limits

from hvac.policies.v3_cma.policy import V3Policy
from hvac.policies.v8_coil_hot_water.policy import V8Policy
from research.submission.validate_notebook import install_inference_server_stub


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "experiments/energy/coil-hot-water/manifest.json"
MANIFEST_SHA = "10a9e5614a198fe1943821ea3de829a05a7b48175bf8ef7dc13ffac0d0190afe"
WATER = "supply_water_temperature_setpoint"
PRESSURE = "differential_pressure_setpoint"
J_PER_KWH = 3.6e6


def notebook_policy(path):
    install_inference_server_stub()
    notebook = json.loads(path.read_text(encoding="utf-8"))
    code = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    namespace = {}
    # Bỏ ô tìm dữ liệu Kaggle và ô khởi chạy máy chủ.
    for cell in code[1:-1]:
        exec(compile("".join(cell["source"]), "<ô policy notebook>", "exec"), namespace)
    return namespace["SubmissionPolicy"]


def check_action(policy, observation, spec, env):
    action = policy.get_action(observation)
    if not all(space.contains(action[key]) for key, space in spec.items()):
        raise ValueError("Lệnh nằm ngoài action spec.")
    continuous = action["continuous_action"]
    water_command = env.action_normalizers[WATER].setpoint_value(continuous[policy.water_slot[0]])
    pump_command = env.action_normalizers[PRESSURE].setpoint_value(continuous[policy.pressure_slot[-1]])
    if not 310. <= water_command <= 350. or not 0. <= pump_command <= 20.:
        raise ValueError(f"Lệnh nước {water_command} K hoặc bơm {pump_command} bar vượt giới hạn.")
    if policy.stats.get("guarded_steps", 0) or policy.sense_dead:
        raise ValueError("Policy rơi vào chốt ngoại lệ.")
    return action, water_command, pump_command


def action_bytes(action):
    return action["continuous_action"].tobytes(), action["discrete_action"].tobytes()


def check_trace(env, meta, observations, reference):
    spec = env.action_spec()
    book = reference(meta, spec)
    v3 = V3Policy(meta, spec)
    disabled = V8Policy(meta, spec)
    disabled.USE_COIL_HOT_WATER = False
    candidate = V8Policy(meta, spec)
    slot = candidate.water_slot[0]
    verify_nonwater = np.arange(candidate.n_continuous) != slot
    original = hashlib.sha256()
    modified = hashlib.sha256()
    gate_steps = changed_steps = load_changed_steps = 0
    for obs in observations:
        book_action = check_action(book, obs, spec, env)[0]
        v3_action = check_action(v3, obs, spec, env)[0]
        off_action = check_action(disabled, obs, spec, env)[0]
        on_action = check_action(candidate, obs, spec, env)[0]
        if action_bytes(book_action) != action_bytes(v3_action) or action_bytes(book_action) != action_bytes(off_action):
            raise ValueError("Lệnh v3 Python hoặc 4C tắt lệch notebook đối chứng trên cùng quan sát.")
        if (book_action["discrete_action"].tobytes() != on_action["discrete_action"].tobytes()
                or book_action["continuous_action"][verify_nonwater].tobytes()
                != on_action["continuous_action"][verify_nonwater].tobytes()):
            raise ValueError("4C đổi lệnh ngoài điểm đặt nước trên cùng quan sát.")
        for digest, action in ((original, book_action), (modified, on_action)):
            for payload in action_bytes(action):
                digest.update(payload)
        gate_steps += candidate.coil_gate_open
        changed_steps += candidate.coil_changed
        load_changed_steps += candidate.coil_has_load and candidate.coil_changed

    candidate.reset()
    repeated = hashlib.sha256()
    for obs in observations:
        for payload in action_bytes(check_action(candidate, obs, spec, env)[0]):
            repeated.update(payload)
    if repeated.digest() != modified.digest():
        raise ValueError("Reset ứng viên không tái lập lệnh từng byte.")

    # Mất nước hoặc OAT phải giữ lệnh v3, kể cả khi cổng còn mở từ bước trước.
    for missing in (candidate.water_col, candidate.outside_col[0]):
        candidate.reset()
        v3.reset()
        candidate.coil_oat_ema = 290.
        faulty = observations[0].copy()
        faulty[missing] = np.nan
        actual = check_action(candidate, faulty, spec, env)[0]
        expected = check_action(v3, faulty, spec, env)[0]
        if candidate.coil_changed or action_bytes(actual) != action_bytes(expected):
            raise ValueError("4C đổi lệnh khi thiếu quan sát nhiệt độ.")

    return dict(steps=len(observations), baseline_action_sha256=original.hexdigest(),
                coil_action_sha256=modified.hexdigest(), reset_match=True,
                gate_steps=gate_steps, changed_steps=changed_steps, load_changed_steps=load_changed_steps)


def run(config, case, manifest, policy_type, reference, output, base_final=None):
    start = perf_counter()
    seed = manifest["global_seed"]
    random.seed(seed)
    np.random.seed(seed)
    steps = manifest["treatment_steps"] + manifest["recovery_steps"]
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    meta = evaluate.create_building_meta_data(env, config.parent)
    spec = env.action_spec()
    policy = policy_type(meta, spec)
    env.building._occupancy._random_state.seed(manifest["seed"])
    obs, _ = env.reset()
    sim = env.building.simulator
    hws = sim.hvac.hot_water_system
    if not hws.energy_balance or str(env.building.current_timestamp) != case["start"] + ":00":
        raise ValueError("Sai trạng thái đầu hoặc simulator thiếu cân bằng nhiệt bồn.")
    duration = manifest["step_seconds"]
    tank_capacity = constants.WATER_HEAT_CAPACITY * constants.WATER_DENSITY * hws._heat_source._water_capacity
    initial = hashlib.sha256(obs.tobytes() + sim.building.temp.tobytes()).hexdigest()
    initial_water = float(hws.supply_water_temperature_sensor)
    reward_function = env.reward_function
    reward_info_and_response = env.get_reward_info_and_response
    measured = None

    def capture_reward():
        nonlocal measured
        measured = reward_info_and_response()
        return measured

    env.get_reward_info_and_response = capture_reward
    rows, observations = [], []
    occupancy = hashlib.sha256()
    for step in range(steps):
        if base_final is not None and step == manifest["treatment_steps"]:
            policy.USE_COIL_HOT_WATER = False
        observations.append(obs.copy())
        action, command, pressure = check_action(policy, obs, spec, env)
        water_before = hws.supply_water_temperature_sensor
        measured = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if measured is None or ((terminal or truncated) and step + 1 < steps):
            raise ValueError(f"Simulator kết thúc hoặc thiếu số đo tại bước {step + 1}.")
        info, response = measured
        weights = reward_function.weights
        comfort = -weights["productivity_weight"] * response.normalized_productivity_regret
        energy = weights["energy_cost_weight"] * response.normalized_energy_cost
        carbon = weights["carbon_emission_weight"] * response.normalized_carbon_emission
        if not np.isclose(comfort + energy + carbon, -reward, atol=1e-8, rtol=1e-6):
            raise ValueError("Điểm thành phần không khớp điểm simulator.")
        gas = reward_function._sum_natural_gas_energy_rate(info)
        electricity = reward_function._sum_electricity_energy_rate(info)
        pump = sum(boiler.pump_electrical_energy_rate for boiler in info.boiler_reward_infos.values())
        occupancy.update(np.float64(response.total_occupancy).tobytes())
        occupancy.update(np.array([z.average_occupancy for z in info.zone_reward_infos.values()]).tobytes())
        rows.append((water_before, hws.supply_water_temperature_sensor, command, pressure, pump,
                     gas, electricity, comfort, energy, carbon, -reward,
                     getattr(policy, "coil_gate_open", False), getattr(policy, "coil_changed", False),
                     getattr(policy, "coil_has_load", False)))
        if (step + 1) % 288 == 0:
            print(f"{case['name']} · {policy_type.__name__} · {step + 1}/{steps} bước.", flush=True)

    final_water = float(hws.supply_water_temperature_sensor)
    deficit_j = 0. if base_final is None else max(0., base_final - final_water) * tank_capacity
    # Ở chế độ cân bằng nhiệt, gas báo cáo bằng công suất nhiệt burner.
    correction_score = 0.
    if deficit_j:
        (boiler,) = info.boiler_reward_infos.values()
        boiler.natural_gas_heating_energy_rate += deficit_j / duration
        corrected = reward_function.compute_reward(info)
        correction_score = (weights["energy_cost_weight"]
                            * (corrected.normalized_energy_cost - response.normalized_energy_cost)
                            + weights["carbon_emission_weight"]
                            * (corrected.normalized_carbon_emission - response.normalized_carbon_emission)) / steps

    names = ("water_before_k", "water_after_k", "command_k", "command_bar", "pump_w", "gas_w",
             "electricity_w", "comfort", "energy", "carbon", "score", "gate", "changed", "has_load")
    series = dict(zip(names, np.array(rows).T, strict=True))
    if not all(np.isfinite(values).all() for values in series.values()):
        raise ValueError("Trace vật lý hoặc điểm có giá trị không hữu hạn.")
    observations = np.asarray(observations)
    replay = check_trace(env, meta, observations, reference)
    np.savez_compressed(output, observations=observations, **series)
    return series, dict(initial_sha256=initial, occupancy_sha256=occupancy.hexdigest(),
                        initial_water_k=initial_water, final_water_k=final_water,
                        tank_capacity_j_per_k=tank_capacity, gas_makeup_kwh=deficit_j / J_PER_KWH,
                        score_makeup=correction_score,
                        phoenix_guard_steps=getattr(policy, "energy_cooling_guard_steps", 0),
                        start=case["start"], end=str(env.building.current_timestamp),
                        replay=replay, seconds=perf_counter() - start)


def summarize(series, status, manifest):
    kwh = manifest["step_seconds"] / J_PER_KWH
    boundary = manifest["treatment_steps"]
    pumping = series["pump_w"] > manifest["thresholds"]["pump_w"]
    water = series["water_before_k"]
    return {**status,
            "gate_steps": int(series["gate"].sum()), "changed_steps": int(series["changed"].sum()),
            "pump_steps": int(pumping.sum()), "measured_water_k_min": float(water.min()),
            "measured_water_k_max": float(water.max()),
            "measured_water_k_mean_pumping": float(water[pumping].mean()) if pumping.any() else None,
            "water_k_at_recovery_start": float(water[boundary]),
            "measured_command_k_range": [float(series["command_k"].min()), float(series["command_k"].max())],
            "measured_command_bar_range": [float(series["command_bar"].min()), float(series["command_bar"].max())],
            "gas_kwh": float(series["gas_w"].sum() * kwh),
            "gas_adjusted_kwh": float(series["gas_w"].sum() * kwh + status["gas_makeup_kwh"]),
            "electricity_kwh": float(series["electricity_w"].sum() * kwh),
            "comfort": float(series["comfort"].mean()), "energy": float(series["energy"].mean()),
            "carbon": float(series["carbon"].mean()), "score": float(series["score"].mean()),
            "score_adjusted": float(series["score"].mean() + status["score_makeup"]),
            "recovery_gas_kwh": float(series["gas_w"][boundary:].sum() * kwh),
            "recovery_electricity_kwh": float(series["electricity_w"][boundary:].sum() * kwh),
            "recovery_comfort": float(series["comfort"][boundary:].mean()),
            "recovery_score": float(series["score"][boundary:].mean())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True, help="Bản checkout starter-kit để đọc.")
    parser.add_argument("--output", type=Path, required=True, help="Thư mục mới cho kết quả và trace.")
    args = parser.parse_args()
    starter = args.starter.resolve()
    output = args.output.resolve()
    payload = MANIFEST.read_bytes()
    if hashlib.sha256(payload).hexdigest() != MANIFEST_SHA:
        raise ValueError("Manifest đã lệch SHA-256 khóa trước pilot.")
    manifest = json.loads(payload)
    notebook = ROOT / manifest["baseline"]["notebook"]
    if hashlib.sha256(notebook.read_bytes()).hexdigest() != manifest["baseline"]["sha256"]:
        raise ValueError("Notebook đối chứng đã lệch SHA-256.")
    starter_commit = subprocess.check_output(["git", "-C", str(starter), "rev-parse", "HEAD"], text=True).strip()
    if starter_commit != manifest["starter_commit"]:
        raise ValueError("Starter-kit khác phiên bản đã khóa.")
    reference = notebook_policy(notebook)
    output.mkdir(parents=True, exist_ok=False)
    paired = []
    with chdir(starter), threadpool_limits(1):
        for case in manifest["cases"]:
            config = starter / "smart_buildings/training_scenarios" / case["name"] / "config.gin"
            tag = config.parent.name
            left, base = run(config, case, manifest, reference, reference, output / f"{tag}-v3.npz")
            gc.collect()
            right, trial = run(config, case, manifest, V8Policy, reference,
                               output / f"{tag}-4c.npz", base_final=base["final_water_k"])
            for field in ("initial_sha256", "occupancy_sha256", "initial_water_k", "tank_capacity_j_per_k", "end"):
                if trial[field] != base[field]:
                    raise ValueError(f"Hai nhánh lệch {field} tại {case['name']}.")
            thresholds = manifest["thresholds"]
            common_pump = (left["pump_w"] > thresholds["pump_w"]) & (right["pump_w"] > thresholds["pump_w"])
            changed_heat = common_pump & (right["changed"] > 0) & (right["has_load"] > 0) & (right["gate"] > 0)
            tank_delta = right["water_before_k"] - left["water_before_k"]
            physical = changed_heat & (np.abs(tank_delta) >= thresholds["measured_water_difference_k"])
            paired.append(dict(case=case["name"], baseline=summarize(left, base, manifest),
                               candidate=summarize(right, trial, manifest),
                               changed_coil_paired_pump_steps=int(changed_heat.sum()),
                               physical_steps=int(physical.sum()),
                               mean_water_delta_k_on_changed_coil_pump_steps=(
                                   float(tank_delta[changed_heat].mean()) if changed_heat.any() else None),
                               max_abs_water_delta_k_on_pump_steps=(
                                   float(np.abs(tank_delta[common_pump]).max()) if common_pump.any() else None),
                               end_tank_delta_k=trial["final_water_k"] - base["final_water_k"],
                               significant_end_tank_delta=abs(trial["final_water_k"] - base["final_water_k"])
                               >= thresholds["tank_significant_k"]))
            print(f"Đã đo xong cặp {case['name']}.", flush=True)
            gc.collect()

    treated, control = paired
    score_tol = thresholds["score_abs_mean"]
    gas_tol = thresholds["gas_kwh"]
    delta = lambda pair, key: pair["candidate"][key] - pair["baseline"][key]
    score_fields = ("score", "score_adjusted")
    checks = dict(
        physical=treated["physical_steps"] >= thresholds["min_paired_pumping_physical_steps"],
        gas=all(delta(treated, key) < -gas_tol for key in ("gas_kwh", "gas_adjusted_kwh")),
        comfort=all(delta(pair, "comfort") <= thresholds["comfort_abs_mean"] for pair in paired),
        paired_score=all(np.mean([delta(pair, key) for pair in paired]) < -score_tol for key in score_fields),
        control_score=all(delta(control, key) <= score_tol for key in score_fields))
    result = dict(manifest_sha256=MANIFEST_SHA, steps=manifest["treatment_steps"] + manifest["recovery_steps"],
                  seed=manifest["seed"], pairs=paired, checks=checks, passed=all(checks.values()))
    result_text = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    (output / "results.json").write_text(result_text, encoding="utf-8", newline="\n")
    print(f"Pilot {'đạt' if result['passed'] else 'không đạt'}. Kết quả tại {output / 'results.json'}.", flush=True)


if __name__ == "__main__":
    main()
