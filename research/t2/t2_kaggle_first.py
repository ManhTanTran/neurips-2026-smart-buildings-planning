"""Kiểm tra CPU ngắn và đóng gói T2 trên notebook v6_rule đã khóa."""

import argparse
import ast
from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from time import perf_counter_ns
import types

import numpy as np

from tools.build_notebook import extend_policy


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "kaggle_submission/v6_rule.ipynb"
BASE_SHA = "e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b"
PATH = ROOT / "experiments/hvac/notebooks/v12_per_ahu_preheat.ipynb"
POLICY = ROOT / "hvac/policies/v12_per_ahu_preheat/policy.py"
PILOT_RESULT = ROOT / "experiments/tracks/t2/kaggle-first-pilot.json"
CASE = "building_train_8/fairbanks_8"
PARTS = ("score", "comfort", "energy", "carbon")
STEPS = 576
SEED = 72001
HEADING = """# Smart Buildings 2026 · v12_per_ahu_preheat

Tính thời gian khởi động riêng cho từng AHU theo độ lệch của các phòng mà AHU phục vụ. Giữ công thức và hệ số CMA của v6_rule (điểm công khai 0.00941). Ứng viên v12 chưa có điểm Kaggle.

Phát triển từ Heat-Balance Dispatch của nmindui, phiên bản 2. [Notebook nguồn HBD](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui) · [Giấy phép Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0).
"""


def prepare():
    if sha256(BASE.read_bytes()).hexdigest() != BASE_SHA:
        raise ValueError("Notebook v6_rule lệch SHA-256 đã khóa.")
    base = json.loads(BASE.read_bytes())
    book = extend_policy(base, POLICY, "V12Policy", HEADING)

    server = types.ModuleType("kaggle_evaluation.smart_buildings_inference_server")
    server.Policy = type("Policy", (), {})
    package = types.ModuleType("kaggle_evaluation")
    package.smart_buildings_inference_server = server
    sys.modules["kaggle_evaluation"] = package
    sys.modules[server.__name__] = server

    def load(notebook):
        namespace = {}
        code = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
        for cell in code[1:-1]:
            exec(compile("".join(cell["source"]), "<ô notebook HVAC>", "exec"), namespace)
        return namespace["SubmissionPolicy"]

    baseline = load(base)
    # Chạy trực tiếp lớp Python với cha v6 được nạp từ notebook đã khóa.
    tree = ast.parse(POLICY.read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if not isinstance(node, ast.ImportFrom) or not node.level]
    namespace = {"V6Policy": baseline}
    exec(compile(tree, str(POLICY), "exec"), namespace)
    return book, baseline, namespace["V12Policy"], load(book)


def same_action(left, right):
    return all(value.dtype == right[key].dtype and value.shape == right[key].shape
               and value.tobytes() == right[key].tobytes() for key, value in left.items())


def replay(starter, trace, baseline, python, notebook):
    from smart_buildings import evaluate

    with np.load(trace, allow_pickle=False) as data:
        observations = data["observations"]
        config = Path(str(data["config"]))
        seed = int(data["occ_seed"])
    if len(observations) != 2016 or seed == 17321:
        raise ValueError("Chuỗi quan sát P2 không đạt điều kiện đối chiếu.")
    with chdir(starter):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        spec = env.action_spec()
        meta = evaluate.create_building_meta_data(env, config.parent)
        reference, base, embedded, disabled = [cls(meta, spec) for cls in (python, baseline, notebook, notebook)]
        disabled.PER_AHU_PREHEAT_ENABLED = False
        for step, obs in enumerate(observations, start=1):
            expected, original, actual, off = [p.get_action(obs) for p in (reference, base, embedded, disabled)]
            if not same_action(expected, actual) or not same_action(original, off):
                raise ValueError(f"Lệnh lệch byte ở quan sát P2 thứ {step}.")
        if any(p.stats.get("guarded_steps", 0) for p in (reference, base, embedded, disabled)):
            raise ValueError("Có lệnh dự phòng trong phép đối chiếu.")
    return dict(building=config.parent.parent.name, weather=config.parent.name, rooms=reference.nz,
                ahus=reference.na, seed=seed, steps=len(observations),
                observations_sha256=sha256(trace.read_bytes()).hexdigest())


