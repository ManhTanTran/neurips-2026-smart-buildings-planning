"""Trình chạy vòng kín và replay bốn nhánh trên cùng lịch train."""

from contextlib import chdir
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from smart_buildings import evaluate
from smart_buildings.smart_control.utils import constants
from threadpoolctl import threadpool_limits

from research.energy.run_coil_hot_water_pilot import J_PER_KWH, WATER, action_bytes, check_action


def json_write(path, value):
    import json

    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def make_env(starter, case, protocol):
    config = starter / "smart_buildings/training_scenarios" / case["name"] / "config.gin"
    random.seed(protocol["global_seed"])
    np.random.seed(protocol["seed_numpy"])
    if case.get("override_start"):
        configured, replacements = re.subn(
            r"(?m)^start_timestamp = '[^']+'$", f"start_timestamp = '{case['start']}'",
            config.read_text(encoding="utf-8"))
        if replacements != 1:
            raise ValueError("Không xác định được mốc giờ bắt đầu trong cấu hình train.")
        payload = configured.encode("utf-8")
        if case.get("effective_config_sha256") and sha256(payload).hexdigest() != case["effective_config_sha256"]:
            raise ValueError("Cấu hình đã đổi mốc giờ lệch SHA-256 trong manifest.")
        with TemporaryDirectory() as directory:
            runtime_config = Path(directory) / "config.gin"
            runtime_config.write_bytes(payload)
            env = evaluate.load_hybrid_environment(runtime_config)
    else:
        env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    meta = evaluate.create_building_meta_data(env, config.parent)
    env.building._occupancy._random_state.seed(protocol["seed"])
    return env, meta, env.action_spec()


def compare_action(actual, expected, context):
    if action_bytes(actual) != action_bytes(expected):
        raise ValueError(f"Lệnh cuối lệch parity · {context}.")


