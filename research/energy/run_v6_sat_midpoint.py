"""Tái lập trace v6 thật và đối chiếu lệnh SAT sau preflush trên cùng quan sát."""

import argparse
from contextlib import chdir
from datetime import datetime, timedelta
from hashlib import sha256
import json
import logging
from pathlib import Path

import numpy as np
from smart_buildings.smart_control.simulator.smart_device import RunStatus
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_policy import ROOT, digest
from research.energy.preflush_coil_rollout import make_env
from research.energy.run_coil_hot_water_pilot import action_bytes, check_action, notebook_policy
from research.energy.run_preflush_coil_pilot import verify_inputs
from research.energy.v6_sat_midpoint_policy import SatAfterPreflush, issued_preflush
from research.energy.world_model_preflush.run import fingerprint, native_metrics, reduce_priority, save_json

EXPERIMENT = ROOT / "experiments/energy/v6-sat-midpoint"
SCREEN = EXPERIMENT / "screen-manifest.json"
SAT = "supply_air_temperature_setpoint"
PRESSURE = "supply_air_static_pressure_setpoint"
RECIRC = "recirculation_percentage_command"
DAMPER = "supply_air_damper_percentage_command"
VALVE = "reheat_valve_percentage_command"


def load_policies(protocol):
    artifact = protocol["baseline"]
    path = ROOT / artifact["path"]
    if digest(path) != artifact["sha256"]:
        raise ValueError("Notebook v6 Rule lệch SHA-256 của bản nộp.")
    reference = notebook_policy(path)

    class Candidate(SatAfterPreflush, reference):
        SAT_POST_OPEN_STEPS = protocol["post_open_steps"]

    return reference, Candidate


def command_fields(env, policy):
    continuous = [name for _, name in env._device_action_tuples if "run_command" not in name]
    discrete = [name for _, name in env._device_action_tuples if "run_command" in name]
    slots = list(zip(policy.sat_slot, policy.pressure_slot[:policy.na], policy.recirc_slot, strict=True))
    for idx, (name, indices) in enumerate(zip(policy.ahus, slots, strict=True)):
        if ([continuous[i] for i in indices] != [f"{name}_{x}" for x in (SAT, PRESSURE, RECIRC)]
                or discrete[idx] != f"{name}_supervisor_run_command"):
            raise ValueError(f"Thứ tự lệnh AHU của v6 và simulator lệch ở {name}.")
    return slots


def meter(env, ahus, action, slots, stamp, info):
    sim = env.building.simulator
    now = env.building.current_timestamp
    if (now - stamp != timedelta(seconds=sim.time_step_sec)
            or info.start_timestamp.seconds != int(now.timestamp())):
        raise ValueError("Lệnh và mẫu tải không cùng bước thực thi của simulator.")
    outside = sim._weather_controller.get_current_temp(now)
    returns = sim._recirculation_temps(sim.building.get_zone_average_temps())
    flow_and_cooling = []
    for index, (name, fields) in enumerate(zip(ahus, slots, strict=True)):
        ahu = ahus[name]
        run = int(ahu.run_command == RunStatus.ON)
        command = action["continuous_action"]
        normalized = [
            env.action_normalizers[f"{name}_{field}"].setpoint_value(command[slot])
            for field, slot in zip((SAT, PRESSURE, RECIRC), fields, strict=True)
        ]
        applied = [ahu.supply_air_temperature_setpoint, ahu.supply_air_static_pressure_setpoint,
                   ahu.recirculation]
        if run != int(action["discrete_action"][index]) or not np.allclose(applied, normalized, atol=1e-4, rtol=0):
            raise ValueError(f"Lệnh native chưa khớp thiết bị {name} ở {stamp}.")
        power = -ahu.compute_cooling_electrical_energy_rate(returns[ahu.device_id()], outside)
        flow_and_cooling.append((run, ahu.air_flow_rate, power))
    aggregate = -sum(row.air_conditioning_electrical_energy_rate
                     for row in info.air_handler_reward_infos.values())
    if not np.isclose(sum(row[2] for row in flow_and_cooling), aggregate, atol=1e-5):
        raise ValueError("Điện lạnh từng AHU cộng lại lệch meter chính thức.")
    return flow_and_cooling


