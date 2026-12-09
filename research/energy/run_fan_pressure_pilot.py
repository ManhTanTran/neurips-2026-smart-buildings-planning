"""Đo pilot vòng kín v3 CMA với một ứng viên áp suất quạt trung gian."""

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
from threadpoolctl import threadpool_limits

from hvac.policies.v9_fan_pressure.policy import V9Policy
from research.energy.run_coil_hot_water_pilot import ROOT, action_bytes, check_action, notebook_policy


MANIFEST = ROOT / "experiments/energy/fan-pressure/manifest.json"
MANIFEST_SHA = "00576b6aaead5f042ac9eaf9aab07d89863b890e3ba3900eecb7e9beee1a05ae"
METRICS = ("fan_kwh", "cooling_kwh", "pump_kwh", "gas_kwh", "comfort", "energy", "carbon", "score")


class MeasuredFanPressure(V9Policy):
    """Ghi các quyết định của chốt cho phép đo cục bộ."""

    def get_action(self, obs):
        self.pressure_log = []
        return super().get_action(obs)

    def _pressure_trigger(self, group, plan, outside):
        result = super()._pressure_trigger(group, plan, outside)
        self.pre_guard = plan["pressure"], int(result.sum())
        return result

    def _dispatch(self, group, *args):
        guard_before = self.energy_cooling_guard_steps
        plan = super()._dispatch(group, *args)
        pressure, trigger_count = self.pre_guard
        self.pressure_log.append((pressure, plan["pressure"], trigger_count,
                                  self.energy_cooling_guard_steps != guard_before))
        return plan


def verify_replay(env, meta, reference, observations, run_action_sha, enabled):
    spec = env.action_spec()
    original = reference(meta, spec)
    disabled = V9Policy(meta, spec)
    disabled.USE_FAN_PRESSURE_MIDPOINT = False
    candidate = MeasuredFanPressure(meta, spec)

    def replay(compare_baseline):
        baseline_hash, candidate_hash, guard_hash = (hashlib.sha256() for _ in range(3))
        for obs in observations:
            if compare_baseline:
                expected = action_bytes(check_action(original, obs, spec, env)[0])
                actual = action_bytes(check_action(disabled, obs, spec, env)[0])
                if expected != actual:
                    raise ValueError("Tắt điểm giữa vẫn lệch lệnh notebook A.")
                for value in expected:
                    baseline_hash.update(value)
            if enabled:
                for value in action_bytes(check_action(candidate, obs, spec, env)[0]):
                    candidate_hash.update(value)
                guard_hash.update(np.asarray(candidate.pressure_log, dtype=np.float64).tobytes())
        return baseline_hash.hexdigest(), candidate_hash.hexdigest(), guard_hash.hexdigest()

    base_sha, candidate_sha, guard_sha = replay(True)
    if enabled:
        candidate.reset()
        if candidate.energy_cooling_guard_steps or candidate.cooling_pressure_saturation.any():
            raise ValueError("Reset chưa xóa trạng thái chốt Phoenix.")
        if replay(False)[1:] != (candidate_sha, guard_sha):
            raise ValueError("Reset không tái lập lệnh và chốt Phoenix.")
    if (candidate_sha if enabled else base_sha) != run_action_sha:
        raise ValueError("Replay lệch lệnh khi chạy simulator.")
    return {"steps": len(observations), "disabled_byte_match": True, "reset_match": enabled}


def verify_phoenix_trigger(meta, spec):
    """Dựng một phòng nóng và bão hòa liên tiếp để kiểm tra chốt khi trace thiếu ca kích hoạt."""
    policy = MeasuredFanPressure(meta, spec)
    group = np.array([policy.members[0][0]])
    high = np.full(1, policy.comfort[1])
    low = np.full(1, policy.comfort[0])
    temp = high + 2.
    outside = policy.comfort[1] + 8.
    policy.cooling_pressure_enabled = True
    policy.cooling_pressure_streak[group] = 1
    # Tìm tải hữu hạn làm damper bão hòa ở điểm SA lạnh nhất dưới áp suất tối đa.
    for load in np.linspace(-1000., 10000., 221):
        args = (group, temp, low, high, np.full(1, load), temp, outside, 330., np.full(1, 0.5), True)
        policy.pressure_log = []
        policy.cooling_pressure_saturation.fill(0)
        for _ in range(policy.COOL_PRESSURE_MIN_STEPS):
            plan = policy._dispatch(*args)
        pre, final, triggered, raised = policy.pressure_log[-1]
        if raised and triggered and final == plan["pressure"]:
            return {"before_pa": pre, "after_pa": final, "load_w": float(load),
                    "streak": int(policy.cooling_pressure_saturation[group][0])}
    return None


