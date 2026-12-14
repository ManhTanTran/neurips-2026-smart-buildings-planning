"""Tiếp tục R3–R5 tuần tự sau khi kết quả R2.6 đã khóa."""

import argparse
from pathlib import Path
import subprocess
import sys

import yaml

from continue_iteration2_r2 import REPORTS, RUNS, lock_base
from evaluate_iteration2 import FULL_STEPS, ROOT, SPLIT, read_json, run_lock, sha256
from evaluate_structural_iteration2 import scenario_inventory, verify_checksum
from run_structural_phases import INCUMBENT, SMOKE_PAIRS, locked_definition
from summarize_iteration2_baselines import POLICIES, load_run

HERE = Path(__file__).resolve().parent
PHASES = ("R3", "R4", "R5")


def initial_lock():
    path = REPORTS / "r2_6/locked_base.json"
    if not path.exists():
        raise ValueError("R2.6 chưa khóa controller nền.")
    d3 = RUNS / "r2-d3-baseline-matrix"
    split_hash = verify_checksum(SPLIT)
    pairs = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))["splits"]["D3"]["r2_subset"]
    load_run(d3, pairs, POLICIES)
    lock_base(REPORTS / "r2_5/d3_comparison.json", d3 / "manifest.json", path)
    if read_json(path)["split_sha256"] != split_hash:
        raise ValueError("Controller R2.6 không dùng split hiện tại.")
    return path, split_hash


def validate_phase(path, phase, prior, split_hash):
    report = read_json(path)
    if (report["phase"] != phase or report["prior_lock_sha256"] != sha256(prior)
            or report["split_sha256"] != split_hash or report["prior_definition"] != locked_definition(prior, phase)):
        raise ValueError(f"Khóa {phase} khác chuỗi controller đã xác minh.")
    selected = report["selected_policy"]
    expected = report["prior_definition"] if selected == INCUMBENT else report["policy_definitions"][selected]
    if report["selected_definition"] != expected:
        raise ValueError(f"Cấu hình được chọn của {phase} không nhất quán.")
    if selected != INCUMBENT and not (report["d3"][selected]["pass"] and report["d4"][selected]["pass"]):
        raise ValueError(f"Controller {phase} chưa qua đủ gate.")
    if "D2" not in report["evidence"] or (selected != INCUMBENT and not {"D3", "D4"} <= report["evidence"].keys()):
        raise ValueError(f"Quyết định {phase} thiếu nhóm dữ liệu chấm.")
    for group, evidence in report["evidence"].items():
        folder = Path(evidence["run_directory"])
        manifest_path, scores_path = folder / "manifest.json", folder / "results.json"
        if sha256(manifest_path) != evidence["manifest_sha256"] or sha256(scores_path) != evidence["results_sha256"]:
            raise ValueError(f"Kết quả đã đổi sau gate {phase}/{group}.")
        manifest = read_json(manifest_path)
        cohort = group.split("_")[0]
        pairs, _, _ = scenario_inventory(cohort, "scored", None)
        load_run(folder, pairs, set(manifest["policies"]))
        if manifest["group"] != cohort or manifest["task"] != phase or manifest["steps"] != FULL_STEPS:
            raise ValueError(f"Lượt chấm không khớp {phase}/{group}.")
        if cohort == "D2":
            smoke = evidence["smoke"]
            plan, result = folder / "smoke/manifest.json", folder / "smoke/results.json"
            if sha256(plan) != smoke["manifest_sha256"] or sha256(result) != smoke["results_sha256"]:
                raise ValueError(f"Kết quả smoke đã đổi: {phase}/{group}.")
            setup, rows = read_json(plan), read_json(result)
            expected_cases = {(name, pair) for name in manifest["policies"] for pair in SMOKE_PAIRS}
            if (setup["kind"] != "smoke" or setup["policies"] != manifest["policies"] or setup["steps"] != 12
                    or rows["kind"] != "smoke" or rows["validated_count"] != len(expected_cases)
                    or smoke["count"] != len(expected_cases) or len(rows["episodes"]) != len(expected_cases)
                    or {(row["policy_id"], row["scenario"]) for row in rows["episodes"]
                        if row["status"] == "validated" and row["steps"] == 12
                        and row["manifest_sha256"] == smoke["manifest_sha256"]} != expected_cases):
                raise ValueError(f"Smoke chưa xác minh đủ policy và topology: {phase}/{group}.")
    return report


def write_summary(path, phase, report):
    selected = report["selected_policy"]
    rows = [
        f"# {phase} — Kết quả benchmark", "",
        f"**Kết luận** — {'Giữ incumbent.' if selected == INCUMBENT else f'Chọn `{selected}`.'}", "",
        "Điểm thấp hơn là tốt hơn. D2 sàng lọc và D3/D4 quyết định có thay incumbent hay không.", "",
        "| Ứng viên | Mean D2 | Mean incumbent D2 | D3 | D4 |", "|---|---:|---:|---|---|",
    ]
    for name, screen in report["screen"]["comparisons"].items():
        gate = screen["incumbent"]
        deeper = []
        for group in ("d3", "d4"):
            item = report[group].get(name)
            deeper.append("–" if item is None else "PASS" if item["pass"] else "STOP")
        rows.append(f"| `{name}` | {gate['candidate']['mean']:.5f} | {gate['reference']['mean']:.5f} | " + " | ".join(deeper) + " |")
    if report["stopped_before_d2"]:
        rows.extend(["", "Dừng trước D2 " + ", ".join(f"`{name}`" for name in report["stopped_before_d2"]) + "."])
    rows.extend(["", "Các gate, điểm từng cặp, bootstrap và hash nguồn nằm trong [quyết định](decision.json).", ""])
    path.write_text("\n".join(rows), encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    with run_lock(RUNS / "r3-r5.lock"):
        prior, split_hash = initial_lock()
        for phase in PHASES:
            folder = REPORTS / phase.lower()
            decision = folder / "decision.json"
            if not decision.exists():
                subprocess.run([
                    sys.executable, str(HERE / "run_structural_phases.py"), "--phase", phase,
                    "--locked-base", str(prior), "--run-root", str(RUNS / phase.lower()),
                    "--output", str(decision), "--workers", str(args.workers),
                ], cwd=ROOT, check=True)
            report = validate_phase(decision, phase, prior, split_hash)
            write_summary(folder / "benchmark.md", phase, report)
            print(f"Đã xác minh {phase}, quyết định {report['selected_policy']}.", flush=True)
            prior = decision


if __name__ == "__main__":
    main()
