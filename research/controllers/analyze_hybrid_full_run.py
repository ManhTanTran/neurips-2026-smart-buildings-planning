"""Rebuild the P4.5 full-run comparison report from frozen run artifacts."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUN_DIR = ROOT / "experiments/controllers/hybrid-p4-v1"
DEFAULT_OUTPUT_DIR = ROOT / "reports/controllers"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scenario_parts(key: str) -> tuple[str, str]:
    parts = key.split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError(f"invalid scenario key: {key!r}")
    return parts[0], parts[1]


def weather_station(weather: str) -> str:
    match = re.fullmatch(r"(.+)_\d+", weather)
    return match.group(1) if match else weather


def build_rows(
    run_dir: Path,
    manifest: dict[str, Any],
    baseline_returns: dict[str, dict[str, float]],
) -> list[dict[str, Any]]:
    expected_keys = manifest["dataset"]["scenario_keys"]
    steps = int(manifest["simulation"]["steps_per_scenario"])
    policy = manifest["policy"]["key"]
    baseline_policies = manifest["comparison"]["baseline_policies"]
    if len(expected_keys) != len(set(expected_keys)):
        raise ValueError("manifest contains duplicate scenario keys")
    if set(baseline_returns) != set(expected_keys):
        raise ValueError("measured baseline scenario keys differ from the frozen manifest")

    rows: list[dict[str, Any]] = []
    for key in expected_keys:
        building, weather = scenario_parts(key)
        summary_path = run_dir / building / weather / policy / "summary.json"
        if not summary_path.is_file():
            raise ValueError(f"missing policy summary for {key}: {summary_path}")
        summary = read_json(summary_path)
        if summary.get("policy") != policy or summary.get("total_steps") != steps:
            raise ValueError(f"policy or step mismatch for {key}: {summary_path}")
        reward = float(summary["total_reward"])
        if not math.isfinite(reward):
            raise ValueError(f"non-finite policy reward for {key}")
        if key not in baseline_returns:
            raise ValueError(f"missing measured baseline returns for {key}")

        row: dict[str, Any] = {
            "scenario": key,
            "building": building,
            "weather": weather,
            "weather_station": weather_station(weather),
            "total_reward": reward,
            "score": abs(reward) / steps,
        }
        per_scenario_baselines = baseline_returns[key]
        for baseline in baseline_policies:
            if baseline not in per_scenario_baselines:
                raise ValueError(f"missing baseline {baseline} for {key}")
            baseline_reward = float(per_scenario_baselines[baseline])
            if not math.isfinite(baseline_reward):
                raise ValueError(f"non-finite baseline reward for {baseline} on {key}")
            row[f"{baseline}_total_reward"] = baseline_reward
            row[f"{baseline}_score"] = abs(baseline_reward) / steps
        row["best_reference"] = min(
            baseline_policies, key=lambda baseline: row[f"{baseline}_score"]
        )
        row["delta_vs_best_reference"] = row["score"] - row[
            f"{row['best_reference']}_score"
        ]
        rows.append(row)

    actual = {
        f"{building.name}/{weather.name}"
        for building in run_dir.glob("building_*")
        if building.is_dir()
        for weather in building.iterdir()
        if weather.is_dir()
        for policy_dir in weather.iterdir()
        if policy_dir.is_dir() and policy_dir.name == policy
        for _ in policy_dir.glob("summary.json")
    }
    expected = set(expected_keys)
    if actual != expected:
        raise ValueError(
            f"result scenario set differs from manifest; missing={sorted(expected - actual)}, "
            f"unexpected={sorted(actual - expected)}"
        )
    return rows


def grouped_means(
    rows: list[dict[str, Any]], group_key: str, baseline_policies: list[str]
) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row[group_key])].append(row)
    result = []
    for group, members in sorted(groups.items()):
        item: dict[str, Any] = {
            "group": group,
            "scenario_count": len(members),
            "hybrid_score": statistics.fmean(row["score"] for row in members),
        }
        for baseline in baseline_policies:
            item[f"{baseline}_score"] = statistics.fmean(
                row[f"{baseline}_score"] for row in members
            )
        result.append(item)
    return result


def successful_episode_runtimes(run_dir: Path, expected_keys: list[str]) -> list[float]:
    event_path = run_dir / "execution/events.jsonl"
    if not event_path.is_file():
        raise ValueError(f"missing event log: {event_path}")
    successful: dict[str, float] = {}
    for line in event_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("event") == "completed_and_promoted":
            scenario = event.get("scenario")
            if scenario in successful:
                raise ValueError(f"duplicate successful episode event: {scenario}")
            if int(event.get("steps", -1)) <= 0:
                raise ValueError(f"invalid completed episode step count: {scenario}")
            successful[scenario] = float(event["wall_seconds"])
    if set(successful) != set(expected_keys):
        raise ValueError(
            f"successful event keys differ from manifest; missing="
            f"{sorted(set(expected_keys) - set(successful))}, unexpected="
            f"{sorted(set(successful) - set(expected_keys))}"
        )
    return [successful[key] for key in expected_keys]


def write_report(run_dir: Path, output_dir: Path) -> tuple[Path, Path]:
    manifest_path = run_dir / "manifest.json"
    manifest = read_json(manifest_path)
    manifest_hash = sha256(manifest_path)
    expected_hash_path = run_dir / "manifest.sha256"
    if expected_hash_path.exists():
        expected_hash = expected_hash_path.read_text(encoding="utf-8").split()[0]
        if expected_hash != manifest_hash:
            raise ValueError("manifest hash does not match manifest.sha256")

    status = read_json(run_dir / "execution/status.json")
    validation = read_json(run_dir / "execution/validation.json")
    scorer = status.get("scorer") or {}
    scorer_output = (run_dir / "execution/scorer_output.txt").read_text(encoding="utf-8")
    if status.get("status") != "completed" or not validation.get("validation", {}).get("passed"):
        raise ValueError("full run is not completed and validated")
    if scorer.get("scenario_count") != len(manifest["dataset"]["scenario_keys"]):
        raise ValueError("official scorer did not score the full manifest")
    baseline_path = ROOT / manifest["comparison"]["measured_returns_file"]
    if sha256(baseline_path) != manifest["comparison"]["measured_returns_sha256"]:
        raise ValueError("measured reference returns do not match the frozen manifest")
    baseline_returns = read_json(baseline_path)
    rows = build_rows(run_dir, manifest, baseline_returns)
    baseline_policies = manifest["comparison"]["baseline_policies"]
    steps = int(manifest["simulation"]["steps_per_scenario"])
    hybrid_score = statistics.fmean(row["score"] for row in rows)
    baseline_scores = {
        baseline: statistics.fmean(row[f"{baseline}_score"] for row in rows)
        for baseline in baseline_policies
    }
    scorer_match = re.search(
        r"LEADERBOARD SCORE = ([0-9.]+) over (\d+) scenarios", scorer_output
    )
    if not scorer_match:
        raise ValueError("official scorer output has no leaderboard score")
    official_score = float(scorer_match.group(1))
    if (
        int(scorer_match.group(2)) != len(rows)
        or not math.isclose(hybrid_score, official_score, rel_tol=0, abs_tol=5.1e-6)
        or not math.isclose(float(scorer["score"]), official_score, rel_tol=0, abs_tol=1e-12)
    ):
        raise ValueError("recomputed metric differs from the official scorer")

    episode_runtimes = successful_episode_runtimes(
        run_dir, manifest["dataset"]["scenario_keys"]
    )
    runtime_sum = math.fsum(episode_runtimes)
    wall_seconds = 0.0
    if status.get("started_at_utc") and status.get("finished_at_utc"):
        from datetime import datetime

        start = datetime.fromisoformat(status["started_at_utc"].replace("Z", "+00:00"))
        finish = datetime.fromisoformat(status["finished_at_utc"].replace("Z", "+00:00"))
        wall_seconds = (finish - start).total_seconds()

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "hybrid-p4-v1-scenarios.csv"
    columns = [
        "scenario",
        "building",
        "weather",
        "weather_station",
        "total_reward",
        "score",
        *[f"{p}_total_reward" for p in baseline_policies],
        *[f"{p}_score" for p in baseline_policies],
        "best_reference",
        "delta_vs_best_reference",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    def metric_table(title: str, group_key: str) -> str:
        grouped = grouped_means(rows, group_key, baseline_policies)
        lines = [
            f"### {title} (chẩn đoán, không phải metric leaderboard)",
            "",
            "| Nhóm | Số scenario | Hybrid | PID-water | PID | Fixed setpoint | Bang-bang |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for item in grouped:
            lines.append(
                "| `{group}` | {n} | {hybrid:.5f} | {pid_water:.5f} | "
                "{pid:.5f} | {fixed_setpoint:.5f} | {bang_bang:.5f} |".format(
                    group=item["group"],
                    n=item["scenario_count"],
                    hybrid=item["hybrid_score"],
                    pid_water=item["pid_water_score"],
                    pid=item["pid_score"],
                    fixed_setpoint=item["fixed_setpoint_score"],
                    bang_bang=item["bang_bang_score"],
                )
            )
        return "\n".join(lines)

    base_sorted = sorted(baseline_scores.items(), key=lambda pair: pair[1])
    best_baseline, best_baseline_score = base_sorted[0]
    improvement = (best_baseline_score - hybrid_score) / best_baseline_score * 100
    best_rows = sorted(rows, key=lambda row: row["score"])[:5]
    worst_rows = sorted(rows, key=lambda row: row["score"], reverse=True)[:5]

    def scenario_table(title: str, selected: list[dict[str, Any]]) -> str:
        lines = [
            f"### {title}",
            "",
            "| Scenario | Hybrid score | Total reward | Best baseline per scenario | Baseline score |",
            "|---|---:|---:|---|---:|",
        ]
        for row in selected:
            baseline_score = row[f"{row['best_reference']}_score"]
            lines.append(
                f"| `{row['scenario']}` | {row['score']:.5f} | "
                f"{row['total_reward']:.2f} | `{row['best_reference']}` | "
                f"{baseline_score:.5f} |"
            )
        return "\n".join(lines)

    baseline_lines = [
        "| Policy | Score trên cùng 30 scenario |",
        "|---|---:|",
        f"| `hybrid` | **{hybrid_score:.5f}** |",
    ]
    baseline_lines.extend(
        f"| `{policy}` | {score:.5f} |" for policy, score in base_sorted
    )
    source_before = status.get("source_integrity_before_run", {})
    source_after = status.get("source_integrity_after_run", {})
    if (
        not source_before.get("source_hashes_passed")
        or not source_after.get("source_hashes_passed")
        or source_before.get("head") != source_after.get("head")
        or source_before.get("branch") != source_after.get("branch")
    ):
        raise ValueError("starter-kit source integrity check failed or changed during the run")
    report_lines = [
        "# P4 — Hybrid HVAC Controller",
        "",
        "## Kết quả P4.5",
        "",
        f"- Run: `{manifest['run_id']}`; manifest SHA-256: `{manifest_hash}`.",
        f"- Phạm vi: {len(rows)} cặp scenario đúng theo public `training_set.yaml`; "
        f"{steps:,} control steps/episode; {steps * len(rows):,} tổng control steps.",
        "- Scorer chính thức: `mean_s |total_reward_s / 8640|`, equal-weight theo scenario; thấp hơn tốt hơn.",
        f"- Score hybrid: **{hybrid_score:.5f}**; tốt hơn baseline tham chiếu tốt nhất "
        f"({best_baseline}, {best_baseline_score:.5f}) {improvement:.1f}% theo metric này.",
        "- So sánh này dùng 30 public training scenarios, không phải hidden test hay group holdout; "
        "không kết luận generalization ngoài tập này.",
        "",
        *baseline_lines,
        "",
        "## Cấu hình controller đã đánh giá",
        "",
        f"`{json.dumps(manifest['policy']['config'], ensure_ascii=False, sort_keys=True)}`",
        "",
        "Policy dùng mapping theo runtime building metadata/action specification; simulator giữ nguyên.",
        "Predictive option vẫn tắt. Ablation hai-case không đủ để chọn cấu hình thay thế; xem "
        "[báo cáo ablation](hybrid-p4-v1-ablations.md).",
        "",
        "## Phân bố kết quả",
        "",
        metric_table("Theo building", "building"),
        "",
        metric_table("Theo weather station", "weather_station"),
        "",
        scenario_table("5 scenario có score thấp nhất", best_rows),
        "",
        scenario_table("5 scenario có score cao nhất", worst_rows),
        "",
        "## Thời gian chạy và dữ liệu",
        "",
        f"- Tổng worker runtime của 30 episode thành công: {runtime_sum / 3600:.2f} giờ "
        f"({runtime_sum:.1f} giây); episode min/median/max: "
        f"{min(episode_runtimes):.1f}/{statistics.median(episode_runtimes):.1f}/"
        f"{max(episode_runtimes):.1f} giây.",
        f"- Lần resume cuối từ đầu invocation đến khi hoàn tất/scoring: {wall_seconds / 60:.1f} phút; "
        "các lần chạy trước được resume nên đây không phải toàn bộ elapsed time lịch sử.",
        f"- Kích thước output đã validation: {validation['validation']['output_bytes']:,} bytes.",
        "- Chi tiết reward và baseline theo scenario: [CSV](hybrid-p4-v1-scenarios.csv).",
        "",
        "## Lệnh tái tạo",
        "",
        "Từ project root, chạy evaluator runner trong Python 3.12.13 environment đã ghi ở manifest:",
        "",
        "```powershell",
        "python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1",
        "```",
        "",
        "Runner resume các episode đã validated, kiểm tra đủ 30 scenario và gọi official scorer sau khi validation pass. Để dựng lại báo cáo/CSV từ artifacts đã lưu:",
        "",
        "```powershell",
        "python research/controllers/analyze_hybrid_full_run.py --run-dir experiments/controllers/hybrid-p4-v1 --output-dir reports/controllers",
        "```",
        "",
        "## Validation và nguồn",
        "",
        f"- Run status `{status['status']}`; validation `{validation['validation']['passed']}`; "
        f"{validation['validation']['completed_episode_count']}/"
        f"{validation['validation']['expected_episode_count']} episode; không thiếu episode; "
        "validator đã kiểm tra đủ step, reward hữu hạn và tổng reward khớp CSV.",
        f"- Manifest hash đã đối chiếu; measured baseline file hash khớp manifest; "
        f"official scorer xác nhận {scorer.get('scenario_count')} scenario, score {official_score:.5f}.",
        f"- Starter kit vẫn ở commit `{source_after.get('head')}` / branch "
        f"`{source_after.get('branch')}`; source hashes trước/sau run đều pass, "
        "HEAD/branch không đổi.",
        "- Log có hai attempt kết thúc với nonzero exit trước khi ghi summary "
        "(1073807364 / 0x40010004; 3221226091 / 0xC000026B); runner không promote chúng, "
        "đã resume an toàn và cuối cùng không còn episode lỗi.",
        "- Không đọc hidden test; không chạy training hoặc benchmark ngoài P4; không sửa simulator.",
        "",
        "## Ablations và quyết định",
        "",
        "Năm biến thể được đo trên hai public full-horizon case theo kế hoạch P4.4. Đây chỉ là "
        "diagnostic subset; không đủ power để xếp hạng cấu hình tổng quát. Cấu hình mặc định "
        "được giữ cho full P4.5; predictive feature không bật. Tuning/grouped validation được "
        "để ở P5.",
        "",
        "## Trạng thái Phase 4",
        "",
        "P4.1–P4.5 đã triển khai và benchmark trên toàn bộ 30 public scenario; implementation, "
        "ablation report, official scoring và artifact validation đều hoàn tất. Metric tổng thể "
        "tốt hơn reference tốt nhất, nhưng có nhóm station/building kém hơn reference. Phase 4 "
        "đạt mốc fixed public comparison; gate generalization trên grouped holdout chưa được "
        "chạy, nên DoD phase-level còn mở và không xem score training scenarios là holdout evidence.",
        "",
        "Bước tiếp theo được đề xuất: P5.1 — tách tunable parameters và freeze grouped validation "
        "protocol trước khi tối ưu.",
        "",
    ]
    report_path = output_dir / "hybrid-p4-v1.md"
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    return report_path, csv_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    report_path, csv_path = write_report(args.run_dir, args.output_dir)
    print(f"report: {report_path}")
    print(f"scenarios: {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
