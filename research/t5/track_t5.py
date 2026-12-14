"""Cổng chấm T5. Mỗi lượt lưu một tệp để tiếp tục sau khi bị ngắt."""
import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from importlib import import_module
import json
import msvcrt
from pathlib import Path
import subprocess
from time import perf_counter_ns, sleep

import numpy as np

from hvac.registry import ROOT

FOLDERS = {
    "v15a": "v15a_aligned_cost", "v15b": "v15b_continuous_ahu", "v15c": "v15c_demand_hws",
    "v15d": "v15d_rls", "v15e": "v15e_value_preflush",
}
FEAT = "hbd_value_v3"
BASE = "v6"
PARTS = ("comfort", "energy", "carbon")
RESULTS = ROOT / "experiments/track-t5"
NOTEBOOK = "kaggle_submission/hbd-value-v3.ipynb"


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd).strip()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def ensure_base():
    path = "hvac/policies/v6_preflush/policy.py"
    for ref in ("main", "HEAD"):
        exists = subprocess.run(["git", "cat-file", "-e", f"{ref}:{path}"], cwd=ROOT, check=False,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if exists.returncode != 0:
            raise ValueError(f"Thiếu v6_preflush tại {ref}.")
    if git("rev-parse", f"main:{path}") != git("rev-parse", f"HEAD:{path}"):
        raise ValueError("Mã nền trong track khác main.")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def pin(path, value):
    if path.exists():
        if json.loads(path.read_bytes()) != value:
            raise ValueError(f"Không khớp bản khóa {path}.")
    else:
        write_json(path, value)


def fast_jobs(source, minneapolis):
    from research.energy.study import SCREEN

    p2 = source / "experiments/occupancy/p2/scenarios"
    candidates = sorted(p.relative_to(p2).parent.as_posix() for p in p2.glob("*/minneapolis_*/config.gin"))
    if minneapolis not in candidates:
        raise ValueError(f"Cần một ca Minneapolis thuộc P2. Hiện có {len(candidates)} ca phù hợp.")
    training = source / "starter-kit/smart_buildings/training_scenarios"
    return [(case, training / case / "config.gin", 1440, 72001) for case in SCREEN] + [
        (minneapolis, p2 / minneapolis / "config.gin", 1440, 72001),
    ]


def dev_jobs(source):
    from research.occupancy import validate_recovery as validation

    from unittest.mock import patch

    data = source / validation.DATA.relative_to(ROOT)
    split = source / validation.SPLIT.relative_to(ROOT)
    with patch.multiple(validation, DATA=data, SPLIT=split, SCENARIOS=data / "scenarios"):
        return [(row.case, Path(row.config), row.steps, row.seed) for row in validation.development_cases()]


def feat_code(feat_root):
    rev = git("rev-parse", "b2598ab", cwd=feat_root).decode()
    if git("rev-parse", "HEAD", cwd=feat_root).decode() != rev:
        raise ValueError("Checkout đối chiếu đã đổi commit.")
    # Đọc blob ngay từ commit để cố định cả mã và trọng số nhúng.
    raw = subprocess.check_output(["git", "show", f"{rev}:{NOTEBOOK}"], cwd=feat_root)
    return raw, rev


def controller(arm, feat_root):
    from hvac.registry import policy_type

    if arm == BASE:
        return policy_type(arm)
    if arm == FEAT:
        from tools.parity import notebook_policy

        raw, _ = feat_code(feat_root)
        return notebook_policy(json.loads(raw))
    return getattr(import_module(f"hvac.policies.{FOLDERS[arm]}.policy"), f"{arm.upper()}Policy")


def lock_source(arm, feat_root):
    from hvac.registry import source_paths
    from tools.build_notebook import source_cells

    if arm == FEAT:
        raw, rev = feat_code(feat_root)
        return {"commit": rev, "notebook_sha256": sha256(raw).hexdigest()}
    paths = set(source_paths(BASE))
    if arm != BASE:
        for module in source_cells(controller(arm, feat_root).__module__):
            path = ROOT.joinpath(*module.split("."))
            paths.add(path / "__init__.py" if path.is_dir() else path.with_suffix(".py"))
    files = {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}
    return {"files": files, "sha256": sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()}


def jobs_key(jobs):
    return {case: {"steps": steps, "seed": seed,
                   "sha256": {name: digest(config.with_name(name)) for name in
                              ("config.gin", "zone_map.npy", "floor_plan.npy")}}
            for case, config, steps, seed in jobs}


def read_trace(path, steps, seed):
    with np.load(path, allow_pickle=False) as data:
        required = (*PARTS, "score", "hour", "weekday", "people", "initial_sha", "occupancy_sha", "steps", "seed")
        if not set(required) <= set(data.files) or int(data["steps"]) != steps or int(data["seed"]) != seed:
            raise ValueError(f"Trace lệch cấu hình {path}.")
        fields = {key: data[key] for key in data.files}
    values = [fields[name] for name in (*PARTS, "score", "hour", "weekday", "people")]
    if any(v.shape != (steps,) or not np.isfinite(v).all() for v in values):
        raise ValueError(f"Trace thiếu bước hoặc có NaN tại {path}.")
    if not np.allclose(sum(fields[name] for name in PARTS), fields["score"], atol=1e-8, rtol=1e-6):
        raise ValueError(f"Điểm thành phần không khớp tại {path}.")
    return fields


def archived_dev(jobs, archive):
    from hvac.registry import source_paths
    from research.energy import breakdown

    # Tái tạo fingerprint của study bằng đường dẫn tương đối như trong T0.
    result = {}
    for job in jobs:
        case, _, steps, seed = job
        path = archive / (case.replace("/", "__") + ".npz")
        trace = read_trace(path, steps, seed)
        inputs = [Path(breakdown.__file__), job[1], job[1].with_name("zone_map.npy"),
                  job[1].with_name("floor_plan.npy")]
        inputs.extend(source_paths(BASE))
        rel = Path("experiments/research-iteration-2/scenario-preflight-v1/scenarios") / case
        entries = [(p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else
                    (rel / p.name).as_posix(), digest(p)) for p in inputs]
        payload = ("dev", "hvac:v6", case, steps, seed, entries)
        expected = sha256(json.dumps(payload).encode()).hexdigest()
        if str(trace.get("fingerprint")) != expected:
            raise ValueError(f"Không khớp nguồn v6 đã lưu ở {case}.")
        result[case] = trace
    return result


@contextmanager
def exclusive():
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "track.lock").open("a+b") as stream:
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def wait_for_slot():
    from research.occupancy.make_dataset import MIB, memory_available

    cmd = ("Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%.exe'\" | "
           "Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress")
    while True:
        raw = subprocess.check_output(["pwsh", "-NoProfile", "-Command", cmd])
        processes = json.loads(raw) if raw.strip() else []
        if isinstance(processes, dict):
            processes = [processes]
        parents = {p["ParentProcessId"] for p in processes}
        modules = ("research.energy.", "research.occupancy.", "smart_buildings.", "research.iteration2.")
        active = sum(p["ProcessId"] not in parents and any(m in (p["CommandLine"] or "") for m in modules)
                     for p in processes if "track_t5" not in (p["CommandLine"] or ""))
        free = memory_available() // MIB
        if free >= 4096 and active < 3:
            return
        print(f"Đang chờ tài nguyên. RAM trống {free} MiB, {active} worker nghiên cứu khác.", flush=True)
        sleep(30)