def rollout(starter, case, protocol, label, policy_type, steps):
    started = perf_counter()
    env, meta, spec = make_env(starter, case, protocol)
    policy = policy_type(meta, spec)
    obs, _ = env.reset()
    sim = env.building.simulator
    hws = sim.hvac.hot_water_system
    schedule = sim.hvac.schedule
    first_stamp = env.building.current_timestamp
    if (not hws.energy_balance or first_stamp.isoformat(sep=" ", timespec="minutes") != case["start"]
            or int(sim._time_step_sec) != protocol["step_seconds"]
            or (schedule.morning_start_hour, schedule.evening_start_hour) != (6, 19)):
        raise ValueError(f"Sai trạng thái đầu hoặc lịch tại {case['name']}.")

    initial = sha256(obs.tobytes() + sim.building.temp.tobytes()).hexdigest()
    initial_water = float(hws.supply_water_temperature_sensor)
    capacity = constants.WATER_HEAT_CAPACITY * constants.WATER_DENSITY * hws._heat_source._water_capacity
    original_reward = env.get_reward_info_and_response
    original_return = sim._calculate_return_water_temperature_from_reheat
    reward_function = env.reward_function
    weights = reward_function.weights
    measured = None
    reheat_w = None

    def capture_reward():
        nonlocal measured
        measured = original_reward()
        return measured

    def capture_reheat(total_reheat_w, coil_entering_air_temps):
        nonlocal reheat_w
        reheat_w = total_reheat_w
        return original_return(total_reheat_w, coil_entering_air_temps)

    env.get_reward_info_and_response = capture_reward
    sim._calculate_return_water_temperature_from_reheat = capture_reheat

    delta_time = timedelta(seconds=protocol["step_seconds"])
    steps_before_shift = round(3.5 * 3600 / protocol["step_seconds"])
    comfort_hours = np.array([schedule.is_comfort_mode(first_stamp + index * delta_time)
                              for index in range(steps + steps_before_shift)])
    openings = np.flatnonzero(comfort_hours[1:] & ~comfort_hours[:-1]) + 1
    pre_shift = np.zeros(steps, dtype=bool)
    for opening in openings:
        pre_shift[max(0, opening - steps_before_shift):min(opening, steps)] = True

    observations, continuous, discrete, occupancy, rows = [], [], [], [], []
    correction_reward_infos = {}
    duration = protocol["step_seconds"]
    for step in range(steps):
        if step == protocol["treatment_steps"]:
            policy.PREFLUSH_ENABLED = False
            policy.USE_COIL_HOT_WATER = False
        stamp = env.building.current_timestamp
        if stamp != first_stamp + step * delta_time:
            raise ValueError(f"Đồng hồ simulator lệch tại bước {step}.")
        observations.append(obs.copy())
        action, command_k, pressure = check_action(policy, obs, spec, env)
        continuous.append(action["continuous_action"].copy())
        discrete.append(action["discrete_action"].copy())
        preflush_plan = bool(getattr(policy, "flush_plans", ()))
        coil_changed = bool(getattr(policy, "coil_changed", False))
        coil_gate = bool(getattr(policy, "coil_gate_open", False))
        coil_model_w = float(np.sum(policy.applied[-1][2]))
        oat = float(np.mean([policy._kelvin(obs[i], "outside_air_temperature_sensor", np.nan)
                             for i in policy.outside_col]))
        water_before = hws.supply_water_temperature_sensor
        measured = reheat_w = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if measured is None or reheat_w is None or ((terminal or truncated) and step + 1 < steps):
            raise ValueError(f"Simulator kết thúc hoặc thiếu số đo ở bước {step}.")
        info, response = measured
        comfort = -weights["productivity_weight"] * response.normalized_productivity_regret
        energy = weights["energy_cost_weight"] * response.normalized_energy_cost
        carbon = weights["carbon_emission_weight"] * response.normalized_carbon_emission
        if not np.isclose(comfort + energy + carbon, -reward, atol=1e-8, rtol=1e-6):
            raise ValueError(f"Điểm thành phần lệch reward tại bước {step}.")
        ahus = info.air_handler_reward_infos.values()
        fan = sum(ahu.blower_electrical_energy_rate for ahu in ahus)
        cooling = sum(abs(ahu.air_conditioning_electrical_energy_rate) for ahu in ahus)
        pump = sum(boiler.pump_electrical_energy_rate for boiler in info.boiler_reward_infos.values())
        gas = reward_function._sum_natural_gas_energy_rate(info)
        electricity = reward_function._sum_electricity_energy_rate(info)
        if not np.isclose(fan + cooling + pump, electricity, atol=1e-7):
            raise ValueError(f"Thiếu thành phần điện tại bước {step}.")
        occupancy.append([response.total_occupancy, *(
            info.zone_reward_infos[key].average_occupancy for key in sorted(info.zone_reward_infos))])
        rows.append((water_before, hws.supply_water_temperature_sensor, command_k, pressure, oat,
                     coil_model_w, reheat_w, preflush_plan, coil_gate, coil_changed,
                     fan, cooling, pump, gas, response.carbon_emitted,
                     comfort, energy, carbon, -reward))
        if step + 1 in protocol.get("endpoints", ()):
            correction_reward_infos[step + 1] = (info, response)
        if (step + 1) % 288 == 0:
            print(f"{case['name']} · {label} · {step + 1}/{steps} bước.", flush=True)

    names = ("water_before_k", "water_after_k", "command_k", "command_bar", "oat_k",
             "coil_model_w", "coil_physical_w", "p_plan", "w_gate", "w_changed",
             "fan_w", "cooling_w", "pump_w", "gas_w", "carbon_kg",
             "comfort", "energy", "carbon", "score")
    series = dict(zip(names, np.array(rows).T, strict=True))
    if not all(np.isfinite(values).all() for values in series.values()):
        raise ValueError("Trace có giá trị không hữu hạn.")
    series.update(observation=np.asarray(observations), continuous=np.asarray(continuous),
                  discrete=np.asarray(discrete), occupancy=np.asarray(occupancy),
                  pre_shift=pre_shift, in_shift=comfort_hours[:steps])

    def gas_correction(end, reference_water):
        missing_j = max(0., reference_water - series["water_after_k"][end - 1]) * capacity
        if not missing_j:
            return 0., 0.
        info, response = correction_reward_infos[end]
        (boiler,) = info.boiler_reward_infos.values()
        original_gas = boiler.natural_gas_heating_energy_rate
        try:
            boiler.natural_gas_heating_energy_rate = original_gas + missing_j / duration
            corrected = reward_function.compute_reward(info)
        finally:
            boiler.natural_gas_heating_energy_rate = original_gas
        points = (weights["energy_cost_weight"] * (corrected.normalized_energy_cost - response.normalized_energy_cost)
                  + weights["carbon_emission_weight"] * (corrected.normalized_carbon_emission
                                                         - response.normalized_carbon_emission))
        return float(missing_j / J_PER_KWH), float(points)

    status = dict(initial_sha256=initial, initial_water_k=initial_water, tank_j_per_k=capacity,
                  guard_starts=int(getattr(policy, "energy_cooling_guard_steps", 0)), seconds=perf_counter() - started)
    return series, status, gas_correction