def simulate(starter, policy_type, label, deadline):
    from smart_buildings import evaluate

    config = starter / "smart_buildings/training_scenarios" / CASE / "config.gin"
    random.seed(1701)
    np.random.seed(1701)
    occupancy = sha256()
    metrics, timing = [], []
    activations = 0
    with chdir(starter):
        env = evaluate.load_hybrid_environment(config)
        env.metrics_path = None
        spec = env.action_spec()
        policy = policy_type(evaluate.create_building_meta_data(env, config.parent), spec)
        env.building._occupancy._random_state.seed(SEED)
        obs, _ = env.reset()
        initial = sha256(obs.tobytes()).hexdigest()
        original = env.get_reward_info_and_response
        measured = None

        def capture():
            nonlocal measured
            measured = original()
            return measured

        env.get_reward_info_and_response = capture
        for step in range(STEPS):
            if perf_counter_ns() > deadline:
                raise TimeoutError("Đã hết ngân sách 10 phút cho hai lượt CPU.")
            started = perf_counter_ns()
            action = policy.get_action(obs)
            timing.append((perf_counter_ns() - started) / 1e6)
            if policy.stats.get("guarded_steps", 0):
                raise ValueError(f"Có lệnh dự phòng · {label}, bước {step + 1}.")
            mask = getattr(policy, "deferred_ahus", None)
            activations += mask is not None and bool(mask.any())
            action = evaluate.validate_action(action, spec)
            measured = None
            obs, reward, terminal, truncated, _ = env.step(action)
            if measured is None or not np.isfinite(reward) or ((terminal or truncated) and step + 1 < STEPS):
                raise ValueError(f"Thiếu reward hợp lệ ở bước {step + 1}.")
            _, response = measured
            occupancy.update(np.float64(response.total_occupancy).tobytes())
            parts = (-0.6 * response.normalized_productivity_regret,
                     0.2 * response.normalized_energy_cost, 0.2 * response.normalized_carbon_emission)
            if not np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6):
                raise ValueError(f"Điểm thành phần lệch reward ở bước {step + 1}.")
            metrics.append((-reward, *parts))
            if (step + 1) % 144 == 0:
                print(f"{label} · {step + 1}/{STEPS} bước.", flush=True)
    return dict(score=dict(zip(PARTS, np.mean(metrics, axis=0).tolist(), strict=True)),
                initial_sha=initial, occupancy_sha=occupancy.hexdigest(), activation_steps=activations,
                ms_mean=float(np.mean(timing)), ms_p95=float(np.quantile(timing, .95)), ms_max=max(timing),
                fallback_steps=0)


def pilot(starter, baseline, candidate):
    deadline = perf_counter_ns() + 600 * 10**9
    base = simulate(starter, baseline, "v6_rule", deadline)
    test = simulate(starter, candidate, "v12", deadline)
    if any(base[k] != test[k] for k in ("initial_sha", "occupancy_sha")):
        raise ValueError("Lệch quan sát ban đầu hoặc chuỗi số người giữa hai lượt.")
    delta = {k: test["score"][k] - base["score"][k] for k in PARTS}
    savings = -(delta["energy"] + delta["carbon"])
    comfort_ok = delta["comfort"] <= 0.25 * max(savings, 0)
    config = starter / "smart_buildings/training_scenarios" / CASE / "config.gin"
    inputs = {path.name: sha256(path.read_bytes()).hexdigest() for path in
              (config, config.with_name("floor_plan.npy"), config.with_name("zone_map.npy"))}
    return dict(case=CASE, steps=STEPS, seed=SEED, baseline=base, candidate=test, delta=delta,
                input_sha256=inputs,
                savings_energy_carbon=savings, comfort_ok=comfort_ok,
                comfort_share=delta["comfort"] / savings if savings > 0 else None,
                passed=test["activation_steps"] > 0 and comfort_ok and test["ms_mean"] <= 8)


def write(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8", newline="\n")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "package"))
    parser.add_argument("starter", type=Path, help="Đường dẫn starter-kit cục bộ.")
    parser.add_argument("output", nargs="?", type=Path, default=PILOT_RESULT, help="Tệp JSON kết quả CPU.")
    parser.add_argument("--trace", type=Path, help="Chuỗi quan sát P2 dùng để kiểm notebook.")
    args = parser.parse_args()
    book, baseline, python, notebook = prepare()
    policy_sha = sha256(POLICY.read_bytes()).hexdigest()
    if args.mode == "pilot":
        result = pilot(args.starter.resolve(), baseline, python)
        result["sha256_base"] = BASE_SHA
        result["sha256_policy"] = policy_sha
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write(args.output, result)
    else:
        if args.trace is None:
            parser.error("Cần --trace khi đóng gói.")
        measured = json.loads(PILOT_RESULT.read_bytes())
        if not measured["passed"] or (measured["sha256_base"], measured["sha256_policy"]) != (BASE_SHA, policy_sha):
            raise ValueError("Cần một kiểm tra CPU đạt trên đúng mã trước khi đóng gói.")
        result = replay(args.starter.resolve(), args.trace.resolve(), baseline, python, notebook)
        write(PATH, book)
        result.update(notebook=PATH.relative_to(ROOT).as_posix(), sha256=sha256(PATH.read_bytes()).hexdigest(),
                      sha256_base=BASE_SHA, ok=True)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