def run_arm(suite, arm, jobs, source, feat_root):
    from research.energy import breakdown

    breakdown.STARTER = source / "starter-kit"
    policy = controller(arm, feat_root)
    baseline = controller(BASE, feat_root)
    path = RESULTS / suite / arm
    source_lock = lock_source(arm, feat_root)
    config_lock = jobs_key(jobs)
    pin(path / "locked.json", {"source": source_lock, "jobs": config_lock,
                               "runner_sha256": digest(Path(__file__)),
                               "scorer_sha256": digest(Path(breakdown.__file__))})
    lock_sha = digest(path / "locked.json")
    output = {}
    for case, config, steps, seed in jobs:
        target = path / (case.replace("/", "__") + ".npz")
        if not target.exists():
            wait_for_slot()
            disabled = type("TatThanhPhan", (policy,), {"COMPONENT_ENABLED": False}) if arm in FOLDERS else None
            elapsed = np.empty(steps, dtype=np.int64)
            active = np.zeros(steps, dtype=bool)
            position = 0

            class TimedPolicy(policy):
                def __init__(self, meta, spec):
                    super().__init__(meta, spec)
                    if disabled is not None:
                        self._disabled = disabled(meta, spec)
                        self._base = baseline(meta, spec)

                def get_action(self, obs):
                    nonlocal position
                    self.t5_active_step = False
                    started = perf_counter_ns()
                    result = super().get_action(obs)
                    elapsed[position] = perf_counter_ns() - started
                    if arm == FEAT:
                        active[position] = bool(np.any(self._step_lambda_cool > 0))
                    else:
                        active[position] = bool(self.t5_active_step)
                    position += 1
                    if self.stats.get("guarded_steps", 0):
                        raise ValueError(f"Policy dùng lệnh dự phòng ở bước {position} của {case}.")
                    if disabled is not None:
                        left, right = self._disabled.get_action(obs), self._base.get_action(obs)
                        if any(left[key].dtype != value.dtype or left[key].shape != value.shape
                               or left[key].tobytes() != value.tobytes() for key, value in right.items()):
                            raise ValueError(f"Lệnh khi tắt thành phần sai ở bước {position} của {case}.")
                    return result

            data, meta = breakdown.run(config, steps, seed, TimedPolicy)
            if position != steps:
                raise ValueError(f"Số bước điều khiển sai ở {case}.")
            temporary = target.with_suffix(".tmp.npz")
            np.savez_compressed(temporary, **data, **meta, t5_active=active, t5_elapsed_ns=elapsed,
                                t5_lock_sha256=lock_sha)
            temporary.replace(target)
            print(f"Đã lưu {suite}, {arm}, {case}, {steps} bước.", flush=True)
        trace = read_trace(target, steps, seed)
        if str(trace.get("t5_lock_sha256")) != lock_sha:
            raise ValueError(f"Trace khác bản khóa T5 tại {target}.")
        output[case] = trace
    return output


