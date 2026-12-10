"""Chạy vòng kín A/B/C trên v6 Rule và kiểm tra điều kiện mở 14 cặp dev."""

import argparse
from contextlib import chdir
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
from time import perf_counter

import numpy as np
from smart_buildings import evaluate
from smart_buildings.smart_control.utils import constants
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_rollout import compare_action, json_write, make_env
from research.energy.run_coil_hot_water_pilot import J_PER_KWH, ROOT, check_action
from research.energy.v6_geometry_policy import candidate_factory, load_baseline, phase3_observer, phase3_source


DATA = ROOT / "experiments/energy/v6-geometry"
LOCAL = ROOT / "kaggle_submission/v6_rule.ipynb"
LABELS = ("A", "B", "C")
PAIRS = (("B", "A"), ("C", "A"), ("C", "B"))
ACTION_GROUPS = ("ahu_on", "sat", "static_pressure", "recirculation", "damper",
                 "pump_on", "pump_pressure", "water_setpoint", "reheat_valve")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_protocol(starter):
    path = DATA / "manifest.json"
    if digest(path) != path.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("SHA-256 thiết kế pilot đã đổi.")
    protocol = json.loads(path.read_bytes())
    git = ["git", "-C", str(starter)]
    commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    subprocess.run([*git, "diff", "--quiet", "HEAD", "--", "smart_buildings"], check=True)
    if (commit != protocol["starter_commit"]
            or Path(evaluate.__file__).resolve() != (starter / "smart_buildings/evaluate.py").resolve()):
        raise ValueError("Simulator không khớp commit đã ghim.")
    return protocol


def load_prior(case, protocol):
    prior_name = case["prior"]
    training = set(protocol["prior_training_buildings"])
    building = case["name"].split("/")[0]
    if prior_name == "geometry_prior_v1":
        raw = phase3_source(protocol["phase3_commit"], "research/models/geometry_prior_v1.json")
        prior = json.loads(raw)
        if prior["held_out_building"] is not None:
            raise ValueError("Checkpoint triển khai Phase 3 không hợp lệ.")
    else:
        raw = (DATA / f"{prior_name}.json").read_bytes()
        prior = json.loads(raw)
        if prior["held_out_building"] != building or set(prior["training_buildings"]) != training - {building}:
            raise ValueError("Fold hình học không loại đúng tòa chấm.")
        training = set(prior["training_buildings"])
    if building in training or prior["model_family"] != "ridge":
        raise ValueError("Prior chứa dữ liệu của tòa đang chấm hoặc sai loại mô hình.")
    return prior, {"name": prior_name, "sha256": sha256(raw).hexdigest(),
                   "training_buildings": sorted(training)}


def make_dev_env(config, protocol):
    random.seed(protocol["global_seed"])
    np.random.seed(protocol["seed_numpy"])
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    env.building._occupancy._random_state.seed(protocol["seed"])
    return env, evaluate.create_building_meta_data(env, config.parent), env.action_spec()


