"""Khóa ứng viên T6, kiểm tra đối chứng và chấm các cổng bằng biên nhận."""

import argparse
from hashlib import sha256
import importlib
import json
from pathlib import Path
from time import perf_counter
import time

import numpy as np

from hvac.registry import source_paths, source_sha
from . import breakdown, study, tune_v16 as tune
from .generate_t6 import OOD_WEATHER
from research.occupancy.make_dataset import wait_for_memory
from research.occupancy import validate_recovery as validation

POLICY = tune.ROOT / "hvac/policies/v16_cma/policy.py"
DEV_BASE = "v6"
TRAIN_BASE = "v20"


def lock_candidate(folder):
    plan = tune.read_json(folder / "manifest.json")
    selected = tune.read_json(folder / "train_selection.json")
    selection_hash = selected.pop("selection_sha256")
    if (tune.checksum(selected) != selection_hash or tune.checksum(plan) != folder.name
            or plan["base"] != "hvac:v20" or selected["base"] != plan["base"]
            or plan["base_source_sha256"] != source_sha(TRAIN_BASE)
            or selected["base_source_sha256"] != plan["base_source_sha256"]):
        raise ValueError("Lựa chọn train hoặc nguồn bản nền khác SHA-256 đã khai báo.")
    if selected["label"] == "base" or selected["violations"] or selected["score"] >= selected["baseline"]:
        raise ValueError("Train chưa chọn được ứng viên cải thiện hợp lệ.")
    params = selected["params"]
    if set(params) != set(plan["bounds"]) or any(
            not lo <= params[name] <= hi for name, (lo, hi) in plan["bounds"].items()):
        raise ValueError("Tham số đã chọn khác biên đã khóa.")
    spec = tune.read_json(folder / "candidates" / (selected["label"] + ".json"))
    if spec != {"base": plan["base"], "params": params}:
        raise ValueError("Tham số đã chọn khác biên nhận ứng viên train.")
    source = (
        "# Phát triển từ Heat-Balance Dispatch của nmindui, Apache-2.0.\n"
        '"""Tham số CMA-ES lượt 3 đã khóa trên tập huấn luyện T6."""\n\n'
        "from ..v20_t6_base.policy import V20Policy\n\n\n"
        "class V16Policy(V20Policy):\n"
        + "".join(f"    {name} = {value!r}\n" for name, value in sorted(params.items()))
    )
    if POLICY.exists() and POLICY.read_text(encoding="utf-8") != source:
        raise ValueError("Đã có mã v16 khác với lựa chọn train.")
    if not POLICY.exists():
        POLICY.parent.mkdir(parents=True, exist_ok=True)
        POLICY.write_text(source, encoding="utf-8", newline="\n")
    spec = dict(selection_sha256=selection_hash, train_manifest_sha256=folder.name,
                parent_sha256=source_sha(TRAIN_BASE), policy_sha256=tune.file_sha(POLICY), params=params)
    locked = dict(**spec, lock_sha256=tune.checksum(spec))
    tune.freeze(tune.OUT / "phase_b_candidate_lock.json", locked)
    return locked


def configured_dev(source):
    validation.DATA = source / "experiments/research-iteration-2/scenario-preflight-v1"
    validation.SCENARIOS = validation.DATA / "scenarios"
    validation.SPLIT = source / "configs/research_iteration_2/splits-v2.yaml"
    jobs = study.jobs("dev")
    if len(jobs) != 14 or any((steps, seed) != (8640, 71004) for _, _, steps, seed in jobs):
        raise ValueError("Tập phát triển khác thiết kế dev_14.")
    return jobs


def reference_trace(source, suite, job):
    case, config, steps, seed = job
    inputs = [Path(breakdown.__file__), config, config.with_name("zone_map.npy"),
              config.with_name("floor_plan.npy"), *source_paths(DEV_BASE)]
    entries = [(path.relative_to(tune.ROOT if path.is_relative_to(tune.ROOT) else source).as_posix(),
                tune.file_sha(path)) for path in inputs]
    # study.fingerprint dùng thứ tự phần tử này và JSON mặc định.
    expected = sha256(json.dumps((suite, "hvac:v6", case, steps, seed, entries)).encode()).hexdigest()
    path = source / "experiments/hvac/study" / suite / DEV_BASE / (case.replace("/", "__") + ".npz")
    with np.load(path, allow_pickle=False) as data:
        if (str(data["fingerprint"]) != expected or int(data["steps"]) != steps or int(data["seed"]) != seed
                or data["score"].shape != (steps,)):
            raise ValueError(f"Biên nhận bản nền không khớp tại {case}.")
        row = summarize(job, data, data)
        row.update(fingerprint=expected, trace_sha256=tune.file_sha(path))
    return row