def compare(controls, candidates, suite):
    buildings = sorted({case.split("/")[0] for case in controls})
    climate = {case: case.split("/")[1].rsplit("_", 1)[0] for case in controls}
    rows = {}
    for case, left in controls.items():
        right = candidates[case]
        for key in ("initial_sha", "occupancy_sha", "hour", "weekday", "people"):
            if not np.array_equal(left[key], right[key]):
                raise ValueError(f"Cặp {case} không khớp {key}.")
        rows[case] = {**{key: [float(left[key].mean()), float(right[key].mean())] for key in ("score", *PARTS)},
                      "active_steps": int(right["t5_active"].sum()),
                      "policy_ms": {key: float(value / 1e6) for key, value in
                                    zip(("mean", "p95", "max"),
                                        (right["t5_elapsed_ns"].mean(), np.quantile(right["t5_elapsed_ns"], 0.95),
                                         right["t5_elapsed_ns"].max()), strict=True)}}

    def summary(cases):
        values = {key: np.mean([rows[c][key] for c in cases], axis=0).tolist() for key in ("score", *PARTS)}
        return values | {"delta_pct": 100 * (values["score"][1] / values["score"][0] - 1)}

    by_building = np.array([np.sum([rows[c]["score"] for c in rows if c.split("/")[0] == b], axis=0)
                            for b in buildings])
    draws = np.random.default_rng(72001).integers(len(buildings), size=(10000, len(buildings)))
    sums = by_building[draws].sum(axis=1)
    ci = (100 * np.quantile(sums[:, 1] / sums[:, 0] - 1, [0.025, 0.975])).tolist()
    overall = summary(list(rows))
    groups = {name: summary([c for c in rows if climate[c] == name]) for name in sorted(set(climate.values()))}
    winter = [c for c in rows if climate[c] in ("fairbanks", "minneapolis")]
    change = {key: overall[key][1] - overall[key][0] for key in PARTS}
    saved = -change["energy"] - change["carbon"]
    gates = {"mean": overall["delta_pct"] < 0,
             "climates": all(row["delta_pct"] <= 0.5 for row in groups.values()),
             "comfort": change["comfort"] <= 0 or (saved > 0 and change["comfort"] <= 0.25 * saved),
             "runtime": max(row["policy_ms"]["max"] for row in rows.values()) < 8.0}
    if suite == "dev_14":
        gates["uncertainty"] = ci[1] < 0 or overall["delta_pct"] <= -0.5
    return {"cases": len(rows), "buildings": len(buildings), "mean": overall, "bootstrap_pct": ci,
            "per_climate": groups, "climate_counts": dict(Counter(climate.values())),
            "winter": summary(winter), "component_delta": change, "rows": rows,
            "gates": gates, "passed": all(gates.values())}