def rollout(starter, case, protocol, arms, label, endpoints, controls=(), dev_config=None):
    started = perf_counter()
    steps = endpoints[-1]
    if dev_config is None:
        env, meta, spec = make_env(starter, case, protocol)
    else:
        env, meta, spec = make_dev_env(dev_config, protocol)
    policy = arms[label](meta, spec)
    verifiers = [kind(meta, spec) for kind in controls]
    obs, _ = env.reset()
    sim = env.building.simulator
    tank = sim.hvac.hot_water_system
    schedule = sim.hvac.schedule
    duration = protocol["step_seconds"]
    clock = env.building.current_timestamp
    if (not tank.energy_balance or sim._time_step_sec != duration
            or (schedule.morning_start_hour, schedule.evening_start_hour) != (6, 19)
            or clock.isoformat(sep=" ", timespec="minutes") != case["start"]):
        raise ValueError(f"Lịch, bước hoặc bồn lệch tại {case['name']}.")
    initial = sha256(obs.tobytes() + sim.building.temp.tobytes()
                     + np.float64(tank.supply_water_temperature_sensor).tobytes()).hexdigest()
    capacity = constants.WATER_HEAT_CAPACITY * constants.WATER_DENSITY * tank._heat_source._water_capacity
    reward_function = env.reward_function
    weights = reward_function.weights
    if weights != {"productivity_weight": .6, "energy_cost_weight": .2, "carbon_emission_weight": .2}:
        raise ValueError(f"Trọng số chính thức khác thiết kế · {weights}.")
    measured = reheat_w = None
    original_reward = env.get_reward_info_and_response
    original_return = sim._calculate_return_water_temperature_from_reheat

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
    receipts, saved_obs, observations, rows = {}, [], sha256(), []
    continuous, discrete, airflows, zone_temperatures, preflush_ahus = [], [], [], [], []
    occ_sha, action_sha = sha256(), sha256()
    rooms = [z.replace("VAV_", "room_") for z in policy.zones]
    checkpoint = timedelta(seconds=duration)
    for step in range(steps):
        stamp = env.building.current_timestamp
        if stamp != clock + step * checkpoint or not policy.PREFLUSH_ENABLED:
            raise ValueError(f"Giờ simulator hoặc công tắc preflush lệch tại bước {step + 1}.")
        observations.update(obs.tobytes())
        action = check_action(policy, obs, spec, env)[0]
        for verifier in verifiers:
            compare_action(action, check_action(verifier, obs, spec, env)[0], f"{case['name']} · {step}")
        if step < 288 and dev_config is None:
            saved_obs.append(obs.copy())

        c, d = action["continuous_action"], action["discrete_action"]
        continuous.append(c.copy())
        discrete.append(d.copy())
        action_sha.update(c.tobytes() + d.tobytes())
        plans = np.zeros(policy.na, dtype=bool)
        for plan in policy.flush_plans:
            ahu = plan["ahu"]
            slots = [policy.sat_slot[ahu], policy.pressure_slot[ahu], policy.recirc_slot[ahu]]
            wanted = [policy._encode("supply_air_temperature_setpoint", 305., 285., 305.),
                      policy._encode("supply_air_static_pressure_setpoint", 200., 0., 2000.),
                      policy._encode("recirculation_percentage_command", 0., 0., 1.)]
            if d[ahu] != 1 or not np.allclose(c[slots], wanted, atol=1e-6, rtol=0.):
                raise ValueError("Lệnh cuối khác kế hoạch preflush đã chọn.")
            plans[ahu] = True
        preflush_ahus.append(plans)
        measured = reheat_w = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if measured is None or reheat_w is None or ((terminal or truncated) and step + 1 < steps):
            raise ValueError(f"Simulator thiếu số đo tại bước {step + 1}.")
        info, response = measured
        zones = [info.zone_reward_infos[key] for key in rooms]
        airflows.append([zone.air_flow_rate for zone in zones])
        zone_temperatures.append([zone.zone_air_temperature for zone in zones])
        occ_sha.update(np.asarray([z.average_occupancy for z in zones], dtype=np.float64).tobytes())
        occupied = response.total_occupancy > 0
        in_shift = schedule.is_comfort_mode(stamp)
        energy = .2 * response.normalized_energy_cost
        carbon = .2 * response.normalized_carbon_emission
        comfort = -.6 * response.normalized_productivity_regret
        if not np.isclose(energy + carbon + comfort, -reward, atol=1e-8, rtol=1e-6):
            raise ValueError("Điểm thành phần lệch reward chính thức.")
        fan = sum(a.blower_electrical_energy_rate for a in info.air_handler_reward_infos.values())
        cool = sum(abs(a.air_conditioning_electrical_energy_rate) for a in info.air_handler_reward_infos.values())
        pump = sum(b.pump_electrical_energy_rate for b in info.boiler_reward_infos.values())
        gas = reward_function._sum_natural_gas_energy_rate(info)
        rows.append((comfort, energy, carbon, -reward, response.electricity_energy_cost,
                     response.natural_gas_energy_cost, response.carbon_emitted, fan, cool, pump, gas,
                     reheat_w, tank.supply_water_temperature_sensor, in_shift, occupied))
        if step + 1 in endpoints:
            receipts[step + 1] = (info, response)
        if (step + 1) % (288 if dev_config is None else 1440) == 0:
            print(f"{case['name']} · {label} · {step + 1}/{steps} bước.", flush=True)

    names = ("comfort", "energy", "carbon", "score", "cost_electric", "cost_gas", "carbon_kg",
             "fan_w", "cooling_w", "pump_w", "gas_w", "reheat_w", "tank_k", "in_shift", "occupied")
    trace = dict(zip(names, np.asarray(rows).T, strict=True))
    trace.update(continuous=np.asarray(continuous), discrete=np.asarray(discrete),
                 airflow=np.asarray(airflows), zone_k=np.asarray(zone_temperatures),
                 preflush=np.asarray(preflush_ahus), zone_ahu=policy.zone_ahu)
    if not all(np.isfinite(values).all() for values in trace.values()):
        raise ValueError("Trace có giá trị không hữu hạn.")
    if saved_obs:
        policy.reset()
        for idx, reading in enumerate(saved_obs):
            compare_action(check_action(policy, reading, spec, env)[0],
                           {"continuous_action": trace["continuous"][idx],
                            "discrete_action": trace["discrete"][idx]}, f"reset {label} · {idx}")
    trace["action_slots"] = {
        "sat": list(map(int, policy.sat_slot)), "static_pressure": list(map(int, policy.pressure_slot[:policy.na])),
        "recirculation": list(map(int, policy.recirc_slot)), "damper": policy.damper_slot.tolist(),
        "pump_pressure": [int(policy.pressure_slot[-1])], "water_setpoint": list(map(int, policy.water_slot)),
        "reheat_valve": policy.valve_slot.tolist(),
    }

    def correction(end, tank_reference):
        missing = max(0., tank_reference - trace["tank_k"][end - 1]) * capacity
        if not missing:
            return dict(gas_kwh=0., cost=0., carbon_kg=0., score=0.)
        info, response = receipts[end]
        (boiler,) = info.boiler_reward_infos.values()
        gas = boiler.natural_gas_heating_energy_rate
        try:
            boiler.natural_gas_heating_energy_rate = gas + missing / duration
            adjusted = reward_function.compute_reward(info)
        finally:
            boiler.natural_gas_heating_energy_rate = gas
        return dict(gas_kwh=float(missing / J_PER_KWH),
                    cost=adjusted.natural_gas_energy_cost - response.natural_gas_energy_cost,
                    carbon_kg=adjusted.carbon_emitted - response.carbon_emitted,
                    score=.2 * (adjusted.normalized_energy_cost - response.normalized_energy_cost
                                + adjusted.normalized_carbon_emission - response.normalized_carbon_emission))

    status = dict(initial_sha256=initial, occupancy_sha256=occ_sha.hexdigest(), action_sha256=action_sha.hexdigest(),
                  observation_sha256=observations.hexdigest(), steps=steps, parity_steps=steps if verifiers else 0,
                  reset_replay_steps=len(saved_obs), seconds=perf_counter() - started)
    return trace, status, correction


