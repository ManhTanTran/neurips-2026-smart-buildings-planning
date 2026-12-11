"""Kiểm tra rẻ v11 trên Fairbanks và đóng gói sau khi qua cổng."""

import argparse
from collections import Counter
from contextlib import chdir
import hashlib
import json
from pathlib import Path
import random
import sys
from time import monotonic, perf_counter

import numpy as np

from hvac.policies.v11_pulse_coast import policy


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "kaggle_submission/v6_rule.ipynb"
VERSION = "v11_pulse_coast"
STEPS = 576
SEED = 72001


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def setup(config):
    from smart_buildings import evaluate

    random.seed(1701)
    np.random.seed(1701)
    env = evaluate.load_hybrid_environment(config)
    env.metrics_path = None
    return env, env.action_spec(), evaluate.create_building_meta_data(env, config.parent)


def commands(reference, other, observations, spec):
    from smart_buildings import evaluate

    for step, obs in enumerate(observations, 1):
        expected = evaluate.validate_action(reference.get_action(obs), spec)
        actual = evaluate.validate_action(other.get_action(obs), spec)
        for key, value in expected.items():
            if (value.shape, value.dtype, value.tobytes()) != (
                    actual[key].shape, actual[key].dtype, actual[key].tobytes()):
                raise ValueError(f"Lệnh {key} khác ở bước {step}.")
    if any(p.stats.get("guarded_steps", 0) for p in (reference, other)):
        raise ValueError("Phát hiện lỗi dẫn đến lệnh dự phòng trong phép đối chiếu.")


def rollout(cls, config, deadline):
    from smart_buildings import evaluate

    env, spec, meta = setup(config)
    controller = cls(meta, spec)
    env.building._occupancy._random_state.seed(SEED)
    obs, _ = env.reset()
    initial = hashlib.sha256(obs.tobytes()).hexdigest()
    occupancy = hashlib.sha256()
    phase_counts = Counter()
    pulse_steps = 0
    comfort_by_phase = Counter()
    ahu_last = {}
    ahu_day_cycles = Counter()
    coast_lengths = Counter()
    coast_runs = []
    rows, timings = [], []
    measured = None
    original = env.get_reward_info_and_response

    def capture():
        nonlocal measured
        measured = original()
        return measured

    env.get_reward_info_and_response = capture
    for step in range(STEPS):
        if monotonic() >= deadline:
            raise TimeoutError("Đã hết ngân sách thời gian mô phỏng CPU.")
        day = str(env.building.current_timestamp.date())
        started = perf_counter()
        raw = controller.get_action(obs)
        timings.append(1000 * (perf_counter() - started))
        action = evaluate.validate_action(raw, spec)
        phases = getattr(controller, "pulse_phase", {})
        phase_counts.update(phases.values())
        pulse_steps += bool(phases)
        for ahu, run in enumerate(action["discrete_action"][:controller.na]):
            if run == 0 and ahu_last.get(ahu) == 1:
                ahu_day_cycles[(ahu, day)] += 1
            else:
                ahu_day_cycles.setdefault((ahu, day), 0)
            ahu_last[ahu] = run
            if phases.get(ahu) == "trôi":
                coast_lengths[ahu] += 1
            elif coast_lengths[ahu]:
                coast_runs.append(coast_lengths.pop(ahu))
        measured = None
        obs, reward, terminal, truncated, _ = env.step(action)
        if measured is None or ((terminal or truncated) and step + 1 < STEPS):
            raise ValueError(f"Mô phỏng kết thúc sớm ở bước {step + 1}.")
        _, response = measured
        parts = (-0.6 * response.normalized_productivity_regret,
                 0.2 * response.normalized_energy_cost,
                 0.2 * response.normalized_carbon_emission)
        if not np.isclose(sum(parts), -reward, atol=1e-8, rtol=1e-6):
            raise ValueError(f"Không đối soát được điểm bước {step + 1}.")
        rows.append(parts)
        occupancy.update(np.float64(response.total_occupancy).tobytes())
        phase = " + ".join(sorted(set(phases.values()))) if phases else "ngoài chu kỳ"
        comfort_by_phase[phase] += parts[0]
        if (step + 1) % 144 == 0:
            print(f"{cls.__name__} đã chạy {step + 1}/{STEPS} bước.", flush=True)
    coast_runs.extend(coast_lengths.values())
    parts = dict(zip(("comfort", "energy", "carbon"), np.mean(rows, axis=0), strict=True))
    return {"steps": STEPS, "seed": SEED, "initial_sha256": initial,
            "occupancy_sha256": occupancy.hexdigest(), "score": sum(parts.values()),
            "parts": parts, "mean_ms": float(np.mean(timings)),
            "p95_ms": float(np.percentile(timings, 95)), "max_ms": max(timings),
            "guarded": controller.stats.get("guarded_steps", 0),
            "active_steps": pulse_steps, "phase_ahu_steps": dict(phase_counts),
            "comfort_by_phase_sum": dict(comfort_by_phase),
            "mean_coast_minutes": float(np.mean(coast_runs)) * 5 if coast_runs else None,
            "on_to_off_by_ahu_day": {f"{ahu}/{day}": count
                                    for (ahu, day), count in ahu_day_cycles.items()}}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    temporary.replace(path)