def package_candidate(arm, source, feat_root):
    from unittest.mock import patch

    from research.energy import package
    from tools import build_notebook, parity

    policy = controller(arm, feat_root)
    lookup = build_notebook.policy_type

    def policy_type(version):
        return policy if version == arm else lookup(version)

    metadata = {"folder": FOLDERS[arm], "change": "Ứng viên T5 đã qua dev_14"}
    p2 = source / "experiments/occupancy/p2"
    receipt = json.loads((p2 / "verified.json").read_bytes())
    sample = next(row for row in receipt["rollouts"] if row["split"] == "selection")
    starter = source / "starter-kit"
    with (patch.object(build_notebook, "policy_type", policy_type),
          patch.object(build_notebook, "version", lambda _: metadata),
          patch.object(package, "STARTER", starter),
          patch.object(parity, "STARTER", starter), patch.object(parity, "P2", p2)):
        book = build_notebook.make_notebook(arm)
        checked = parity.verify_actions(policy, {arm: parity.notebook_policy(book)}, sample)

    path = ROOT / f"experiments/hvac/notebooks/{arm}.ipynb"
    write_json(path, book)
    checked.update(ok=True, notebook=path.relative_to(ROOT).as_posix(), sha256=digest(path))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["fast_6", "dev_14"])
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--feat", type=Path, required=True)
    parser.add_argument("--dev-archive", type=Path)
    parser.add_argument("--minneapolis")
    parser.add_argument("--only-feat", action="store_true")
    args = parser.parse_args()
    ensure_base()
    with exclusive():
        if args.suite == "fast_6":
            if args.only_feat:
                parser.error("Bản feat chỉ chấm trên dev_14.")
            jobs = fast_jobs(args.source, args.minneapolis)
            controls = run_arm(args.suite, BASE, jobs, args.source, args.feat)
            arms = list(FOLDERS)
        else:
            if args.dev_archive is None:
                parser.error("Cần thư mục --dev-archive của kết quả v6 từ T0.")
            jobs = dev_jobs(args.source)
            controls = archived_dev(jobs, args.dev_archive)
            arms = [FEAT]
            if not args.only_feat:
                ranked = []
                for arm in FOLDERS:
                    fast = json.loads((RESULTS / "fast_6" / f"{arm}.json").read_bytes())
                    if fast["source"] != lock_source(arm, args.feat):
                        raise ValueError(f"Mã {arm} đã đổi sau fast_6.")
                    if fast["passed"]:
                        ranked.append((fast["mean"]["delta_pct"], arm))
                arms += [arm for _, arm in sorted(ranked)[:3]]
            pin(RESULTS / "dev_14" / ("feat.json.lock" if args.only_feat else "candidates.json"),
                {"source": {arm: lock_source(arm, args.feat) for arm in arms}, "jobs": jobs_key(jobs)})
        for arm in arms:
            rows = run_arm(args.suite, arm, jobs, args.source, args.feat)
            result = compare(controls, rows, args.suite)
            if args.suite == "dev_14" and arm in FOLDERS and result["passed"]:
                result["packaged"] = package_candidate(arm, args.source, args.feat)
            write_json(RESULTS / args.suite / f"{arm}.json", result | {"source": lock_source(arm, args.feat)})
            verdict = "qua" if result["passed"] else "loại"
            print(f"{arm} {verdict}, đổi {result['mean']['delta_pct']:+.4f}%.", flush=True)


if __name__ == "__main__":
    main()