def summarize(job, data, meta):
    case, _, steps, seed = job
    parts = {name: float(np.mean(data[name])) for name in tune.PARTS}
    total = float(np.mean(data["score"]))
    if not np.isfinite(total) or not np.isclose(sum(parts.values()), total, atol=1e-8, rtol=1e-6):
        raise ValueError(f"Điểm thành phần không khớp tại {case}.")
    return dict(case=case, climate=case.split("/")[1].rsplit("_", 1)[0], steps=steps, seed=seed, score=total,
                parts=parts, initial_sha=str(meta["initial_sha"]), occupancy_sha=str(meta["occupancy_sha"]),
                action_sha=str(meta["action_sha"]), seconds=float(meta["seconds"]))


def fast_jobs(source):
    from smart_buildings.smart_control.utils.scenario_generator import (
        generate_scenario_from_config, load_scenario_from_parts,
    )

    public = tune.starter_root() / "smart_buildings"
    p2 = source / "experiments/occupancy/p2"
    candidates = sorted(cfg for cfg in (p2 / "scenarios").glob("*/minneapolis_*/config.gin")
                        if cfg.parent.name not in OOD_WEATHER)
    if candidates:
        config = candidates[0]
    else:
        building = source / "experiments/occupancy/buildings/building_0803.yaml"
        weather = public / "weather/minneapolis_2.yaml"
        local = tune.ROOT / "experiments/occupancy/p2/scenarios"
        config = local / building.stem / weather.stem / "config.gin"
        keep = config.parent / "t6-ready.json"
        if not keep.exists():
            scenario = load_scenario_from_parts(str(building), str(weather), output_base_dir=str(local))
            generate_scenario_from_config(scenario)
            lines = config.read_text(encoding="utf-8").splitlines()
            bindings = ("weather_csv_path", "floor_plan_filepath", "zone_map_filepath", "metrics_path")
            config.write_text("\n".join(line.replace("\\", "/") if line.startswith(bindings) else line
                                        for line in lines) + "\n", encoding="utf-8", newline="\n")
            tune.freeze(keep, {name: tune.file_sha(config.with_name(name))
                               for name in ("config.gin", "floor_plan.npy", "zone_map.npy")})
        expected = tune.read_json(keep)
        if any(tune.file_sha(config.with_name(name)) != digest for name, digest in expected.items()):
            raise ValueError("Kịch bản Minneapolis tại P2 khác biên nhận.")
    jobs = [(case, public / "training_scenarios" / case / "config.gin", 1440, 72001)
            for case in study.SCREEN]
    return [*jobs, (f"{config.parent.parent.name}/{config.parent.name}", config, 1440, 72001)]


def measured_row(directory, role, job, parent, code_sha, reference=None):
    case, config, steps, seed = job
    folder = config.parent
    inputs = [tune.file_sha(folder / name) for name in ("config.gin", "floor_plan.npy", "zone_map.npy")]
    fingerprint = tune.checksum([role, case, steps, seed, inputs, code_sha,
                                 tune.file_sha(Path(__file__)), tune.file_sha(Path(breakdown.__file__)),
                                 reference and [reference["initial_sha"], reference["occupancy_sha"]]])
    path = directory / role / (case.replace("/", "__") + ".json")
    if path.exists():
        row = tune.read_json(path)
        if row["fingerprint"] != fingerprint:
            raise ValueError(f"Biên nhận đánh giá không khớp tại {case}.")
        return row

    activation = 0
    max_ms, total_ms = 0., 0.
    min_k = float("inf")

    class MeasuredPolicy(parent):
        def get_action(self, obs):
            nonlocal max_ms, total_ms
            start = perf_counter()
            action = super().get_action(obs)
            elapsed_ms = (perf_counter() - start) * 1000
            max_ms = max(max_ms, elapsed_ms)
            total_ms += elapsed_ms
            return action

    def record(env, policy, stamp, action, info, response):
        nonlocal activation, min_k
        activation += bool(policy.flush_plans)
        min_k = min(min_k, *(zone.zone_air_temperature for zone in info.zone_reward_infos.values()))
        if policy.stats.get("guarded_steps", 0):
            raise ValueError(f"Policy dùng lệnh dự phòng tại {case}, {stamp}.")

    while True:
        wait_for_memory(4 * 1024 ** 3)
        if tune.other_simulators() < 3:
            break
        time.sleep(20)
    with tune.exclusive(tune.OUT / "simulation.lock"):
        data, meta = breakdown.run(config, steps, seed, MeasuredPolicy, record=record)
        row = summarize(job, data, meta)
        if reference and any(row[k] != reference[k] for k in ("initial_sha", "occupancy_sha")):
            raise ValueError(f"Nguồn quan sát hoặc tổng số người khác bản nền tại {case}.")
        row.update(fingerprint=fingerprint, preflush_steps=activation, policy_ms_per_step=total_ms / steps,
                   max_policy_ms=max_ms, min_zone_k=min_k)
        tune.freeze(path, row)
    print(f"Đã chấm {role}, {case}, {steps} bước. Điểm {row['score']:.8f}.", flush=True)
    return row


