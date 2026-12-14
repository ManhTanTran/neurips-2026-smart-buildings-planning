"""Ghi công suất từng thiết bị và từng thành phần reward của một controller theo từng bước."""

import argparse
from contextlib import chdir
import hashlib
from pathlib import Path
import random
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
OUTPUT = ROOT / "experiments/energy/breakdown"


def run(config, steps, seed, policy_type=None, observe=None, record=None):
    from smart_buildings import evaluate

    if policy_type is None:
        from research.occupancy.base_policy import ColdTankPolicy

        policy_type = ColdTankPolicy

    if seed == 17321:
        raise ValueError("Không dùng seed người công khai khi chấm.")
    config = Path(config).resolve()
    started = perf_counter()
    actions, occupancy = hashlib.sha256(), hashlib.sha256()
    random.seed(1701)
    np.random.seed(1701)
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        policy = policy_type(meta, spec)
        env.building._occupancy._random_state.seed(seed)
        obs, _ = env.reset()
        initial_sha = hashlib.sha256(obs.tobytes()).hexdigest()
        original_reward = env.get_reward_info_and_response
        measured = None

        def capture_reward():
            nonlocal measured
            measured = original_reward()
            return measured

        # Dùng chính phản hồi mà env.step đã chấm và không gọi simulator lần hai.
        env.get_reward_info_and_response = capture_reward
        rows = []
        for step in range(steps):
            stamp = env.building.current_timestamp
            action = evaluate.validate_action(policy.get_action(obs), spec)
            for value in action.values():
                actions.update(value.tobytes())
            measured = None
            obs, reward, terminal, truncated, _ = env.step(action)
            if measured is None or ((terminal or truncated) and step + 1 < steps):
                raise ValueError(f"Simulator kết thúc hoặc thiếu phản hồi ở bước {step + 1}/{steps}.")
            info, resp = measured
            parts = (-0.6 * resp.normalized_productivity_regret, 0.2 * resp.normalized_energy_cost,
                     0.2 * resp.normalized_carbon_emission)
            if not np.isclose(sum(parts), -reward, atol=1.e-8, rtol=1.e-6):
                raise ValueError(f"Điểm thành phần không khớp reward tại bước {step + 1}.")
            ahu = info.air_handler_reward_infos.values()
            boiler = info.boiler_reward_infos.values()
            zones = list(info.zone_reward_infos.values())
            dev = [max(0., z.zone_air_temperature - z.cooling_setpoint_temperature,
                       z.heating_setpoint_temperature - z.zone_air_temperature) for z in zones]
            occ = [z.average_occupancy for z in zones]
            rows.append((stamp.hour + stamp.minute / 60, stamp.dayofweek,
                         sum(a.blower_electrical_energy_rate for a in ahu),
                         sum(abs(a.air_conditioning_electrical_energy_rate) for a in ahu),
                         sum(b.pump_electrical_energy_rate for b in boiler),
                         sum(b.natural_gas_heating_energy_rate for b in boiler),
                         *parts, float(np.dot(dev, occ)), sum(occ),
                         float(np.mean([z.zone_air_temperature for z in zones])), -reward))
            occupancy.update(np.float64(resp.total_occupancy).tobytes())
            if record:
                record(env, policy, stamp, action, info, resp)
            if observe:
                observe(env, policy, step)
    names = ("hour", "weekday", "fan_w", "cooling_w", "pump_w", "gas_w", "comfort", "energy", "carbon",
             "deviation_people", "people", "mean_zone_k", "score")
    diagnostics = getattr(policy, "experiment_diagnostics", lambda: {})()
    summary = dict(rate_e=env.reward_function._max_electricity_rate, rate_g=env.reward_function._max_natural_gas_rate,
                   initial_sha=initial_sha, action_sha=actions.hexdigest(), occupancy_sha=occupancy.hexdigest(),
                   seconds=perf_counter() - started, seed=seed, steps=steps,
                   policy_diagnostics=str(diagnostics))
    return dict(zip(names, np.array(rows).T, strict=True)), summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("--steps", type=int, default=1440)
    parser.add_argument("--seed", type=int, default=72001)
    parser.add_argument("--policy", default="cold_tank", help="cold_tank hoặc module:Class")
    args = parser.parse_args()
    policy = None
    if args.policy != "cold_tank":
        import importlib

        module, name = args.policy.split(":")
        policy = getattr(importlib.import_module(module), name)
    data, scale = run(STARTER / "smart_buildings/training_scenarios" / args.case / "config.gin", args.steps, args.seed,
                      policy)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tag = "" if args.policy == "cold_tank" else "-" + name
    np.savez(OUTPUT / f"{args.case.replace('/', '__')}{tag}.npz", **data, **scale)
    print(f"Đã chấm {args.case}, {args.steps} bước, seed {args.seed}.", flush=True)
