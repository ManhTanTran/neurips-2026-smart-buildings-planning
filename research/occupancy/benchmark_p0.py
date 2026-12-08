"""Chấm P0 theo cặp và lưu từng lượt để có thể chạy tiếp."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import NamedTemporaryFile

import numpy as np

from .base_policy import ColdTankPolicy, ROOT, STARTER, SaturatedHotLoopPolicy

SCENARIOS = STARTER / "smart_buildings/training_scenarios"
OUTPUT = ROOT / "experiments/occupancy/p0"
CASES = tuple(f"building_train_{building}/{climate}" for building, climates in (
    (8, ("atlanta_1", "denver_6", "fairbanks_8", "phoenix_4", "singapore_7")),
    (7, ("atlanta_8", "denver_5", "fairbanks_7", "phoenix_3", "singapore_6")),
) for climate in climates)
POLICIES = {"hot_loop": SaturatedHotLoopPolicy, "cold_tank": ColdTankPolicy}
COMPONENTS = ("comfort", "energy", "carbon")
STEPS = 8640
OCC_SEED = 41001


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def provenance(case, variant, steps, seed):
    from .base_policy import COLD_TANK_SOURCE, HOT_LOOP_SHA256

    return {
        "case": case, "variant": variant, "steps": steps, "occ_seed": seed,
        "hot_loop_sha256": HOT_LOOP_SHA256,
        "cold_tank_sha256": sha256(COLD_TANK_SOURCE.encode("utf-8")),
        "runner_sha256": sha256(Path(__file__).read_bytes()),
        "scenario_sha256": {path.name: sha256(path.read_bytes())
                            for path in sorted((SCENARIOS / case).iterdir()) if path.is_file()},
    }


def run_case(case, variant, steps, seed):
    from smart_buildings import evaluate

    os.chdir(STARTER)
    random.seed(1701)
    np.random.seed(1701)
    directory = SCENARIOS / case
    env = evaluate.load_hybrid_environment(directory / "config.gin")
    env.metrics_path = None
    env._occupancy_normalization_constant = 125.0
    spec = env.action_spec()
    policy = POLICIES[variant](evaluate.create_building_meta_data(env, directory), spec)
    env.building._occupancy._random_state.seed(seed)
    obs, _ = env.reset()
    initial_sha = sha256(np.asarray(obs).tobytes())
    occupancy = hashlib.sha256()
    total_reward = 0.0
    components = np.zeros(3)
    start_time = env.building.current_timestamp
    for step in range(1, steps + 1):
        action = evaluate.validate_action(policy.get_action(obs), spec)
        for key, values in action.items():
            if not (np.isfinite(values).all() and (values >= spec[key].low).all()
                    and (values <= spec[key].high).all()):
                raise ValueError(f"Action {key} không hợp lệ ở bước {step}.")
        obs, reward, terminal, truncated, _ = env.step(action)
        _, record = env.get_reward_info_and_response()
        parts = np.array((-0.6 * record.normalized_productivity_regret,
                          0.2 * record.normalized_energy_cost,
                          0.2 * record.normalized_carbon_emission))
        if not np.isclose(parts.sum(), -float(reward), atol=1e-8, rtol=1e-6):
            raise ValueError(f"Không tái lập được reward ở bước {step}.")
        if (terminal or truncated) and step < steps:
            raise ValueError(f"Mô phỏng kết thúc sớm ở bước {step}.")
        total_reward += float(reward)
        components += parts
        occupancy.update(np.float64(record.total_occupancy).tobytes())
        if step % 1440 == 0:
            print(f"{case} ({variant}) đã chạy {step}/{steps} bước.", flush=True)
    if (env.building.current_timestamp - start_time).total_seconds() != 300 * steps:
        raise ValueError("Thời gian mô phỏng không khớp số bước.")
    return dict(provenance(case, variant, steps, seed), initial_sha=initial_sha,
                occupancy_sha=occupancy.hexdigest(), score=abs(total_reward / steps),
                total_reward=total_reward, **dict(zip(COMPONENTS, components / steps)))


def write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False,
                            mode="w", encoding="utf-8") as stream:
        temp = Path(stream.name)
        stream.write(content)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, data):
    write_atomic(path, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def result_path(case, variant, steps, seed):
    return OUTPUT / case / f"{variant}-{steps}-{seed}.json"


def compare_case(case):
    results = {}
    for variant in POLICIES:
        path = result_path(case, variant, STEPS, OCC_SEED)
        if not path.is_file():
            subprocess.run([sys.executable, "-X", "utf8", "-m", __spec__.name,
                            "--case", case, "--variant", variant], cwd=ROOT, check=True)
        row = json.loads(path.read_text(encoding="utf-8"))
        expected = provenance(case, variant, STEPS, OCC_SEED)
        if any(row.get(key) != value for key, value in expected.items()):
            raise ValueError(f"Kết quả đã lưu không khớp cấu hình: {path}")
        results[variant] = row
    base, cold = results.values()
    for key in ("initial_sha", "occupancy_sha", "scenario_sha256"):
        if base[key] != cold[key]:
            raise ValueError(f"Hai lượt {case} không khớp {key}.")
    return {"case": case, "hot_loop": base["score"], "cold_tank": cold["score"],
            "delta": cold["score"] - base["score"],
            **{f"delta_{key}": cold[key] - base[key] for key in COMPONENTS}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--variant", choices=tuple(POLICIES))
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--occ-seed", type=int, default=OCC_SEED)
    args = parser.parse_args()
    if (not 1 <= args.steps <= STEPS or not 0 <= args.occ_seed < 2**32
            or args.occ_seed == 17321):
        parser.error("Số bước hoặc seed người không hợp lệ.")
    if args.case and args.variant:
        result = run_case(args.case, args.variant, args.steps, args.occ_seed)
        write_json(result_path(args.case, args.variant, args.steps, args.occ_seed), result)
        print(f"Đã chạy {args.case} ({args.variant}), điểm {result['score']:.8f}.", flush=True)
    elif not args.case and not args.variant and args.steps == STEPS and args.occ_seed == OCC_SEED:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            cases = list(pool.map(compare_case, CASES))
        mean_delta = sum(row["delta"] for row in cases) / len(cases)
        policy = "ColdTankPolicy" if mean_delta < 0 else "SmoothRefinedRecoveryPolicy"
        write_json(OUTPUT / "paired.json", dict(occ_seed=OCC_SEED, steps=STEPS,
                                                cases=cases, mean_delta=mean_delta, policy=policy))
        print(f"Đã chấm đủ {len(cases)} cặp. Chọn {policy}, chênh lệch {mean_delta:+.8f}.")
    else:
        parser.error("Cần cung cấp đồng thời --case và --variant cho một lượt chạy.")


if __name__ == "__main__":
    main()
