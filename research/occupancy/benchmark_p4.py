"""Chấm ColdTank và bốn mức nới trên năm khí hậu, với hai seed người mới."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import hashlib
import json
import random
import subprocess
import sys

import numpy as np

from .base_policy import ROOT, STARTER, ColdTankPolicy
from .benchmark_p0 import SCENARIOS, write_json
from .compare_online import CASES
from .expand_p3 import sha256
from .make_dataset import MIB, memory_available, wait_for_memory
from .occupancy_policy import GuardedOccupancyPolicy
from .rollout import OUTPUT, chdir
from .train_online import OUTPUT as ONLINE


RESULTS = OUTPUT / "p4" / "paired"
MODEL = ONLINE / "models.joblib"
ARMS = ("base", "1.5", "1", "3", "standby")
SEEDS = (71002, 71003)
STEPS = 2016
RAM_PER_WORKER = 1400 * MIB
RAM_RESERVE = 768 * MIB


def result_path(case, seed, arm):
    return RESULTS / f"{case.replace('/', '__')}-{seed}-{arm}.json"


def fingerprint(case, model_hash):
    inputs = [sha256(path) for path in sorted((SCENARIOS / case).iterdir()) if path.is_file()]
    sources = ("base_policy.py", "benchmark_p4.py", "features.py", "occupancy_policy.py", "online.py")
    inputs.extend(sha256(ROOT / "research" / "occupancy" / name) for name in sources)
    inputs.append(model_hash)
    return hashlib.sha256("".join(inputs).encode("ascii")).hexdigest()


def simulate(case, seed, arm, steps=STEPS):
    from joblib import load
    from smart_buildings import evaluate

    random.seed(1701)
    np.random.seed(1701)
    directory = SCENARIOS / case
    model_hash = sha256(MODEL)
    source_hash = fingerprint(case, model_hash)
    components = np.zeros(3)
    occupancy = hashlib.sha256()
    actions = hashlib.sha256()
    score = 0.0
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(directory / "config.gin")
        env.metrics_path = None
        env._occupancy_normalization_constant = 125.0
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, directory)
        if arm == "base":
            policy = ColdTankPolicy(meta, spec)
            disabled = GuardedOccupancyPolicy(meta, spec)
        else:
            class Candidate(GuardedOccupancyPolicy):
                MODELS = load(MODEL)
                SETBACK_K = None if arm == "standby" else float(arm)

            policy = Candidate(meta, spec)
            disabled = None

        reward_and_response = env.get_reward_info_and_response
        latest = None

        def read_reward():
            nonlocal latest
            result = reward_and_response()
            latest = result[1]
            return result

        env.get_reward_info_and_response = read_reward
        env.building._occupancy._random_state.seed(seed)
        obs, _ = env.reset()
        initial_sha = hashlib.sha256(obs.tobytes()).hexdigest()
        start = env.building.current_timestamp
        for step in range(steps):
            action = evaluate.validate_action(policy.get_action(obs), spec)
            if disabled is not None:
                fallback = evaluate.validate_action(disabled.get_action(obs), spec)
                if action.keys() != fallback.keys() or any(
                        value.dtype != fallback[key].dtype or value.tobytes() != fallback[key].tobytes()
                        for key, value in action.items()):
                    raise ValueError(f"Tắt mô hình không tái tạo ColdTank ở {case}, bước {step}.")
            for value in action.values():
                actions.update(value.tobytes())
            latest = None
            obs, reward, terminal, truncated, _ = env.step(action)
            parts = np.array((-.6 * latest.normalized_productivity_regret, .2 * latest.normalized_energy_cost,
                              .2 * latest.normalized_carbon_emission))
            if not np.isclose(parts.sum(), -reward, atol=1.e-8, rtol=1.e-6):
                raise ValueError(f"Tiện nghi, năng lượng và carbon không khớp điểm ở bước {step}.")
            if (terminal or truncated) and step + 1 < steps:
                raise ValueError(f"Mô phỏng kết thúc trước {steps} bước.")
            components += parts
            score -= float(reward)
            occupancy.update(np.float64(latest.total_occupancy).tobytes())
        if (env.building.current_timestamp - start).total_seconds() != 300 * steps:
            raise ValueError("Thời gian mô phỏng không khớp số bước.")

    return dict(case=case, seed=seed, arm=arm, steps=steps, fingerprint=source_hash, model_sha256=model_hash,
                initial_sha=initial_sha, occupancy_sha=occupancy.hexdigest(), action_sha=actions.hexdigest(),
                score=score / steps, comfort=components[0] / steps, energy=components[1] / steps,
                carbon=components[2] / steps, fallback_steps=steps if disabled is not None else 0,
                chosen_room_steps=getattr(policy, "chosen_steps", 0),
                disabled_reason=getattr(policy, "disabled_reason", None))


def collate(pairs, arms):
    groups = {arm: [] for arm in arms}
    combinations = []
    for case, seed in pairs:
        base = json.loads(result_path(case, seed, "base").read_text(encoding="utf-8"))
        for arm in arms:
            row = json.loads(result_path(case, seed, arm).read_text(encoding="utf-8"))
            if any(row[key] != base[key] for key in ("steps", "initial_sha", "occupancy_sha")):
                raise ValueError(f"Nhánh {arm} không khớp ColdTank ở {case}, seed {seed}.")
            differences = dict(change=row["score"] / base["score"] - 1.,
                               comfort=row["comfort"] - base["comfort"],
                               energy=row["energy"] - base["energy"],
                               carbon=row["carbon"] - base["carbon"])
            groups[arm].append(differences)
            combinations.append(dict(base=base, candidate=row, **differences))
    summary = {}
    for arm, rows in groups.items():
        values = {key: float(np.mean([row[key] for row in rows])) for key in rows[0]}
        savings = -(values["energy"] + values["carbon"])
        share = max(values["comfort"], 0.0) / savings if savings > 0 else None
        values.update(savings=savings, comfort_share=share,
                      passed=values["change"] <= -.01 and share is not None and share <= .25)
        summary[arm] = values
        print(f"Mức {arm}: đổi điểm trung bình {values['change']:+.3%}, qua P4: {values['passed']}.", flush=True)
    write_json(RESULTS.parent / "summary.json", dict(summary=summary, pairs=combinations))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arms", nargs="+", choices=ARMS[1:], default=ARMS[1:])
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    parser.add_argument("--worker", nargs=3, metavar=("CASE", "SEED", "ARM"))
    parser.add_argument("--smoke", type=int)
    args = parser.parse_args()
    if args.worker:
        case, seed, arm = args.worker
        row = simulate(case, int(seed), arm, args.smoke or STEPS)
        if args.smoke:
            print(json.dumps(row, ensure_ascii=False), flush=True)
        else:
            write_json(result_path(case, int(seed), arm), row)
        return
    pairs = [(cases[0], seed) for cases in CASES.values() for seed in SEEDS]
    model_hash = sha256(MODEL)
    hashes = {case: fingerprint(case, model_hash) for case, _ in pairs}
    pending = []
    for arm in ("base", *args.arms):
        for case, seed in pairs:
            path = result_path(case, seed, arm)
            if path.is_file():
                row = json.loads(path.read_text(encoding="utf-8"))
                if row.get("fingerprint") == hashes[case] and row.get("steps") == STEPS:
                    continue
            pending.append((case, seed, arm))
    RESULTS.mkdir(parents=True, exist_ok=True)
    print(f"Còn {len(pending)} lượt cần chạy.", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        active = {}
        while pending or active:
            required = RAM_RESERVE + RAM_PER_WORKER
            if pending and not active:
                wait_for_memory(required)
            if pending and len(active) < args.workers and memory_available() >= required:
                case, seed, arm = pending.pop(0)
                command = [sys.executable, "-X", "utf8", "-m", __spec__.name,
                           "--worker", case, str(seed), arm]
                active[pool.submit(subprocess.run, command, cwd=ROOT, check=True)] = (case, seed, arm)
                print(f"Đang chạy {case}, seed {seed}, mức {arm}.", flush=True)
            if active:
                done, _ = wait(active, timeout=8, return_when=FIRST_COMPLETED)
                for future in done:
                    future.result()
                    case, seed, arm = active.pop(future)
                    print(f"Đã lưu {case}, seed {seed}, mức {arm}.", flush=True)
    collate(pairs, args.arms)


if __name__ == "__main__":
    main()