def action_delta(left, right, limits, start, end):
    c = np.abs(left["continuous"][start:end] - right["continuous"][start:end]) > limits["continuous_action"]
    d = left["discrete"][start:end] != right["discrete"][start:end]
    any_changed = np.any(c, axis=1) | np.any(d, axis=1)
    zone_ahu = left["zone_ahu"]
    ahus = d.shape[1] - 1

    def load(trace):
        use = slice(start, end)
        flow = trace["airflow"][use] > limits["airflow_m3_s"]
        fan = trace["fan_w"][use] > limits["fan_w"]
        air = (trace["discrete"][use, :ahus] == 1) & fan[:, None]
        air &= np.column_stack([flow[:, zone_ahu == i].any(axis=1) for i in range(ahus)])
        coil = (trace["reheat_w"][use] > limits["coil_w"]) & (trace["pump_w"][use] > limits["pump_w"])
        return air, flow, coil

    air_l, flow_l, coil_l = load(left)
    air_r, flow_r, coil_r = load(right)
    air = air_l | air_r
    water = coil_l | coil_r
    zone_load = (flow_l & air_l[:, zone_ahu]) | (flow_r & air_r[:, zone_ahu])
    slots = left["action_slots"]
    masks = {"ahu_on": d[:, :ahus] & air, "pump_on": d[:, -1:] & water[:, None]}
    for key in ("sat", "static_pressure", "recirculation"):
        masks[key] = c[:, slots[key]] & air
    masks["damper"] = c[:, slots["damper"]] & zone_load
    for key in ("pump_pressure", "water_setpoint"):
        masks[key] = c[:, slots[key]] & water[:, None]
    masks["reheat_valve"] = c[:, slots["reheat_valve"]] & water[:, None] & zone_load
    for key in ("ahu_on", "pump_on", "sat", "static_pressure", "recirculation"):
        if masks[key].shape[0] != end - start:
            raise ValueError("Số bước lệnh không khớp.")
    loaded = {k: mask.any(axis=1) for k, mask in masks.items()}
    return {"steps": end - start, "changed": int(any_changed.sum()),
            "under_load": int(np.column_stack(list(loaded.values())).any(axis=1).sum()),
            "types_under_load": {key: int(loaded[key].sum()) for key in ACTION_GROUPS}}