def available_memory():
    import ctypes

    # MEMORYSTATUSEX trên Windows gồm hai DWORD rồi bảy DWORDLONG.
    status = (ctypes.c_uint64 * 8)()
    status[0] = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Không đọc được RAM trống trên Windows.")
    return status[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Checkout nguồn có starter-kit và log P2.")
    parser.add_argument("--output", type=Path, required=True, help="Tệp JSON lưu kết quả.")
    parser.add_argument("mode", choices=("parity", "baseline", "candidate", "package"))
    args = parser.parse_args()
    source, output = args.source.resolve(strict=True), args.output.resolve()
    starter = source / "starter-kit"
    sys.path.insert(0, str(starter))
    from tools import build_notebook
    from tools.parity import notebook_policy
    from threadpoolctl import threadpool_limits

    book = json.loads(BASE.read_text(encoding="utf-8"))
    base = notebook_policy(book)

    class V11Policy(policy.PulseCoast, base):
        pass

    class Disabled(V11Policy):
        PULSE_ENABLED = False

    identity = {"base_sha256": checksum(BASE), "policy_sha256": checksum(Path(policy.__file__))}
    result = json.loads(output.read_text(encoding="utf-8")) if output.exists() else identity.copy()
    if any(result[k] != v for k, v in identity.items()):
        raise ValueError("SHA-256 nền hoặc ứng viên đã đổi.")
    sample = source / "experiments/occupancy/p2/rollouts/selection"
    sample /= "52179-building_train_8-fairbanks_8-random_setback.npz"
    config = starter / "smart_buildings/training_scenarios/building_train_8/fairbanks_8/config.gin"
    if args.mode in ("baseline", "candidate"):
        if args.mode in result:
            print(f"Dùng lại lượt {args.mode} đã lưu.", flush=True)
            return
        if available_memory() < 1.5 * 1024**3:
            raise RuntimeError("Chưa đủ 1,5 GiB RAM trống trước lượt mô phỏng.")
        started = monotonic()
        deadline = started + 600 - result.get("simulation_seconds", 0)
    description = "Thử xung sưởi và cho nhiệt độ trôi riêng theo từng AHU trên nền v6_rule."
    with threadpool_limits(1), chdir(starter):
        if args.mode == "parity":
            notebook = build_notebook.extend_notebook(book, policy, "PulseCoast", VERSION, description)
            with np.load(sample, allow_pickle=False) as recorded:
                _, spec, meta = setup(config)
                observations = recorded["observations"]
                if len(observations) != 2016:
                    raise ValueError("Cần đủ 2.016 bước đối chiếu notebook.")
                commands(base(meta, spec), Disabled(meta, spec), observations[:STEPS], spec)
                commands(V11Policy(meta, spec), notebook_policy(notebook)(meta, spec), observations, spec)
            result["disabled_parity_steps"] = STEPS
            result["notebook_preview_parity_steps"] = len(observations)
        elif args.mode in ("baseline", "candidate"):
            result[args.mode] = rollout(base if args.mode == "baseline" else V11Policy, config, deadline)
            result["simulation_seconds"] = result.get("simulation_seconds", 0) + monotonic() - started
        else:
            baseline, candidate = result["baseline"], result["candidate"]
            for key in ("initial_sha256", "occupancy_sha256"):
                if candidate[key] != baseline[key]:
                    raise ValueError(f"Hai lượt khác provenance {key}.")
            delta = {k: candidate["parts"][k] - v for k, v in baseline["parts"].items()}
            savings = -(delta["energy"] + delta["carbon"])
            result["delta"] = delta
            result["delta_score"] = sum(delta.values())
            result["passed"] = (
                result["disabled_parity_steps"] >= STEPS and not (baseline["guarded"] or candidate["guarded"])
                and candidate["active_steps"] > 0 and candidate["mean_ms"] <= 8
                and delta["comfort"] <= 0.25 * max(0, savings)
            )
            if result["passed"] and result["notebook_preview_parity_steps"] == 2016:
                notebook = build_notebook.extend_notebook(
                    book, policy, "PulseCoast", VERSION, description,
                )
                file = ROOT / "kaggle_submission" / f"{VERSION}.ipynb"
                save(file, notebook)
                result["notebook"] = {"path": file.relative_to(ROOT).as_posix(),
                                      "sha256": checksum(file), "parity_steps": 2016}
    save(output, result)
    print(f"Đã lưu kết quả kiểm tra {args.mode} tại {output}.", flush=True)


if __name__ == "__main__":
    main()
