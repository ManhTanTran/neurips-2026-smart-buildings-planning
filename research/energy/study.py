"""Chấm các nhánh năng lượng theo cặp trên tập sàng lọc và tập phát triển."""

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

from . import breakdown
from .external.heat_balance_dispatch import HeatBalanceDispatchPolicy
from research.occupancy.base_policy import ColdTankPolicy, ROOT, STARTER
from research.occupancy.benchmark_p0 import write_atomic, write_json
from research.occupancy.benchmark_recovery import identity, read_json, source_hashes
from research.occupancy.make_dataset import MIB, memory_available, room_count, wait_for_memory
from research.occupancy.validate_recovery import development_cases


RUN = ROOT / "experiments/energy/study"
REPORTS = ROOT / "reports/energy"
SCREEN = tuple(f"building_train_8/{name}" for name in
               ("atlanta_1", "denver_6", "fairbanks_8", "phoenix_4", "singapore_7"))
COMPONENTS = ("comfort", "energy", "carbon")
CLIMATES = dict(atlanta="Atlanta", denver="Denver", fairbanks="Fairbanks",
                minneapolis="Minneapolis", phoenix="Phoenix", singapore="Singapore")
BASE_TYPES = {"cold": ColdTankPolicy, "hbd": HeatBalanceDispatchPolicy}
HBD_SOURCE = Path(__file__).with_name("external") / "heat_balance_dispatch.py"
HBD_SCREEN_SHA256 = "afafa90509e34ed0876b5db23aba08a5cc3e60f777b680c617ff9c93fcdd3834"


def jobs(suite):
    if suite == "screen":
        return [(case, STARTER / "smart_buildings/training_scenarios" / case / "config.gin", 1440, 72001)
                for case in SCREEN]
    return [(row.case, Path(row.config), row.steps, row.seed) for row in development_cases()]


def policy_type(arm):
    if arm.startswith("hvac:"):
        from hvac.registry import policy_type as hvac_policy_type

        return hvac_policy_type(arm.removeprefix("hvac:"))
    if arm in BASE_TYPES:
        return BASE_TYPES[arm]
    from .policies import build_policy

    return build_policy(arm)


def arm_directory(suite, arm):
    if arm.startswith("hvac:"):
        from hvac.registry import version

        version_id = version(arm.removeprefix("hvac:"))["id"]
        return ROOT / "experiments/hvac/study" / suite / version_id
    return RUN / suite / arm


def out_path(suite, arm, case):
    return arm_directory(suite, arm) / (case.replace("/", "__") + ".npz")


def original_screen_path(arm, case):
    suffix = "" if arm == "cold" else "-HeatBalanceDispatchPolicy"
    return breakdown.OUTPUT / (case.replace("/", "__") + suffix + ".npz")


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(suite, arm, job):
    case, config, steps, seed = job
    inputs = [Path(breakdown.__file__), config,
              config.with_name("zone_map.npy"), config.with_name("floor_plan.npy")]
    if arm.startswith("hvac:"):
        from hvac.registry import source_paths

        inputs.extend(source_paths(arm.removeprefix("hvac:")))
        entries = [(path.relative_to(ROOT).as_posix(), file_sha(path)) for path in inputs]
        payload = (suite, arm, case, steps, seed, entries)
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()
    if arm not in BASE_TYPES:
        inputs.append(Path(__file__).with_name("policies.py"))
    if arm.startswith("hbd"):
        inputs.append(HBD_SOURCE)
    if arm.startswith("cold") or "p6" in arm:
        inputs.append(Path(__file__).parent.parent / "occupancy/base_policy.py")
    if "p6" in arm:
        from research.occupancy.benchmark_recovery import MODEL

        inputs.extend((MODEL, *(Path(__file__).parent.parent / "occupancy" / name
                                 for name in ("online.py", "occupancy_policy.py", "recovery_policy.py"))))
    payload = (suite, arm, case, steps, seed, [file_sha(path) for path in inputs])
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def write_trace(suite, arm, job, key):
    case, config, steps, seed = job
    data, scale = breakdown.run(config, steps, seed, policy_type(arm))
    path = out_path(suite, arm, case)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.stem}-{os.getpid()}.npz")
    np.savez(temporary, fingerprint=key, **data, **scale)
    temporary.replace(path)
    if suite == "screen" and arm == "hbd" and not original_screen_path(arm, case).exists():
        original = original_screen_path(arm, case)
        temporary = original.with_name(f".{original.stem}-{os.getpid()}.npz")
        np.savez(temporary, **data, **scale)
        temporary.replace(original)
    print(f"Đã lưu {arm}, {case}, {steps} bước, {scale['seconds']:.0f} giây.", flush=True)