def rollout(starter, case, protocol, policy_type, steps, *, disable_at=None, thermal=False, initial_reference=None):
    env, meta, spec = make_env(starter, case, protocol)
    policy = policy_type(meta, spec)
    obs, _ = env.reset(seed=protocol["global_seed"])
    sim = env.building.simulator
    start = datetime.fromisoformat(case["start"])
    step_seconds = protocol["step_seconds"]
    delta = timedelta(seconds=step_seconds)
    if env.building.current_timestamp != start or sim.time_step_sec != step_seconds:
        raise ValueError("Mốc bắt đầu hoặc độ dài bước lệch manifest.")
    slots = command_fields(env, policy)
    ahus = {ahu.device_id(): ahu for ahu in sim.hvac.air_handler.ahus}
    ahus = {name: ahus[name] for name in policy.ahus}
    initial_policy = policy if initial_reference is None else initial_reference(meta, spec)
    initial = fingerprint(obs, initial_policy, sim, env.building._occupancy)
    captured = None
    get_reward = env.get_reward_info_and_response

    def capture():
        nonlocal captured
        captured = get_reward()
        return captured

    env.get_reward_info_and_response = capture
    trace = {name: [] for name in ("observation", "continuous", "discrete", "preflush", "loads",
                                  "metrics", "air_k", "people", "degree_people", "tank_k", "in_shift")}
    if thermal:
        n_mass = sim._solver.interior_mass_temp.size
        trace["mass_k"] = np.empty((steps, n_mass), dtype=np.float32)
    zone_keys = None
    for step in range(steps):
        if step == disable_at:
            policy.SAT_MIDPOINT_ENABLED = False
        stamp = start + step * delta
        if env.building.current_timestamp != stamp:
            raise ValueError(f"Đồng hồ simulator lệch tại bước {step}.")
        action = check_action(policy, obs.copy(), spec, env)[0]
        trace["observation"].append(obs.copy())
        trace["continuous"].append(action["continuous_action"].copy())
        trace["discrete"].append(action["discrete_action"].copy())
        active = np.zeros(policy.na, dtype=bool)
        active[list(issued_preflush(policy, action))] = True
        trace["preflush"].append(active)
        trace["in_shift"].append(sim.hvac.schedule.is_comfort_mode(env.building.current_timestamp))
        captured = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if captured is None or terminal or truncated or not np.isfinite(reward):
            raise ValueError(f"Simulator từ chối lệnh hoặc thiếu reward tại bước {step}.")
        info, response = captured
        if zone_keys is None:
            zone_keys = sorted(info.zone_reward_infos)
        metrics, degree, air, people = native_metrics(info, response, env, reward, zone_keys)
        loads = meter(env, ahus, action, slots, stamp, info)
        if any(active[idx] and (load[1] <= 0 or load[2] > protocol["minimum_cooling_w"])
               for idx, load in enumerate(loads)):
            raise ValueError(f"Mẫu gió ngoài preflush bất thường ở bước {step}.")
        for key, value in (("loads", loads), ("metrics", metrics), ("air_k", air), ("people", people),
                           ("degree_people", degree), ("tank_k", sim.hvac.hot_water_system.supply_water_temperature_sensor)):
            trace[key].append(value)
        if thermal:
            trace["mass_k"][step] = sim._solver.interior_mass_temp
        if (step + 1) % 288 == 0:
            print(f"{case['id']} · {policy_type.__name__} · {step + 1}/{steps} bước", flush=True)
    trace = {key: np.asarray(value) for key, value in trace.items()}
    return trace, dict(initial_hash=initial, ahus=list(ahus), zones=zone_keys,
                       action_names=list(env.action_names)), env, meta, spec


def signature(action, policy, index):
    group = policy.members[index]
    slots = [policy.sat_slot[index], policy.pressure_slot[index], policy.recirc_slot[index],
             *policy.damper_slot[group], *policy.valve_slot[group]]
    return action["continuous_action"][slots]


def sample(env, policy, action, index):
    name = policy.ahus[index]
    sat, pressure, recirc, *zones = signature(action, policy, index)
    n_zones = policy.members[index].size
    damper = np.array(zones[:n_zones])
    valve = np.array(zones[n_zones:])
    native = env.action_normalizers
    return dict(run=int(action["discrete_action"][index]),
                sat_k=float(native[f"{name}_{SAT}"].setpoint_value(sat)),
                pressure_pa=float(native[f"{name}_{PRESSURE}"].setpoint_value(pressure)),
                recirc=float(native[f"{name}_{RECIRC}"].setpoint_value(recirc)),
                damper_norm=[float(damper.min()), float(damper.max())],
                valve_norm=[float(valve.min()), float(valve.max())])