def metrics(trace, start, end, duration):
    part = {key: trace[key][start:end] for key in ("comfort", "energy", "carbon", "score", "cost_electric",
            "cost_gas", "carbon_kg", "fan_w", "cooling_w", "pump_w", "gas_w", "reheat_w", "in_shift",
            "occupied", "preflush")}
    shift = part["in_shift"].astype(bool)
    occupied = shift & part["occupied"].astype(bool)
    def comfort(mask):
        return float(part["comfort"][mask].mean()) if mask.any() else None

    return dict(steps=end - start, shift_steps=int(shift.sum()), occupied_steps=int(occupied.sum()),
                comfort_in_shift=comfort(shift), comfort_occupied=comfort(occupied),
                **{key + "_mean": float(part[key].mean()) for key in ("comfort", "energy", "carbon", "score")},
                **{key + "_kwh": float(part[key + "_w"].sum() * duration / J_PER_KWH)
                   for key in ("fan", "cooling", "pump", "gas", "reheat")},
                cost_currency=float(part["cost_electric"].sum() + part["cost_gas"].sum()),
                carbon_kg=float(part["carbon_kg"].sum()), score_total=float(part["score"].sum()),
                preflush_steps=int(part["preflush"].any(axis=1).sum()),
                preflush_ahu_steps=int(part["preflush"].sum()))


def paired_case(starter, case, protocol, local, downloaded, output, dev_config=None, selected=None):
    components = phase3_observer(protocol["phase3_commit"])
    base, submitted = load_baseline(local, downloaded, protocol)
    prior, receipt = load_prior(case, protocol)
    treatment = protocol["treatment_steps"] if dev_config is None else None
    policies = {"A": base, "B": candidate_factory(base, components, treatment_steps=treatment),
                "C": candidate_factory(base, components, prior, treatment)}
    disabled = candidate_factory(base, components, prior, treatment, enabled=False)
    labels = LABELS if selected is None else ("A", selected)
    pairs = PAIRS if selected is None else ((selected, "A"),)
    endpoints = protocol["endpoints"]
    results = {}
    with chdir(starter), threadpool_limits(1):
        for label in labels:
            controls = (submitted, disabled) if label == "A" else ()
            results[label] = rollout(starter, case, protocol, policies, label, endpoints, controls, dev_config)
    traces = {key: value[0] for key, value in results.items()}
    status = {key: value[1] for key, value in results.items()}
    for key in ("initial_sha256", "occupancy_sha256", "steps"):
        if len({row[key] for row in status.values()}) != 1:
            raise ValueError(f"Lượt ghép có sai lệch {key}.")
    by_endpoint = {}
    for end in endpoints:
        time_ranges = {"full": (0, end)}
        if treatment is not None:
            time_ranges.update(treatment=(0, treatment), recovery=(treatment, end))
        tank_k = {label: float(traces[label]["tank_k"][end - 1]) for label in labels}
        reference_tank = max(tank_k.values())
        values = {phase: {key: metrics(traces[key], start, stop, protocol["step_seconds"]) for key in labels}
                  for phase, (start, stop) in time_ranges.items()}
        for key in labels:
            adjust = results[key][2](end, reference_tank)
            values["full"][key]["tank_adjustment"] = adjust
            values["full"][key]["score_adjusted_mean"] = (values["full"][key]["score_total"] + adjust["score"]) / end
        comparisons = {}
        for left, right in pairs:
            comparisons[f"{left}-{right}"] = {
                "tank_gap_k": abs(tank_k[left] - tank_k[right]),
                "zone_air_end_max_k": float(np.max(np.abs(traces[left]["zone_k"][end - 1]
                                                           - traces[right]["zone_k"][end - 1]))),
                "actions": {phase: action_delta(traces[left], traces[right], protocol["thresholds"], start, stop)
                            for phase, (start, stop) in time_ranges.items()},
            }
        by_endpoint[str(end)] = {"tank_k": tank_k, "metrics": values, "pairs": comparisons}
    payload = dict(case=case["name"], start=case["start"], prior=receipt, arms=status, endpoints=by_endpoint)
    json_write(output, payload)
    print(f"Đã lưu {case['name']} · {', '.join(labels)}.", flush=True)