def historical_dev(suite, arm):
    if suite != "dev" or arm not in ("cold", "cold-p6"):
        return {}
    from research.occupancy.benchmark_recovery import RUN as OCCUPANCY_RUN

    with (OCCUPANCY_RUN / "p5_1.json").open(encoding="utf-8") as stream:
        hashes = json.load(stream)["hashes"]
    if hashes != source_hashes():
        raise ValueError("Mã hoặc mô hình chưa khớp lượt P5.1 đã lưu.")
    source_arm = {"cold": "base", "cold-p6": "19"}[arm]
    rows = {}
    for episode in development_cases():
        snapshot = read_json(episode.path(source_arm))
        if snapshot["fingerprint"] != identity(episode, source_arm, hashes):
            raise ValueError(f"Lượt P5.1 không khớp cấu hình ở {episode.case}.")
        aggregate = np.array([sum(row[f"{part}_sum"] for row in snapshot["phases"].values()) / episode.steps
                              for part in COMPONENTS])
        if not np.isclose(aggregate.sum(), snapshot["score"], atol=1.e-8, rtol=1.e-6):
            raise ValueError(f"Điểm thành phần P5.1 không khớp ở {episode.case}.")
        rows[episode.case] = dict(parts=aggregate, score=snapshot["score"], seconds=snapshot["seconds"],
                                  initial_sha=snapshot["initial_sha"], occupancy_sha=snapshot["occupancy_sha"])
    return rows


def hvac_results_source(suite, arm):
    if not arm.startswith("hvac:"):
        return {}
    from hvac.registry import source_sha, version

    row = version(arm.removeprefix("hvac:"))
    entry = row.get("results_from", {}).get(suite)
    parity = row.get("parity") or {}
    if not entry or not parity.get("ok") or parity.get("source_sha256") != source_sha(row["id"]):
        return {}
    return entry


def archived_results(suite, arm):
    archive = hvac_results_source(suite, arm).get("json_folder")
    if archive:
        from tools.archived_results import cma_rows

        return cma_rows(archive, jobs(suite), COMPONENTS, read_json)
    return historical_dev(suite, arm)


def trace_path(suite, arm, job):
    case, _, _, _ = job
    path = out_path(suite, arm, case)
    if path.is_file():
        with np.load(path, allow_pickle=False) as data:
            if str(data["fingerprint"]) == fingerprint(suite, arm, job):
                return path
    source = hvac_results_source(suite, arm).get("arm")
    if source:
        if source.startswith("hvac:"):
            raise ValueError(f"Nguồn trace phải là nhánh cũ: {source}.")
        if suite == "screen" and source == "hbd":
            if file_sha(HBD_SOURCE) != HBD_SCREEN_SHA256:
                raise ValueError("Mã HBD đã đổi sau khi ghi kết quả sàng lọc gốc.")
            archived = original_screen_path(source, case)
        else:
            archived = trace_path(suite, source, job)
        if archived is None or not archived.is_file():
            raise FileNotFoundError(f"Thiếu trace cũ hợp lệ cho {arm}, {source}, {case} trong {suite}.")
        return archived
    if suite == "screen" and arm in BASE_TYPES and original_screen_path(arm, case).is_file():
        if arm == "hbd" and file_sha(HBD_SOURCE) != HBD_SCREEN_SHA256:
            raise ValueError("Mã HBD đã đổi sau khi ghi kết quả sàng lọc gốc.")
        return original_screen_path(arm, case)
    return None


def run_batch(suite, arms, max_workers, *, cases=None, reuse_archive=True):
    cases = jobs(suite) if cases is None else cases
    pending = [(arm, job, fingerprint(suite, arm, job), room_count(job[1].with_name("zone_map.npy")))
               for arm in dict.fromkeys(arms) if not (reuse_archive and archived_results(suite, arm))
               for job in cases if trace_path(suite, arm, job) is None]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(f"{suite}: còn {len(pending)} lượt, tối đa {max_workers} lượt song song.", flush=True)

    def required(rooms):
        return (1900 if suite == "screen" and rooms <= 30 else 768 + max(1400, 18 * rooms)) * MIB

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        active = {}
        while pending or active:
            if pending and len(active) < max_workers:
                if not active:
                    wait_for_memory(min(required(row[3]) for row in pending))
                available = memory_available()
                large_active = any(rooms > 100 for rooms in active.values())
                # Khi RAM thấp, chạy tòa nhỏ đang chờ thay vì xếp hàng sau một tòa lớn.
                index = next((i for i, (*_, rooms) in enumerate(pending)
                              if len(active) < (2 if rooms > 100 or large_active else max_workers)
                              and available >= required(rooms)), None)
                if index is not None:
                    arm, job, key, rooms = pending.pop(index)
                    call = [sys.executable, "-X", "utf8", "-B", "-m", "research.energy.study", "worker", suite, arm,
                            job[0], key]
                    active[pool.submit(subprocess.run, call, cwd=ROOT, env=env, check=True)] = rooms
                    time.sleep(4)
            if active:
                done, _ = wait(active, timeout=8, return_when=FIRST_COMPLETED)
                for future in done:
                    future.result()
                    del active[future]


