"""Tinh chỉnh đồng thời các tham số HBD bằng pycma trên các tòa huấn luyện."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from .breakdown import run
from .study import COMPONENTS, HBD_SOURCE, REPORTS, ROOT, file_sha, historical_dev, jobs, policy_type, read_results
from research.occupancy.benchmark_p0 import write_atomic, write_json
from research.occupancy.benchmark_recovery import read_json
from research.occupancy.make_dataset import MIB, memory_available, room_count, wait_for_memory


OUT = ROOT / "experiments/energy/cma"
TRAIN_ROOT = ROOT / "experiments/occupancy/p2/scenarios"
TRAIN = ("building_0803/atlanta_6", "building_0810/denver_7", "building_0809/fairbanks_2",
         "building_0822/phoenix_5", "building_0819/singapore_3")
SEED = 73001
STEPS = 4 * 288
BOUNDS = dict(BASE_MARGIN=(.02, .20), MARGIN_SIGMA=(.5, 4.), COMFORT_W_PER_K=(15000., 90000.),
              ELECTRIC_WEIGHT=(1.0, 3.0), LEAD_BASE_HOURS=(.05, .75), LEAD_HOURS_PER_K=(.04, .22),
              LEAD_MAX_HOURS=(1.5, 3.0), HOT_WATER_ACTIVE=(322., 342.), HOT_WATER_IDLE=(310., 321.),
              HOT_WATER_BOOST=(343., 350.), EMPTY_CONFIRM_HOURS=(.5, 1.5), OCC_RELEASE_COLD=(1., 5.),
              OCC_RELEASE_WARM=(3., 12.), DISTURBANCE_RATE=(.2, .8), GAIN_RATE=(.015, .10))


def train_cases():
    forbidden = {case.split("/")[0] for case, _, _, _ in jobs("dev")}
    if forbidden & {case.split("/")[0] for case in TRAIN}:
        raise ValueError("Tập CMA-ES trùng tòa phát triển.")
    return [(case, TRAIN_ROOT / case / "config.gin", STEPS, SEED) for case in TRAIN]


def dataset_manifest():
    return [dict(case=case, steps=steps, seed=seed,
                 hashes={path.name: file_sha(path) for path in (config, config.with_name("floor_plan.npy"),
                                                                config.with_name("zone_map.npy"))})
            for case, config, steps, seed in train_cases()]


def choose_base(score):
    return "hbd-p6" if score < .00953 else "hbd"


def parameters(vector):
    return {key: float(lo + value * (hi - lo)) for value, (key, (lo, hi)) in zip(vector, BOUNDS.items(), strict=True)}


def scaled_parameters(base):
    parent = policy_type(base)
    return np.array([(getattr(parent, name) - lo) / (hi - lo) for name, (lo, hi) in BOUNDS.items()])


def tuned_policy(base, values):
    if set(values) != set(BOUNDS) or any(not lo <= values[name] <= hi for name, (lo, hi) in BOUNDS.items()):
        raise ValueError("Bộ tham số CMA-ES ngoài giới hạn đã khóa.")
    return type("TunedHbdPolicy", (policy_type(base),), values)


def worker(folder, spec_name, case, suite):
    spec = read_json(folder / "candidates" / (spec_name + ".json"))
    cases = train_cases() if suite == "train" else jobs("dev")
    _, config, steps, seed = next(item for item in cases if item[0] == case)
    policy = tuned_policy(spec["base"], spec["params"])
    trace, metadata = run(config, steps, seed, policy)
    result = dict(case=case, steps=steps, seed=seed, score=float(trace["score"].mean()),
                  parts={name: float(trace[name].mean()) for name in COMPONENTS},
                  initial_sha=metadata["initial_sha"], occupancy_sha=metadata["occupancy_sha"],
                  action_sha=metadata["action_sha"], seconds=metadata["seconds"])
    write_json(result_path(folder, spec_name, case, suite), result)
    print(f"Đã chấm {spec_name} / {case} ({suite}), {metadata['seconds']:.0f} giây.", flush=True)


def result_path(folder, label, case, suite):
    return folder / suite / label / (case.replace("/", "__") + ".json")


def batch(folder, labels, suite, workers):
    cases = train_cases() if suite == "train" else jobs("dev")
    pending = [(arm, case, room_count(config.with_name("zone_map.npy"))) for arm in labels
               for case, config, _, _ in cases if not result_path(folder, arm, case, suite).exists()]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(f"{suite}: còn {len(pending)} lượt, tối đa {workers} tiến trình.", flush=True)

    def required(rooms):
        return (768 + max(1250, 18 * rooms)) * MIB

    with ThreadPoolExecutor(max_workers=workers) as pool:
        active = {}
        while pending or active:
            if pending and len(active) < workers:
                if not active:
                    wait_for_memory(min(required(rooms) for _, _, rooms in pending))
                available = memory_available()
                large_active = any(rooms > 100 for rooms in active.values())
                index = next((i for i, (_, _, rooms) in enumerate(pending)
                              if len(active) < (2 if rooms > 100 or large_active else workers)
                              and available >= required(rooms)), None)
                if index is not None:
                    label, case, rooms = pending.pop(index)
                    command = [sys.executable, "-X", "utf8", "-B", "-m", "research.energy.tune_hbd",
                               "worker", str(folder), label, case, suite]
                    active[pool.submit(subprocess.run, command, cwd=ROOT, env=env, check=True)] = rooms
                    time.sleep(4)
            if active:
                done, _ = wait(active, timeout=8, return_when=FIRST_COMPLETED)
                for future in done:
                    future.result()
                    del active[future]
    return {label: [read_json(result_path(folder, label, case, suite)) for case, _, _, _ in cases]
            for label in labels}


def objective(reference, result):
    for left, right in zip(reference, result, strict=True):
        if any(left[field] != right[field] for field in ("case", "steps", "seed", "initial_sha", "occupancy_sha")):
            raise ValueError(f"Cặp huấn luyện khác cấu hình hoặc lịch người ở {left['case']}.")
    return float(np.mean([row["score"] for row in result]))


def write_checked(path, value):
    if path.exists() and read_json(path) != value:
        raise ValueError(f"Thông số đã khóa khác nội dung hiện tại ở {path.name}.")
    write_json(path, value)


def score_candidates(folder, specs, reference, workers):
    for label, value in specs.items():
        write_checked(folder / "candidates" / (label + ".json"), value)
    raw = batch(folder, specs, "train", workers)
    return {label: objective(reference or rows, rows) for label, rows in raw.items()}, raw


def fit(score, generations, population, workers, repair):
    sys.path.insert(0, str(OUT / "vendor"))
    import cma

    base = choose_base(score)
    if repair:
        decision = read_json(OUT.parent / "phoenix/decision.json")
        if not decision["passed"]:
            raise ValueError("Chỉ ghép chốt áp suất sau khi thử nghiệm hồi quy đạt điều kiện.")
        base += "-" + decision["arm"].split("-", 1)[1]
    initial = scaled_parameters(base)
    parent = policy_type(base)
    config = dict(base=base, kaggle_hbd_p6=score, seed=SEED, generations=generations, population=population,
                  cma_version=cma.__version__, train=dataset_manifest(), bounds={name: list(pair) for name, pair in BOUNDS.items()},
                  source=file_sha(Path(__file__)), hbd_source=file_sha(HBD_SOURCE),
                  layers_source=file_sha(Path(__file__).with_name("policies.py")))
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    folder = OUT / digest[:12]
    write_checked(folder / "manifest.json", config)
    start = dict(base=base, params={name: getattr(parent, name) for name in BOUNDS})
    baseline, raw = score_candidates(folder, {"base": start}, None, workers)
    reference = raw["base"]
    best_label, best_score, best_params = "base", baseline["base"], start["params"]
    strategy = cma.CMAEvolutionStrategy(initial, .16, {"bounds": [0., 1.], "seed": 73013, "popsize": population,
                                                         "verbose": -9, "verb_log": 0, "verb_disp": 0})
    history = []
    for generation in range(1, generations + 1):
        sample = strategy.ask()
        specs = {f"g{generation:02d}-{index:02d}": dict(base=base, params=parameters(vector))
                 for index, vector in enumerate(sample, 1)}
        scores, _ = score_candidates(folder, specs, reference, workers)
        strategy.tell(sample, list(scores.values()))
        winner = min(scores, key=scores.get)
        if scores[winner] < best_score:
            best_label, best_score, best_params = winner, scores[winner], specs[winner]["params"]
        history.append(scores)
        write_json(folder / "progress.json", dict(generation=generation, best=best_label, best_score=best_score,
                                                   base_score=baseline["base"], history=history))
        print(f"Thế hệ {generation}/{generations}. Tốt nhất {best_label}, điểm {best_score:.8f}.", flush=True)
    result = dict(base=base, winner=best_label, params=best_params, training_score=best_score,
                  training_base=baseline["base"], folder=folder.relative_to(ROOT).as_posix(), manifest_sha256=digest)
    write_checked(folder / "locked.json", result)
    write_json(OUT / "selected.json", result)


def change(reference, result):
    baseline = float(np.mean([row["score"] for row in reference]))
    candidate = objective(reference, result)
    return baseline, candidate, candidate / baseline - 1.


def confirm(workers):
    selection = read_json(OUT / "selected.json")
    folder = ROOT / selection["folder"]
    manifest = read_json(folder / "manifest.json")
    checksum = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    if (selection != read_json(folder / "locked.json") or checksum != selection["manifest_sha256"]
            or manifest["layers_source"] != file_sha(Path(__file__).with_name("policies.py"))
            or manifest["hbd_source"] != file_sha(HBD_SOURCE)):
        raise ValueError("Thông số hoặc mã đã đổi sau khi khóa ứng viên.")
    winner = selection["winner"]
    base = selection["base"]
    archived = None
    if base in ("hbd", "hbd-hotguard"):
        parent = policy_type(base)
        defaults = {name: getattr(parent, name) for name in BOUNDS}
        if read_json(folder / "candidates/base.json") == {"base": base, "params": defaults}:
            try:
                archived = read_results("dev", base)
            except FileNotFoundError:
                pass
    arms = [winner] if archived else list(dict.fromkeys(("base", winner)))
    measured = batch(folder, arms, "dev", workers)
    entries = measured[winner]
    reference = ([dict(case=row["case"], steps=row["steps"], seed=row["seed"], **archived[row["case"]]) for row in entries]
                 if archived else measured["base"])
    cold = historical_dev("dev", "cold")
    cold_rows = [dict(case=row["case"], steps=row["steps"], seed=row["seed"], **cold[row["case"]]) for row in entries]
    base_average, tuned_average, delta = change(reference, entries)
    cold_average, _, delta_cold = change(cold_rows, entries)
    climate = [row["case"].split("/")[1].split("_")[0] for row in entries]
    changes = {key: change([row for row, name in zip(reference, climate, strict=True) if name == key],
                           [row for row, name in zip(entries, climate, strict=True) if name == key])[2]
               for key in sorted(set(climate))}
    old_parts = np.array([[row["parts"][name] for name in COMPONENTS] if isinstance(row["parts"], dict) else row["parts"]
                          for row in reference])
    new_parts = np.array([[row["parts"][name] for name in COMPONENTS] for row in entries])
    comfort, energy, carbon = (new_parts - old_parts).mean(axis=0)
    passed = delta < 0. and max(changes.values()) <= .01 and (comfort <= 0. or comfort <= -.25 * (energy + carbon))
    per_case = {right["case"]: right["score"] / left["score"] - 1.
                for left, right in zip(reference, entries, strict=True)}
    result = dict(selection=selection, baseline=base_average, candidate=tuned_average, cold_tank=cold_average,
                  delta=delta, delta_cold=delta_cold, climates=changes, per_case=per_case,
                  component_delta=dict(zip(COMPONENTS, (float(value) for value in (comfort, energy, carbon)), strict=True)),
                  passed=bool(passed), rows=entries)
    write_json(OUT / "confirmed.json", result)
    training_delta = selection["training_score"] / selection["training_base"] - 1.
    report = ["# CMA-ES — Xác nhận bộ tham số HBD", "",
              f"Tối ưu 15 tham số qua {manifest['generations']} thế hệ, mỗi thế hệ {manifest['population']} ứng viên. "
              f"Trên 5 tòa huấn luyện, cấu hình `{winner}` đổi điểm {training_delta:+.3%} so với `{base}`.", "",
              f"Đã chấm 14 cặp 30 ngày, cùng seed 71004. Điểm ứng viên {tuned_average:.8f}, "
              f"đổi {delta:+.3%} so với `{selection['base']}` và {delta_cold:+.3%} so với ColdTank.", "",
              f"Ứng viên **{'đạt' if passed else 'không đạt'}** điều kiện phát triển.", "",
              f"Đổi điểm thành phần trung bình mỗi bước. Tiện nghi {comfort:+.8f}, năng lượng {energy:+.8f}, "
              f"carbon {carbon:+.8f}.", "",
              "| Khí hậu | Đổi điểm so với bản nền HBD |", "| --- | ---: |"]
    report.extend(f"| {name.capitalize()} | {value:+.3%} |" for name, value in changes.items())
    report.extend(("", "| Cặp phát triển | Đổi điểm so với bản nền HBD |", "| --- | ---: |"))
    report.extend(f"| `{case}` | {value:+.3%} |" for case, value in per_case.items())
    write_atomic(REPORTS / "cma_hbd.md", "\n".join(report) + "\n")
    print(f"Bộ tham số đổi {delta:+.3%} so với nền HBD và {delta_cold:+.3%} so với ColdTank.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("plan")
    fit_parser = subs.add_parser("fit")
    fit_parser.add_argument("--hbd-p6-score", required=True, type=float)
    fit_parser.add_argument("--generations", type=int, default=4)
    fit_parser.add_argument("--population", type=int, default=10)
    fit_parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    fit_parser.add_argument("--repair", action="store_true")
    check = subs.add_parser("confirm")
    check.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    job = subs.add_parser("worker")
    job.add_argument("folder", type=Path)
    job.add_argument("label")
    job.add_argument("case")
    job.add_argument("suite", choices=("train", "dev"))
    args = parser.parse_args()
    if args.command == "plan":
        manifest = dataset_manifest()
        write_json(OUT / "training-cases.json", manifest)
        print(f"Đã xác nhận {len(manifest)} tòa huấn luyện, {STEPS} bước/lượt, seed {SEED}.", flush=True)
    elif args.command == "worker":
        worker(args.folder, args.label, args.case, args.suite)
    elif args.command == "confirm":
        confirm(args.workers)
    elif not np.isfinite(args.hbd_p6_score) or args.hbd_p6_score <= 0. or args.generations < 1 or args.population < 4:
        parser.error("Cần điểm Kaggle dương, ít nhất một thế hệ và quần thể từ bốn ứng viên.")
    else:
        fit(args.hbd_p6_score, args.generations, args.population, args.workers, args.repair)


if __name__ == "__main__":
    main()
