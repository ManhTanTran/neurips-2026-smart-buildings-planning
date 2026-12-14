"""Tổng kết Iteration 2 sau khi có kết quả benchmark và kiểm định notebook."""

from pathlib import Path
import json

from build_iteration2_notebook import DEFAULT_OUTPUT, NOTEBOOK_NAME
from build_notebook import ROOT, sha256
from build_pid_water_comparator import DEFAULT_OUTPUT as COMPARATOR

REPORTS = ROOT / "reports/research_iteration_2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    r2 = read(REPORTS / "r2_6/locked_base.json")
    decisions = {phase: read(REPORTS / f"{phase}/decision.json") for phase in ("r3", "r4", "r5")}
    r7 = read(REPORTS / "r7_4/final_gate.json")["gate"]
    d5_path = REPORTS / "r8_2/decision.json"
    d5 = read(d5_path)
    validation = read(REPORTS / "r8_3/notebook_validation.json")
    comparator = read(COMPARATOR / "pid_water_source_manifest.json")
    comparator_check = read(REPORTS / "r8_4/pid_water_notebook_validation.json")
    pid_notebook = COMPARATOR / comparator["notebook"]
    if (sha256(pid_notebook) != comparator["notebook_sha256"]
            or comparator_check["notebook_sha256"] != comparator["notebook_sha256"]
            or comparator_check["status"] != "PASS" or comparator_check["validated_actions"] != 17_280):
        raise ValueError("Notebook đối chứng PID Water chưa khớp bản kiểm định.")
    if validation["status"] not in {"PASS", "STOP_RUNTIME"} or validation["validated_actions"] != 17_280:
        raise ValueError("Chưa hoàn thành đối chiếu action notebook R8.3.")
    location = DEFAULT_OUTPUT if validation["status"] == "PASS" else ROOT / "experiments/research-iteration-2/r8-notebook-staging"
    package = read(location / "source_manifest.json")
    if (sha256(location / NOTEBOOK_NAME) != validation["notebook_sha256"]
            or package["notebook_sha256"] != validation["notebook_sha256"]
            or package["decision_sha256"] != sha256(d5_path)):
        raise ValueError("Notebook finalist không khớp kết quả D5 và kiểm định.")
    prior = read(ROOT / "reports/submission/kaggle_result.json")
    lines = [
        "# Research Iteration 2 — Tổng kết", "",
        "| Phase | Kết quả | Bằng chứng |", "|---|---|---|",
        "| R0 | Môi trường, split và giao diện đã kiểm | [R0.3](r0_3/run_contract.md) |",
        "| R1 | Phân tích ca lỗi và khóa giả thuyết | [R1.3](r1_3/hypotheses.md) |",
        f"| R2 | Khóa `{r2['policy_id']}` trên 12 cặp D3 | [Gate R2](r2_5/benchmark.md) |",
    ]
    for phase, decision in decisions.items():
        status = "Giữ incumbent" if decision["selected_policy"] == "incumbent" else f"Chọn `{decision['selected_policy']}`"
        lines.append(f"| {phase.upper()} | {status} | [Kết quả]({phase}/benchmark.md) |")
    lines.extend([
        "| R6 | STOP MPC vì RC thua persistence ở dự báo 30 phút | [R6.2](r6_2/report.md) |",
        f"| R7 | {r7['status']} tại `{r7['group']}` | [Gate R7](r7_4/benchmark.md) |",
        f"| R8 | D5 `{d5['status']}` với {d5['episode_count']} lượt, notebook `{validation['status']}` | [D5](r8_2/benchmark.md), [kiểm định](r8_3/notebook_validation.json) |",
        "", "## Đối chiếu Kaggle", "",
        f"Điểm Kaggle lịch sử của P5 là **{prior['score_shown']:.5f}** theo ảnh do người dùng cung cấp. Chưa có kết quả Kaggle matched cho Iteration 2.", "",
        "[Notebook đối chứng PID Water](../../kaggle_submission/iteration2_pid_water/neurips_2026_smart_buildings_pid_water.ipynb) đã khớp 17.280 action offline.",
    ])
    if validation["status"] == "PASS":
        lines.extend(["", f"Có thể nộp thủ công [notebook finalist](../../kaggle_submission/iteration2_final/{NOTEBOOK_NAME}) và notebook PID Water trên cùng cuộc thi với cùng thiết lập. Lưu phiên bản, điều kiện chạy và điểm từ giao diện Kaggle."])
    else:
        lines.extend(["", "Notebook chính khớp action offline nhưng vượt ngưỡng runtime ước tính. Chưa có bản finalist đạt điều kiện nộp từ vòng này."])
    (REPORTS / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