def read_results(suite, arm):
    previous = archived_results(suite, arm)
    if previous:
        return previous
    output = {}
    for job in jobs(suite):
        case, _, steps, seed = job
        path = trace_path(suite, arm, job)
        if path is None:
            raise FileNotFoundError(f"Thiếu kết quả {arm}, {case} trong {suite}.")
        with np.load(path, allow_pickle=False) as data:
            parts = np.column_stack([data[key] for key in COMPONENTS])
            hours = data["hour"]
            score = data["score"] if "score" in data else parts.sum(axis=1)
            if (parts.shape != (steps, len(COMPONENTS)) or not np.isfinite(parts).all() or
                    not np.allclose(score, parts.sum(axis=1), atol=1.e-8, rtol=1.e-6) or
                    ("seed" in data and int(data["seed"]) != seed)):
                raise ValueError(f"Điểm hoặc cấu hình không hợp lệ trong {path}.")
            output[case] = dict(parts=parts.mean(axis=0), score=float(score.mean()),
                                hours=hours, weekdays=data["weekday"], people=data["people"],
                                trace=score, by_hour=np.bincount(hours.astype(int), weights=score, minlength=24) / steps)
            for name in ("initial_sha", "occupancy_sha", "action_sha", "seconds", "policy_diagnostics"):
                if name in data:
                    output[case][name] = data[name].item()
    return output


def relative(base, candidate):
    return float(np.mean(candidate) / np.mean(base) - 1.)


def compare(suite, reference, candidate, min_gain):
    controls, results = (read_results(suite, arm) for arm in (reference, candidate))
    pairs = []
    for case, control in controls.items():
        result = results[case]
        for field in ("hours", "weekdays", "people", "initial_sha", "occupancy_sha"):
            if field in control and field in result and not np.array_equal(control[field], result[field]):
                raise ValueError(f"Cặp không khớp {field} ở {case}.")
        pairs.append((case, control, result))
    base = np.array([left["score"] for _, left, _ in pairs])
    new = np.array([right["score"] for _, _, right in pairs])
    overall = relative(base, new)
    changes = [tuple(right["parts"] - left["parts"]) for _, left, right in pairs]
    comfort, energy, carbon = np.mean(changes, axis=0)
    saved = -(energy + carbon)
    mix_ok = comfort <= 0. or (saved > 0. and comfort <= .25 * saved)
    climate_keys = [case.split("/")[1].split("_")[0] for case, _, _ in pairs]
    per_climate = {name: relative(base[keep], new[keep]) for name in sorted(set(climate_keys))
                   for keep in [np.array(climate_keys) == name]}
    failed = [name for name, delta in per_climate.items() if delta > .01]
    eligible = overall < 0. and overall <= -min_gain and mix_ok and not failed
    samples = np.random.default_rng(72001).integers(len(pairs), size=(5000, len(pairs)))
    low, high = np.quantile(new[samples].mean(axis=1) / base[samples].mean(axis=1) - 1., [.025, .975])
    return dict(suite=suite, reference=reference, candidate=candidate, min_gain=min_gain, total=overall,
                mean_base=float(base.mean()), mean_candidate=float(new.mean()), per_climate=per_climate,
                failed_climates=failed, comfort_delta=float(comfort), energy_delta=float(energy),
                carbon_delta=float(carbon), comfort_gate=bool(mix_ok), bootstrap=[float(low), float(high)],
                passed=bool(eligible), pairs=pairs)


