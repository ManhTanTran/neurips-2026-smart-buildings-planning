"""Tiếp tục R2.4, R2.5 và R2.6 từ kết quả PI trên 30 cặp public."""

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

from evaluate_iteration2 import ROOT, SPLIT, read_json, run_lock, sha256
from run_hybrid import atomic_json
from summarize_iteration2_baselines import BASE, OFF, PI, PID, load_run

HERE = Path(__file__).resolve().parent
RUNS = ROOT / "experiments/research-iteration-2"
REPORTS = ROOT / "reports/research_iteration_2"
GENERATED = RUNS / "scenario-preflight-v1"


def command(script, *args):
    subprocess.run([sys.executable, str(script), *map(str, args)], cwd=ROOT, check=True)


def comparison_markdown(task, report, evidence_file):
    rows = [
        f"# {task} — Kết quả benchmark {report['group']}", "",
        f"Đủ {report['pair_count']} cặp, 8.640 bước mỗi ca. Điểm thấp hơn là tốt hơn.", "",
        "| Controller | Mean | Median | P90 | Worst | Comfort regret/bước | Cost/bước | Carbon/bước |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for policy, metrics in report["metrics"].items():
        components = report["evidence"][policy]["mean_components_per_step"]
        values = [metrics[key] for key in ("mean", "median", "p90", "worst")]
        values.extend(components[f"total_normalized_{key}"] for key in (
            "productivity_regret", "energy_cost", "carbon_emission",
        ))
        rows.append(f"| `{policy}` | " + " | ".join(f"{value:.5f}" for value in values) + " |")
    if report["group"] == "D0":
        rows.extend(["", "P5 và PID Water dùng điểm lịch sử trên cùng các cặp public. D3 mới dùng để khóa controller nền."])
    if "selected_policy" in report:
        rows.extend(["", f"Controller qua quy trình chọn D3 là `{report['selected_policy']}`.", ""])
        for policy, gates in report["gates"].items():
            failed = [key for key, passed in gates.items() if not passed]
            state = "Qua tất cả gate." if not failed else "Trượt " + ", ".join(f"`{key}`" for key in failed) + "."
            rows.append(f"- `{policy}` — {state}")
    rows.extend(["", f"[Bảng điểm từng cặp, bootstrap, thời gian, nguồn và checksum]({evidence_file})", ""])
    return "\n".join(rows)


def publish(task, group, runs, output):
    arguments = [token for path in runs for token in ("--run", path)]
    command(HERE / "summarize_iteration2_baselines.py", "--group", group, *arguments, "--output", output)
    output.with_name("benchmark.md").write_text(comparison_markdown(task, read_json(output), output.name), encoding="utf-8")


def run_or_validate(name, task, policies, pairs, workers, scenario_root=None):
    path = RUNS / name
    manifest = path / "manifest.json"
    runner = HERE / "evaluate_iteration2.py"
    # A completed run is checked against its original manifest. An unfinished
    # run must also pass the runner's current source and artifact checks.
    if not (path / "results.json").is_file():
        if not manifest.is_file():
            scenario_args = [arg for pair in pairs for arg in ("--scenario", pair)]
            root_args = [] if scenario_root is None else ["--scenario-root", scenario_root]
            command(
                runner, "--manifest", manifest, "--prepare", "--task", task,
                "--policy-set", ",".join(policies), *scenario_args, *root_args,
            )
        command(runner, "--manifest", manifest, "--workers", workers)
    saved, _ = load_run(path, pairs, set(policies))
    if saved["task"] != task:
        raise ValueError(f"Task trong manifest không khớp: {manifest}")
    if scenario_root is not None and Path(saved["scenario_root"]).resolve() != scenario_root.resolve():
        raise ValueError(f"Thư mục kịch bản khác manifest: {manifest}")
    return path


def lock_base(comparison_path, manifest_path, output):
    comparison = read_json(comparison_path)
    manifest = read_json(manifest_path)
    if comparison["group"] != "D3" or comparison["pair_count"] != 12:
        raise ValueError("Chỉ khóa controller nền bằng 12 cặp D3.")
    reviewed_manifest_hash = comparison["input_sha256"].get(str(manifest_path))
    if reviewed_manifest_hash != sha256(manifest_path):
        raise ValueError("Gate D3 không trỏ tới manifest hiện tại.")
    if comparison["selected_source_sha256"] != manifest["source_sha256"]:
        raise ValueError("Mã nguồn controller khác báo cáo D3.")
    selected = comparison["selected_policy"]
    if selected != BASE and not all(comparison["gates"][selected].values()):
        raise ValueError(f"Controller {selected} chưa qua tất cả gate.")
    payload = {
        "task": "R2.6", "policy_id": selected, "policy": manifest["policies"][selected],
        "split_sha256": comparison["split_sha256"],
        "comparison_sha256": sha256(comparison_path),
        "manifest_sha256": reviewed_manifest_hash,
        "source_sha256": comparison["selected_source_sha256"],
    }
    if output.is_file():
        if read_json(output) != payload:
            raise ValueError("Controller nền đã khóa khác kết quả hiện tại.")
    else:
        atomic_json(output, payload)
    return selected


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    with run_lock(RUNS / "r2_followup.lock"):
        split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
        split_hash = sha256(SPLIT)
        if split_hash != SPLIT.with_suffix(".sha256").read_text(encoding="ascii").split()[0]:
            raise ValueError("Checksum split v2 không khớp.")
        smoke = read_json(RUNS / "r2-pi-smoke/results.json")
        if smoke["kind"] != "smoke" or smoke["validated_count"] != 4:
            raise ValueError("Cần 4 lượt smoke PI đã qua.")
        d0 = split["historical_pairs"]["D0"]
        d3 = split["splits"]["D3"]["r2_subset"]
        public_pi = RUNS / "r2-public-zone-pi"
        load_run(public_pi, d0, {PI})
        publish("R2.3", "D0", [public_pi], REPORTS / "r2_3/public_comparison.json")
        print("R2.3: đã lưu đối chiếu 30 cặp public.", flush=True)
        public_offhours = run_or_validate("r2-public-zone-pi-offhours", "R2.4", [OFF], d0, args.workers)
        publish("R2.4", "D0", [public_pi, public_offhours], REPORTS / "r2_4/public_comparison.json")
        print("R2.4: đã lưu đối chiếu 30 cặp public.", flush=True)
        command(ROOT / "research/iteration2/prepare_iteration2_scenarios.py", "--group", "D3", "--subset", "r2_subset")
        d3_run = run_or_validate(
            "r2-d3-baseline-matrix", "R2.5", [BASE, PID, PI, OFF], d3,
            args.workers, GENERATED / "scenarios",
        )
        output = REPORTS / "r2_5/d3_comparison.json"
        publish("R2.5", "D3", [d3_run], output)
        base_path = REPORTS / "r2_6/locked_base.json"
        selected = lock_base(output, d3_run / "manifest.json", base_path)
        base_path.with_name("benchmark.md").write_text(
            f"# R2.6 — Controller nền đã khóa\n\nController `{selected}` được chọn trên 12 cặp D3.\n\n"
            "[Kết quả và các gate D3](../r2_5/benchmark.md) · [Recipe và checksum nguồn](locked_base.json)\n",
            encoding="utf-8",
        )
        print(f"Đã lưu gate D3 và khóa controller nền: {selected}.", flush=True)


if __name__ == "__main__":
    main()
