"""Write the compact Vietnamese P6 collection and held-out model report."""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = ROOT / "experiments/model/dynamics-p6-v1"
REPORT_PATH = ROOT / "reports/model/dynamics_validation.md"


def load_csv(name: str) -> list[dict[str, str]]:
    with (RUN_DIR / name).open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def average(rows: list[dict[str, str]], field: str) -> float:
    values = [float(row[field]) for row in rows]
    if not values:
        raise ValueError(f"Không có dữ liệu cho {field}.")
    return sum(values) / len(values)


def fmt(value: float) -> str:
    return f"{value:.5f}"


def main() -> None:
    manifest = json.loads((RUN_DIR / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((RUN_DIR / "validation_metrics.json").read_text(encoding="utf-8"))
    if manifest.get("status") != "complete" or manifest.get("completed_episode_count") != 30:
        raise RuntimeError("Cần đủ 30 transition episode đã xác thực.")

    scenarios = manifest["scenarios"]
    policy_counts = Counter(row["policy"] for row in scenarios)
    building_counts = Counter(row["building"] for row in scenarios)
    station_counts = Counter(row["weather"].rsplit("_", 1)[0] for row in scenarios)
    zone_counts: dict[str, int] = {}
    ahu_counts: dict[str, int] = {}
    action_shapes: dict[str, tuple[int, int]] = {}
    total_steps = 0
    total_zone_transitions = 0
    for building, pair_count in building_counts.items():
        weather = next(row["weather"] for row in scenarios if row["building"] == building)
        meta = json.loads(
            (RUN_DIR / "transitions" / building / f"{weather}.json").read_text(encoding="utf-8")
        )
        zone_counts[building] = int(meta["zone_count"])
        ahu_counts[building] = int(meta["ahu_count"])
        action_shapes[building] = (
            int(meta["continuous_action_shape"][1]),
            int(meta["discrete_action_shape"][1]),
        )
        total_steps += int(meta["steps"]) * pair_count
        total_zone_transitions += int(meta["steps"]) * pair_count * int(meta["zone_count"])

    one_step = load_csv("one_step_metrics.csv")
    rollout = load_csv("rollout_metrics.csv")
    model_names = ("persistence", "ridge", "hist_gradient_boosting")
    fold_lines = []
    for fold_id, fold in summary["fold_metrics"].items():
        one = fold["one_step_mae_k_equal_scenario_weight"]
        six = fold["six_step_rollout_mae_k_equal_scenario_weight"]
        fold_lines.append(
            f"| `{fold_id}` | {fmt(one['persistence'])} | {fmt(one['ridge'])} | "
            f"{fmt(one['hist_gradient_boosting'])} | {fmt(six['persistence'])} | "
            f"{fmt(six['ridge'])} | {fmt(six['hist_gradient_boosting'])} | "
            f"{'PASS' if fold['gate_pass'] else 'FAIL'} |"
        )

    horizon_lines = []
    for horizon in sorted({int(row["horizon_steps"]) for row in rollout}):
        rows = [row for row in rollout if int(row["horizon_steps"]) == horizon]
        values = {
            model: average([row for row in rows if row["model"] == model], "mae_k")
            for model in model_names
        }
        horizon_lines.append(
            f"| {horizon} ({horizon * 5} phút) | {fmt(values['persistence'])} | "
            f"{fmt(values['ridge'])} | {fmt(values['hist_gradient_boosting'])} |"
        )

    climate_lines = []
    for station in sorted({row["weather_station"] for row in one_step}):
        rows = [
            row for row in one_step
            if row["weather_station"] == station and row["model"] == "hist_gradient_boosting"
        ]
        if rows:
            climate_lines.append(
                f"| {station} | {len(rows)} | {fmt(average(rows, 'mae_k'))} | "
                f"{fmt(average(rows, 'rmse_k'))} |"
            )

    heldout_keys = {
        key for fold in summary["folds"].values() for key in fold["held_out_scenario_keys"]
    }
    heldout = [row for row in one_step if row["scenario"] in heldout_keys]
    hgb_one_step = [row for row in heldout if row["model"] == "hist_gradient_boosting"]
    hardest_one = max(hgb_one_step, key=lambda row: float(row["mae_k"]))
    hgb_six_step = [
        row for row in rollout
        if row["model"] == "hist_gradient_boosting" and int(row["horizon_steps"]) == 6
    ]
    hardest_rollout = max(hgb_six_step, key=lambda row: float(row["mae_k"]))
    decision = (
        "**P6 dynamics gate PASS.** P7 được phép làm một MPC spike; gate này chỉ cho phép thử, chưa chứng minh MPC cải thiện score policy."
        if summary["acceptance_gate_pass"]
        else "**P6 dynamics gate FAIL.** Dừng MPC; giữ hybrid P5 đã xác nhận và không đưa learned dynamics vào policy. P7 đóng bằng quyết định dừng có căn cứ."
    )

    report = f'''# Phase 6 — Held-out HVAC dynamics validation

**Run:** `dynamics-p6-v1`  
**Trạng thái:** {manifest['completed_episode_count']}/{manifest['expected_episodes']} episode đã xác thực; model validation hoàn tất.
**Thời gian train và đánh giá model:** {summary['training_wall_seconds'] / 60:.1f} phút.

## 1. Thu thập transition

- Mỗi episode có {manifest['steps_per_scenario']:,} transition 5 phút; ghi observation ở hai đầu transition, action continuous/discrete thực tế, reward và provenance.
- Tổng dữ liệu: **{total_steps:,} bước** và **{total_zone_transitions:,} zone-transition targets** trước khi train lấy mẫu deterministic theo stride.
- Policy mixture: {policy_counts.get('hybrid_p5_selected', 0)} episode `hybrid_p5_selected`, {policy_counts.get('pid_water', 0)} episode `pid_water`. Mọi action được kiểm tra shape, giá trị hữu hạn và bounds ở từng bước.
- Coverage: {len(building_counts)} building groups; zone count {min(zone_counts.values())}–{max(zone_counts.values())}; AHU count {min(ahu_counts.values())}–{max(ahu_counts.values())}; {len(station_counts)} weather stations ({', '.join(sorted(station_counts))}).
- Continuous action length {min(x[0] for x in action_shapes.values())}–{max(x[0] for x in action_shapes.values())}; discrete length {min(x[1] for x in action_shapes.values())}–{max(x[1] for x in action_shapes.values())}.
- Grouped folds: giữ riêng `building_train_8` (5 pairs) và weather station `singapore` (6 pairs); không chia timestep của cùng scenario giữa train và validation.

## 2. Mô hình và kết quả

Target là `T(zone,t+1) − T(zone,t)` theo Kelvin. Features gồm observation hiện tại, action đã thực thi, context zone/AHU và topology counts; không đưa building/weather identity vào model. So sánh persistence, Ridge và HistGradientBoosting; scaler của Ridge chỉ fit bằng fold train.

Train lấy mẫu mỗi 12 bước (1 giờ); one-step validation lấy mỗi 6 bước (30 phút). Free rollout được ghi ở 1, 3, 6, 12 và 24 bước. Ridge alpha là 2; HistGradientBoosting dùng learning rate 0.08, 100 iterations, tối đa 31 leaf nodes và tối thiểu 50 mẫu/leaf.

### Held-out MAE (K)

| Fold | One-step persistence | One-step Ridge | One-step HGB | 6-step persistence | 6-step Ridge | 6-step HGB | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(fold_lines)}

### Free-rollout MAE (K), trung bình đều theo scenario

| Horizon | Persistence | Ridge | HistGradientBoosting |
|---|---:|---:|---:|
{chr(10).join(horizon_lines)}

### HGB one-step theo weather station (số scenario-fold evaluation)

| Weather | Scenario-fold | MAE (K) | RMSE (K) |
|---|---:|---:|---:|
{chr(10).join(climate_lines)}

- Held-out HGB one-step khó nhất: `{hardest_one['scenario']}` — {fmt(float(hardest_one['mae_k']))} K MAE.
- Held-out HGB 6-step rollout khó nhất: `{hardest_rollout['scenario']}` — {fmt(float(hardest_rollout['mae_k']))} K MAE.
- Rollout replay action, weather, schedule và sensor context tương lai đã quan sát; chỉ nhiệt độ zone được hồi quy đệ quy. Đây là free-rollout diagnostics, không phải closed-loop policy rollout.

## 3. Quyết định P7

Gate định trước yêu cầu HGB thắng cả persistence lẫn Ridge về one-step MAE và six-step free-rollout MAE trên cả hai cohorts.

{decision}

Nếu gate fail, không tạo MPC candidate trên mô hình không đạt held-out gate; P7 dùng M4/P5 grouped-holdout evidence để chốt generalization và stress behavior của policy rule-based.

## 4. Provenance

- Dataset manifest SHA-256: `{summary['dataset_manifest_sha256']}`
- Training protocol SHA-256: `{summary['protocol_sha256']}`
- Trainer SHA-256: `{summary['trainer_sha256']}`
- Metrics: `experiments/model/dynamics-p6-v1/validation_metrics.json`, `one_step_metrics.csv`, `per_zone_metrics.csv`, `rollout_metrics.csv`.
- Collection ledger: `experiments/model/dynamics-p6-v1/manifest.json`, `execution/events.jsonl`, `execution/status.json`.
'''
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"Đã tạo báo cáo P6: {REPORT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