def verify_replay(case, protocol, trace, env, meta, spec, reference, candidate, *, disable_at=None):
    original = reference(meta, spec)
    modified = candidate(meta, spec)
    disabled = candidate(meta, spec)
    disabled.SAT_MIDPOINT_ENABLED = False
    changes, samples = [], {}
    checksum_a, checksum_b = sha256(), sha256()
    start = datetime.fromisoformat(case["start"])
    end_at = np.zeros(original.na, dtype=int)
    for step, obs in enumerate(trace["observation"]):
        if step == disable_at:
            modified.SAT_MIDPOINT_ENABLED = False
        actual = {"continuous_action": trace["continuous"][step], "discrete_action": trace["discrete"][step]}
        action_a, action_b, off = (check_action(p, obs.copy(), spec, env)[0]
                                   for p in (original, modified, disabled))
        if action_bytes(actual) != action_bytes(action_a) or action_bytes(actual) != action_bytes(off):
            raise ValueError(f"Replay A hoặc B tắt lệch trace v6 tại bước {step}.")
        checksum_a.update(b"".join(action_bytes(action_a)))
        checksum_b.update(b"".join(action_bytes(action_b)))
        stamp = start + timedelta(seconds=step * protocol["step_seconds"])
        end = stamp.replace(hour=9, minute=0) - start
        until_nine = int(end.total_seconds() // protocol["step_seconds"])
        for index, name in enumerate(original.ahus):
            preflush = bool(trace["preflush"][step, index])
            in_window = step < end_at[index] and not preflush and (disable_at is None or step < disable_at)
            if preflush:
                end_at[index] = until_nine
            a = signature(action_a, original, index)
            b = signature(action_b, modified, index)
            change = bool(np.any(a != b) or action_a["discrete_action"][index] != action_b["discrete_action"][index])
            run, flow, cooling_w = trace["loads"][step, index]
            under_load = run == 1 and flow > protocol["minimum_flow_m3_s"] and cooling_w > protocol["minimum_cooling_w"]
            sat_k = sample(env, modified, action_b, index)["sat_k"] if in_window and change else None
            uses_midpoint = bool(sat_k is not None and a[0] != b[0]
                                 and np.isclose(modified.sat_midpoints, sat_k, atol=1e-4, rtol=0).any())
            changes.append((preflush, in_window, in_window and under_load, in_window and change,
                            in_window and under_load and change, in_window and under_load and a[0] != b[0],
                            in_window and under_load and uses_midpoint))
            if in_window and under_load and change:
                examples = samples.setdefault(name, [])
                if len(examples) < 3:
                    examples.append(dict(step=step, time=stamp.isoformat(sep=" "), flow_m3_s=flow,
                                         cooling_w=cooling_w, midpoint=uses_midpoint,
                                         A=sample(env, original, action_a, index),
                                         B=sample(env, modified, action_b, index)))
    modified.reset()
    modified.SAT_MIDPOINT_ENABLED = True
    after_reset = sha256()
    for step, obs in enumerate(trace["observation"]):
        if step == disable_at:
            modified.SAT_MIDPOINT_ENABLED = False
        after_reset.update(b"".join(action_bytes(check_action(modified, obs.copy(), spec, env)[0])))
    if after_reset.digest() != checksum_b.digest():
        raise ValueError("Reset B không tái lập chuỗi lệnh từng byte.")
    column_names = ("preflush", "window", "under_load", "changed", "changed_under_load",
                    "sat_changed_under_load", "midpoint_under_load")
    events = np.asarray(changes).reshape(len(trace["observation"]), original.na, len(column_names))
    per_ahu = events.sum(axis=0)
    counts = {name: dict(zip(column_names, row.tolist(), strict=True))
              for name, row in zip(original.ahus, per_ahu, strict=True)}
    steps = dict(zip(column_names, events.any(axis=1).sum(axis=0).tolist(), strict=True))
    return dict(steps=steps, by_ahu=counts, examples=samples,
                v6_byte_parity=True, disabled_byte_parity=True, reset_byte_parity=True,
                action_a_sha256=checksum_a.hexdigest(), action_b_sha256=checksum_b.hexdigest())


def screen(starter, protocol, output):
    reference, candidate = load_policies(protocol)
    summaries = []
    for case in protocol["cases"]:
        verify_inputs(starter, case, protocol)
        trace, meta, env, public_meta, spec = rollout(starter, case, protocol, reference, protocol["screen_steps"])
        result = verify_replay(case, protocol, trace, env, public_meta, spec, reference, candidate)
        path = output / f"screen-{case['id']}.npz"
        np.savez_compressed(path, **trace)
        row = dict(case=case, trace_sha256=digest(path), **meta, **result)
        summaries.append(row)
        save_json(output / f"screen-{case['id']}.json", row)
        print(f"{case['id']} · {result['steps']['changed_under_load']} bước đổi lệnh dưới tải lạnh.", flush=True)
    save_json(output / "screen-results.json", dict(
        manifest_sha256=digest(SCREEN), cases=summaries,
        proceed=any(row["steps"]["changed_under_load"] for row in summaries)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(SCREEN.read_text(encoding="utf-8"))
    starter, output = args.starter.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    reduce_priority()
    logging.basicConfig(level=logging.ERROR)
    with chdir(starter), threadpool_limits(1):
        screen(starter, protocol, output)


if __name__ == "__main__":
    main()
