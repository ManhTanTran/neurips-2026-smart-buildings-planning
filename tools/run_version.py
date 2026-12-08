"""Chấm một phiên bản HVAC với phiên bản cha bằng bộ chạy nghiên cứu."""

import argparse
from collections import Counter

import numpy as np

from hvac.registry import ROOT, version
from research.energy import study
from research.occupancy.benchmark_p0 import write_json
from research.occupancy.make_dataset import MIB, memory_available

from .update_versions import update


def suite_record(suite, scores):
    jobs = study.jobs(suite)
    _, _, steps, seed = jobs[0]
    count_key = "cases" if suite == "screen" else "pairs"
    return {count_key: len(jobs), "steps": steps, "seed": seed,
            "mean": float(np.mean([row["score"] for row in scores.values()])),
            "delta_vs_parent_pct": None, "bootstrap_pct": None}


def paired_record(suite, result, parent):
    pairs = result["pairs"]
    record = suite_record(suite, {case: right for case, _, right in pairs})
    counts = Counter(study.CLIMATES[case.split("/")[1].split("_")[0]] for case, _, _ in pairs)
    return {**record, "against": parent, "mean_parent": result["mean_base"],
            "delta_vs_parent_pct": 100 * result["total"], "bootstrap_pct": [100 * value for value in result["bootstrap"]],
            "per_climate_pct": {study.CLIMATES[key]: 100 * value for key, value in result["per_climate"].items()},
            "climate_counts": dict(counts), "passed": result["passed"], "comfort_gate": result["comfort_gate"],
            "component_delta": {key: result[f"{key}_delta"] for key in study.COMPONENTS},
            "failed_climates": [study.CLIMATES[key] for key in result["failed_climates"]],
            "missing_hourly": any("by_hour" not in row for _, left, right in pairs for row in (left, right)),
            "pairs_data": [dict(case=case, parent=left["score"], candidate=right["score"],
                                delta_pct=100 * (right["score"] / left["score"] - 1.))
                           for case, left, right in pairs]}


def check_archive(who, workers):
    suite = "dev"
    arm = f"hvac:{who}"
    previous = study.archived_results(suite, arm)
    if not previous:
        raise ValueError(f"{who} chưa có điểm CMA-ES đủ điều kiện dùng lại.")
    # Một ca phát triển 40 phòng đã có đủ checksum và điểm lưu.
    job = next(row for row in study.jobs(suite) if row[0] == "building_0610/denver_1")
    study.run_batch(suite, (arm,), workers, cases=[job], reuse_archive=False)
    case = job[0]
    path = study.trace_path(suite, arm, job)
    with np.load(path, allow_pickle=False) as trace:
        actual = {key: str(trace[key]) for key in ("initial_sha", "occupancy_sha", "action_sha")}
        actual["score"] = float(trace["score"].mean())
    archived = {key: previous[case][key] for key in actual}
    differences = [key for key in actual if actual[key] != archived[key]]
    receipt = dict(case=case, steps=job[2], seed=job[3], actual=actual, archived=archived,
                   fingerprint=study.fingerprint(suite, arm, job), ok=not differences)
    write_json(ROOT / "experiments/hvac/cma_crosscheck.json", receipt)
    if differences:
        raise ValueError(f"Dừng bàn giao kết quả CMA-ES: {case} lệch {', '.join(differences)}.")
    update(who, {"archive_check": receipt})
    print(f"V3 khớp action_sha và điểm với CMA-ES trên {case}, {job[2]} bước, seed {job[3]}.", flush=True)


def run(who, suite, workers, baseline_only=False):
    row = version(who)
    parent = row["parent"]
    candidate = f"hvac:{who}"
    if parent is None or baseline_only:
        study.run_batch(suite, (candidate,), workers)
        # Mục đã có so sánh lưu từ nguồn độc lập được giữ nguyên.
        if row[suite]["mean"] is None:
            update(who, {suite: suite_record(suite, study.read_results(suite, candidate))})
        return

    reference = f"hvac:{parent}"
    study.run_batch(suite, (reference, candidate), workers)
    result = study.compare(suite, reference, candidate, 0.)
    record = paired_record(suite, result, parent)
    fields = {suite: record}
    if suite == "dev" and who in {"v4", "v5"}:
        fields["decision"] = "giữ" if result["passed"] else "loại"
        reasons = []
        if result["total"] >= 0.:
            reasons.append("Điểm trung bình không giảm.")
        if record["failed_climates"]:
            reasons.append("Điểm tăng quá 1% ở " + ", ".join(record["failed_climates"]) + ".")
        if not result["comfort_gate"]:
            reasons.append("Tiện nghi tăng quá 25% phần tiết kiệm năng lượng và carbon.")
        fields["decision_reason"] = " ".join(reasons) or "Đạt cả ba điều kiện phát triển."
    update(who, fields)
    print(study.report_comparison(result, include_hours=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", metavar="PHIÊN_BẢN")
    parser.add_argument("--suite", choices=("screen", "dev"), required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--baseline-only", action="store_true", help="Chỉ chấm ứng viên để chuẩn bị bản đối chứng.")
    mode.add_argument("--check-archive", action="store_true", help="Chạy lại một cặp dev của v3 để đối chiếu CMA-ES.")
    args = parser.parse_args()
    if args.check_archive and (args.suite != "dev" or args.version != "v3"):
        parser.error("--check-archive chỉ áp dụng cho v3 --suite dev.")
    print(f"RAM trống trước khi chấm: {memory_available() // MIB} MiB.", flush=True)
    if args.check_archive:
        check_archive(args.version, args.workers)
    else:
        run(args.version, args.suite, args.workers, args.baseline_only)


if __name__ == "__main__":
    main()