def report_comparison(result, include_hours=False):
    pairs = result["pairs"]
    count = len(pairs)
    low, high = result["bootstrap"]
    lines = [f"### {result['candidate']} so với {result['reference']} ({count} cặp)", "",
             f"Điểm trung bình {result['mean_base']:.8f} → {result['mean_candidate']:.8f} "
             f"({result['total']:+.3%}). Kết quả **{'đạt' if result['passed'] else 'không đạt'}** điều kiện.", "",
             f"Bootstrap ghép cặp theo kịch bản cho khoảng mô tả {low:+.3%} đến {high:+.3%}."
             + (" Khoảng chứa 0 nên mức đổi điểm còn nhạy với các cặp trong tập này." if low <= 0. <= high else ""), "",
             f"Tiện nghi đổi {result['comfort_delta']:+.8f}, năng lượng đổi {result['energy_delta']:+.8f}, "
             f"carbon đổi {result['carbon_delta']:+.8f} theo điểm trung bình mỗi bước. "
             f"Điều kiện phạt tiện nghi {'đạt' if result['comfort_gate'] else 'không đạt'}.", "",
             "| Kịch bản | Điểm nền | Điểm thử | Đổi điểm | Tiện nghi nền → thử | Năng lượng nền → thử | Carbon nền → thử |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for case, left, right in pairs:
        parts = " | ".join(f"{before:.8f} → {after:.8f}" for before, after in zip(left["parts"], right["parts"], strict=True))
        lines.append(f"| `{case}` | {left['score']:.8f} | {right['score']:.8f} | {right['score'] / left['score'] - 1:+.3%} "
                     f"| {parts} |")
    lines += ["", "Trung bình từng khí hậu. " + ", ".join(f"{CLIMATES[name]} {value:+.3%}"
                                                           for name, value in result["per_climate"].items()) + "."]
    if include_hours and any("by_hour" not in row for _, left, right in pairs for row in (left, right)):
        lines += ["", "Kết quả lưu trữ chỉ có điểm tổng hợp mỗi cặp nên thiếu dữ liệu để lập bảng theo giờ."]
        include_hours = False
    if include_hours:
        lines += ["", "Mỗi ô là điểm nền → điểm thử do giờ đó đóng góp trên 1.000 bước toàn lượt. "
                   "Khung 05–07 gồm các giờ bắt đầu lúc 05:00 và 06:00.", "",
                   "| Giờ | " + " | ".join(CLIMATES[case.split("/")[1].split("_")[0]] for case, _, _ in pairs) + " |",
                   "| --- | " + " | ".join("---:" for _ in pairs) + " |"]
        for name, keep in [("**05–07**", [5, 6]), *((f"{hour:02d}:00", [hour]) for hour in range(24))]:
            cells = [f"{left['by_hour'][keep].sum() * 1000:.4f} → {right['by_hour'][keep].sum() * 1000:.4f}"
                     for _, left, right in pairs]
            lines.append("| " + " | ".join([name, *cells]) + " |")
    return "\n".join(lines)


def run_comparisons(suite, reference, candidates, report, *, max_workers=2, min_gain=0., hours=False):
    run_batch(suite, [reference, *candidates], max_workers)
    comparisons = [compare(suite, reference, arm, min_gain) for arm in candidates]
    summary = [{name: value for name, value in row.items() if name != "pairs"} for row in comparisons]
    RUN.mkdir(parents=True, exist_ok=True)
    write_json(RUN / (report + ".json"), summary)
    REPORTS.mkdir(parents=True, exist_ok=True)
    sections = [f"# {report.upper()} — So sánh theo cặp",
                "Sàng lọc trên một tòa, 1.440 bước mỗi lượt, cùng seed 72001." if suite == "screen"
                else "Tập phát triển P5.1 gồm 14 cặp, 8.640 bước mỗi lượt, cùng seed 71004."]
    if report in ("e1", "e1-dev"):
        sections.append("HBD là Heat-Balance Dispatch của nmindui, phiên bản 2, giấy phép Apache-2.0. "
                        "[Notebook nguồn](https://www.kaggle.com/code/nmindui/smartbuildingbynmindui)")
    sections += [report_comparison(result, include_hours=hours) for result in comparisons]
    write_atomic(REPORTS / (report + ".md"), "\n\n".join(sections) + "\n")
    for result in comparisons:
        print(f"{result['candidate']}: {result['total']:+.3%}, {'qua' if result['passed'] else 'không qua'}.", flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    worker = commands.add_parser("worker")
    runner = commands.add_parser("run")
    for command in (worker, runner):
        command.add_argument("suite", choices=("screen", "dev"))
    worker.add_argument("arm")
    worker.add_argument("case")
    worker.add_argument("key")
    runner.add_argument("reference")
    runner.add_argument("candidates", nargs="+")
    runner.add_argument("--workers", type=int, default=2, choices=(1, 2, 3))
    runner.add_argument("--min-gain", type=float, default=0.)
    runner.add_argument("--hours", action="store_true")
    runner.add_argument("--report", required=True)
    args = parser.parse_args()
    if args.command == "worker":
        job = next(row for row in jobs(args.suite) if row[0] == args.case)
        write_trace(args.suite, args.arm, job, args.key)
        return
    run_comparisons(args.suite, args.reference, args.candidates, args.report,
                    max_workers=args.workers, min_gain=args.min_gain, hours=args.hours)


if __name__ == "__main__":
    main()