def run(config, case, manifest, reference, *, enabled, output):
    started = perf_counter()
    random.seed(manifest["global_seed"])
    np.random.seed(manifest["global_seed"])
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    meta = evaluate.create_building_meta_data(env, config.parent)
    spec = env.action_spec()
    policy = (MeasuredFanPressure if enabled else reference)(meta, spec)
    env.building._occupancy._random_state.seed(manifest["occupancy_seed"])
    obs, _ = env.reset()
    simulator = env.building.simulator
    if str(env.building.current_timestamp) != case["start"] + ":00":
        raise ValueError("Simulator khởi tạo sai ngày giờ.")
    initial_hash = hashlib.sha256(obs.tobytes() + simulator.building.temp.tobytes())
    action_hash, occupancy_hash = hashlib.sha256(), hashlib.sha256()
    duration = manifest["step_seconds"]
    steps = manifest["steps"]
    pressure_tol = manifest["thresholds"]["pressure_abs_pa"]
    levels = V9Policy.PRESSURES
    midpoints = (levels[:-1] + levels[1:]) / 2
    normalizer_names = [f"{ahu}_supply_air_static_pressure_setpoint" for ahu in policy.ahus]
    ahs = simulator.hvac.air_handler

    get_reward = env.get_reward_info_and_response
    weights = env.reward_function.weights
    measured = None

    def capture_reward():
        nonlocal measured
        measured = get_reward()
        return measured

    env.get_reward_info_and_response = capture_reward
    rows, observations, command_rows, pressure_rows, guard_rows = [], [], [], [], []
    max_pressure_error = action_seconds = 0.
    peak, occupied_peak, occupied_excess = None, None, None
    midpoint_steps = midpoint_ahu_steps = blocked_midpoints = trigger_ahu_steps = 0
    pressure_examples = {}
    guard_example = None
    for step in range(steps):
        observations.append(obs.copy())
        stamp = env.building.current_timestamp
        action_start = perf_counter()
        raw_action = policy.get_action(obs)
        action_seconds += perf_counter() - action_start
        if not all(space.contains(raw_action[key]) for key, space in spec.items()):
            raise ValueError(f"Lệnh ngoài action spec tại bước {step + 1}.")
        if policy.stats.get("guarded_steps") or policy.sense_dead:
            raise ValueError(f"Policy rơi vào nhánh ngoại lệ tại bước {step + 1}.")
        for value in action_bytes(raw_action):
            action_hash.update(value)

        commands = [float(env.action_normalizers[name].setpoint_value(raw_action["continuous_action"][slot]))
                    for name, slot in zip(normalizer_names, policy.pressure_slot[:policy.na], strict=True)]
        measured = None
        obs, reward, terminal, truncated, _ = env.step(raw_action)
        if measured is None or ((terminal or truncated) and step + 1 < steps):
            raise ValueError(f"Simulator kết thúc sớm hoặc thiếu số đo tại bước {step + 1}.")
        elapsed = (env.building.current_timestamp - stamp).total_seconds()
        if elapsed != duration:
            raise ValueError(f"Bước simulator dài {elapsed} giây, khác manifest.")
        actual = [ahs.get_observation(name, env.building.current_timestamp) for name in normalizer_names]
        command_rows.append(commands)
        pressure_rows.append(actual)
        if enabled:
            guard_rows.append(policy.pressure_log)
            step_has_midpoint = False
            for i, (pre, final, trigger_count, raised) in enumerate(policy.pressure_log):
                trigger_ahu_steps += trigger_count > 0
                pre_is_midpoint = pre in midpoints
                blocked_midpoints += pre_is_midpoint and raised
                if raised:
                    if trigger_count == 0 or final < min(levels[-1], pre * policy.COOL_PRESSURE_FACTOR):
                        raise ValueError("Lệnh tăng áp không tuân thủ chốt Phoenix.")
                    if guard_example is None:
                        guard_example = {"timestamp": str(stamp), "ahu": policy.ahus[i],
                                         "before_pa": pre, "after_pa": final, "received_pa": actual[i],
                                         "hot_saturated_zones": trigger_count}
                if not raw_action["discrete_action"][i]:
                    continue
                error = max(abs(commands[i] - final), abs(actual[i] - final))
                max_pressure_error = max(max_pressure_error, error)
                if error > pressure_tol:
                    raise ValueError(f"Áp suất sau mã hóa hoặc tới AHU lệch {error:.6g} Pa tại bước {step + 1}.")
                if final in midpoints:
                    step_has_midpoint = True
                    midpoint_ahu_steps += 1
                    pressure_examples.setdefault(str(final), {"step": step + 1, "encoded_pa": commands[i],
                                                               "received_pa": actual[i], "ahu": policy.ahus[i]})
            midpoint_steps += step_has_midpoint

        info, response = measured
        comfort = -weights["productivity_weight"] * response.normalized_productivity_regret
        energy = weights["energy_cost_weight"] * response.normalized_energy_cost
        carbon = weights["carbon_emission_weight"] * response.normalized_carbon_emission
        if not np.isclose(comfort + energy + carbon, -reward, atol=1e-8, rtol=1e-6):
            raise ValueError("Điểm thành phần không khớp điểm simulator.")
        ahus = info.air_handler_reward_infos.values()
        boilers = info.boiler_reward_infos.values()
        fan = sum(a.blower_electrical_energy_rate for a in ahus)
        cooling = sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahus)
        pump = sum(b.pump_electrical_energy_rate for b in boilers)
        gas = env.reward_function._sum_natural_gas_energy_rate(info)
        if not np.isclose(fan + cooling + pump, env.reward_function._sum_electricity_energy_rate(info)):
            raise ValueError("Điện thành phần chưa bao phủ điện simulator.")
        rows.append((fan, cooling, pump, gas, comfort, energy, carbon, -reward))

        for zone, data in sorted(info.zone_reward_infos.items()):
            occupancy_hash.update(np.float64(data.average_occupancy).tobytes())
            temp = float(data.zone_air_temperature)
            excess = max(0., temp - data.cooling_setpoint_temperature)
            entry = {"zone": zone, "timestamp": str(env.building.current_timestamp), "temperature_k": temp,
                     "cooling_setpoint_k": data.cooling_setpoint_temperature, "excess_k": excess}
            if peak is None or temp > peak["temperature_k"]:
                peak = entry
            if data.average_occupancy > 0:
                if occupied_peak is None or temp > occupied_peak["temperature_k"]:
                    occupied_peak = entry
                if occupied_excess is None or excess > occupied_excess["excess_k"]:
                    occupied_excess = entry
        if (step + 1) % 288 == 0:
            print(f"{case['name']} · {'B' if enabled else 'A'} · {step + 1}/{steps} bước.", flush=True)

    rows = np.array(rows)
    if not np.isfinite(rows).all() or occupied_peak is None:
        raise ValueError("Thiếu số đo hữu hạn hoặc thiếu phòng có người.")
    values = np.concatenate((rows[:, :4].sum(axis=0) * (duration / 3.6e6), rows[:, 4:].mean(axis=0)))
    observations = np.asarray(observations)
    replay = verify_replay(env, meta, reference, observations, action_hash.hexdigest(), enabled)
    guard_steps = getattr(policy, "energy_cooling_guard_steps", 0)
    controlled_guard = None
    if enabled and case["name"].endswith("/phoenix_4") and guard_steps == 0:
        controlled_guard = verify_phoenix_trigger(meta, spec)
    np.savez_compressed(output, observations=observations, measured=rows,
                        commanded_pa=np.array(command_rows), applied_pa=np.array(pressure_rows),
                        guard_log=np.asarray(guard_rows))
    return dict(zip(METRICS, values, strict=True),
                initial_sha256=initial_hash.hexdigest(), occupancy_sha256=occupancy_hash.hexdigest(),
                action_sha256=action_hash.hexdigest(), start=case["start"], end=str(env.building.current_timestamp),
                midpoint_steps=midpoint_steps, midpoint_ahu_steps=midpoint_ahu_steps,
                max_pressure_error_pa=max_pressure_error, pressure_examples=pressure_examples,
                phoenix_guard_ahu_steps=guard_steps,
                phoenix_trigger_ahu_steps=trigger_ahu_steps, phoenix_blocked_midpoints=blocked_midpoints,
                phoenix_guard_example=guard_example, phoenix_controlled_trigger=controlled_guard,
                hottest_room=peak, hottest_occupied_room=occupied_peak, max_occupied_upper_excess=occupied_excess,
                elapsed_seconds=perf_counter() - started, action_ms_per_step=action_seconds * 1000 / steps,
                replay=replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True, help="Bản checkout starter-kit để đọc.")
    parser.add_argument("--output", type=Path, required=True, help="Thư mục mới cho kết quả và trace.")
    args = parser.parse_args()
    starter, output = args.starter.resolve(), args.output.resolve()
    payload = MANIFEST.read_bytes()
    if hashlib.sha256(payload).hexdigest() != MANIFEST_SHA:
        raise ValueError("Manifest đã lệch SHA-256 khóa trước pilot.")
    manifest = json.loads(payload)
    notebook = ROOT / manifest["baseline"]["notebook"]
    if hashlib.sha256(notebook.read_bytes()).hexdigest() != manifest["baseline"]["sha256"]:
        raise ValueError("Notebook đối chứng đã lệch SHA-256.")
    starter_commit = subprocess.check_output(["git", "-C", str(starter), "rev-parse", "HEAD"], text=True).strip()
    if starter_commit != manifest["starter_commit"]:
        raise ValueError("Starter-kit khác commit đã khóa.")
    reference = notebook_policy(notebook)
    output.mkdir(parents=True, exist_ok=False)
    pairs = []
    with chdir(starter), threadpool_limits(1):
        for case in manifest["cases"]:
            config = starter / "smart_buildings/training_scenarios" / case["name"] / "config.gin"
            tag = config.parent.name
            a = run(config, case, manifest, reference, enabled=False, output=output / f"{tag}-v3.npz")
            gc.collect()
            b = run(config, case, manifest, reference, enabled=True, output=output / f"{tag}-midpoint.npz")
            for field in ("initial_sha256", "occupancy_sha256", "end"):
                if a[field] != b[field]:
                    raise ValueError(f"Hai nhánh lệch {field} tại {case['name']}.")
            pairs.append({"case": case["name"], "a": a, "b": b,
                          "delta": {metric: b[metric] - a[metric] for metric in METRICS}})
            print(f"Đã đo xong cặp {case['name']}.", flush=True)
            gc.collect()

    averages = {metric: float(np.mean([pair["delta"][metric] for pair in pairs])) for metric in METRICS}
    limits = manifest["thresholds"]
    phoenix = pairs[-1]["b"]
    checks = dict(
        applied_midpoint=any(pair["b"]["midpoint_ahu_steps"] > 0 for pair in pairs),
        fan=averages["fan_kwh"] < -limits["fan_kwh"],
        score=averages["score"] < -limits["score_abs_mean"],
        comfort=all(pair["delta"]["comfort"] <= limits["comfort_abs_mean"] for pair in pairs),
        phoenix_guard=phoenix["phoenix_guard_ahu_steps"] > 0 or phoenix["phoenix_controlled_trigger"] is not None)
    result = {"manifest_sha256": MANIFEST_SHA, "seed": manifest["occupancy_seed"], "steps": manifest["steps"],
              "pairs": pairs, "mean_delta": averages, "checks": checks, "passed": all(checks.values())}
    (output / "results.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                                         encoding="utf-8", newline="\n")
    print(f"Pilot {'đạt' if result['passed'] else 'không đạt'}. Kết quả tại {output / 'results.json'}.", flush=True)


if __name__ == "__main__":
    main()