def summarize(rows, protocol):
    limits = protocol["thresholds"]
    recovered = lambda label, end: all(
        row["endpoints"][str(end)]["pairs"][f"{label}-A"]["tank_gap_k"] < limits["tank_k"] for row in rows)
    end = next((n for n in protocol["endpoints"] if all(recovered(label, n) for label in ("B", "C"))),
               protocol["endpoints"][-1])
    decisions = {}
    if next(row for row in rows if row["case"].endswith("/denver_6"))["endpoints"][str(end)][
            "metrics"]["treatment"]["A"]["preflush_steps"] == 0:
        raise ValueError("Đối chứng Denver chưa thực sự phát lệnh preflush.")

    def mean(label, key):
        return float(np.mean([row["endpoints"][str(end)]["metrics"]["full"][label][key] for row in rows]))

    for label in ("B", "C"):
        pairs = [(row["endpoints"][str(end)]["metrics"]["full"][label],
                  row["endpoints"][str(end)]["metrics"]["full"]["A"]) for row in rows]
        scores = ("score_mean", "score_adjusted_mean")
        comforts = ("comfort_in_shift", "comfort_occupied")
        decisions[label] = dict(
            changes_under_load=any(row["endpoints"][str(end)]["pairs"][f"{label}-A"]["actions"]["treatment"][
                                   "under_load"] > 0 for row in rows),
            improves_scores=all(mean(label, key) < mean("A", key) - limits["score_mean"] for key in scores),
            comfort=all(left[key] <= right[key] + limits["occupied_comfort_mean"]
                        for left, right in pairs for key in comforts),
            worst_case=all(left[key] <= right[key] * (1. + limits["relative_worst_case"])
                           for left, right in pairs for key in scores),
            recovery=recovered(label, end),
        )
    qualifying = [arm for arm, gates in decisions.items() if all(gates.values())]
    selected = qualifying[0] if qualifying else None
    if qualifying == ["B", "C"] and mean("C", "score_adjusted_mean") < mean("B", "score_adjusted_mean") - limits["score_mean"]:
        selected = "C"
    keys = ("score_mean", "score_adjusted_mean", "comfort_in_shift", "comfort_occupied",
            "score_total", "cost_currency", "carbon_kg")
    return {"manifest_sha256": digest(DATA / "manifest.json"), "selected": selected, "scoring_end": end,
            "decisions": decisions, "means": {label: {key: mean(label, key) for key in keys} for label in LABELS},
            "mean_deltas": {f"{l}-{r}": {key: mean(l, key) - mean(r, key) for key in keys} for l, r in PAIRS},
            "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--downloaded", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", help="Ca pilot đã khóa. Bỏ trống để tổng hợp đủ ba ca.")
    args = parser.parse_args()
    starter, output = args.starter.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    protocol = verify_protocol(starter)
    cases = {case["name"]: case for case in protocol["cases"]}
    paths = {name: output / (name.replace("/", "__") + ".json") for name in cases}
    if args.case is None:
        result = summarize([json.loads(paths[name].read_bytes()) for name in cases], protocol)
        json_write(output / "results.json", result)
        print(f"Điểm cuối {result['scoring_end']} bước · Ứng viên dev: {result['selected'] or 'dừng ở pilot'}.")
        return
    case = cases[args.case]
    for path, expected in case["inputs"].items():
        if digest(starter / path) != expected:
            raise ValueError(f"Dữ liệu ca lệch SHA-256 · {path}.")
    paired_case(starter, case, protocol, LOCAL, args.downloaded.resolve(), paths[args.case])


if __name__ == "__main__":
    main()