def comparison(base, tuned):
    by_case = {row["case"]: row for row in base}
    groups = {}
    climates = {}
    differences = []
    for row in tuned:
        ref = by_case[row["case"]]
        if any(row[k] != ref[k] for k in ("steps", "seed", "initial_sha", "occupancy_sha")):
            raise ValueError(f"Biên nhận ghép cặp không khớp tại {row['case']}.")
        groups.setdefault(row["case"].split("/")[0], []).append((ref["score"], row["score"]))
        climates.setdefault(row["climate"], []).append((ref, row))
        differences.append([row["parts"][k] - ref["parts"][k] for k in tune.PARTS])
    aggregated = np.asarray([np.sum(group, axis=0) for group in groups.values()])
    samples = np.random.default_rng(72001).integers(len(groups), size=(10000, len(groups)))
    before, after = aggregated[samples].sum(axis=1).T
    interval = [float(x) for x in np.quantile(after / before - 1, (.025, .975))]
    old_mean, new_mean = (float(np.mean([row["score"] for row in rows])) for rows in (base, tuned))
    climate_rows = {}
    for climate, pairs in climates.items():
        ref, new = zip(*pairs)
        means = [dict(score=float(np.mean([row["score"] for row in rows])),
                      parts={key: float(np.mean([row["parts"][key] for row in rows])) for key in tune.PARTS})
                 for rows in (ref, new)]
        climate_rows[climate] = dict(n=len(pairs), base=means[0], candidate=means[1],
                                     delta=means[1]["score"] / means[0]["score"] - 1)
    delta = new_mean / old_mean - 1
    comfort, energy, carbon = map(float, np.asarray(differences).mean(axis=0))
    gates = dict(lower_score=delta < 0, bootstrap_or_gain=interval[1] < 0 or delta <= -.005,
                 climate=all(row["delta"] <= .005 for row in climate_rows.values()),
                 comfort=comfort <= .25 * max(0., -(energy + carbon)))
    return dict(cases=len(tuned), buildings=len(groups), baseline=old_mean, candidate=new_mean, delta=delta,
                bootstrap=interval, climates=climate_rows, gates=gates, passed=all(gates.values()),
                parts=dict(comfort=comfort, energy=energy, carbon=carbon),
                preflush_steps=sum(row["preflush_steps"] for row in tuned),
                max_policy_ms=max(row["max_policy_ms"] for row in tuned),
                min_zone_k=min(row["min_zone_k"] for row in tuned),
                policy_ms_per_step=sum(row["policy_ms_per_step"] * row["steps"] for row in tuned)
                                   / sum(row["steps"] for row in tuned))


def evaluate(source, train_folder):
    locked = lock_candidate(train_folder)
    dev = configured_dev(source)
    dev_base = [reference_trace(source, "dev", job) for job in dev]
    print(f"Đã khóa đúng một ứng viên v16. SHA-256 {locked['lock_sha256']}.", flush=True)
    policy = importlib.import_module("hvac.policies.v16_cma.policy").V16Policy
    baseline = tune.registry_base("hvac:v6")
    breakdown.STARTER = tune.starter_root()
    path = tune.OUT / "gates" / locked["lock_sha256"]
    fast = fast_jobs(source)
    fast_base = [measured_row(path / "fast_6", "base", job, baseline, source_sha(DEV_BASE)) for job in fast]
    fast_result = [measured_row(path / "fast_6", "v16", job, policy, locked["lock_sha256"], ref)
                   for job, ref in zip(fast, fast_base, strict=True)]
    tune.freeze(path / "fast_6.json", comparison(fast_base, fast_result))
    results = [measured_row(path / "dev_14", "v16", job, policy, locked["lock_sha256"], ref)
               for job, ref in zip(dev, dev_base, strict=True)]
    tune.freeze(path / "dev_14.json", comparison(dev_base, results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--train-folder", type=Path)
    group.add_argument("--check-reference", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    if args.check_reference:
        rows = [reference_trace(source, "dev", job) for job in configured_dev(source)]
        print(f"Đã xác minh {len(rows)} biên nhận dev_14, điểm nền {np.mean([r['score'] for r in rows]):.8f}.")
        return
    with tune.exclusive(tune.OUT / "stage_b_gates.lock"):
        evaluate(source, args.train_folder.resolve())


if __name__ == "__main__":
    main()
