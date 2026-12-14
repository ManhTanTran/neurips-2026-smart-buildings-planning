"""Thực hiện các hướng năng lượng theo thứ tự và chỉ đổi nền sau khi xác nhận."""

import argparse
import ast

from .study import REPORTS, RUN, compare, report_comparison, run_comparisons
from research.occupancy.base_policy import ROOT
from research.occupancy.benchmark_p0 import write_atomic, write_json
from research.occupancy.benchmark_recovery import read_json


PLAN = ROOT / "docs/score_improvement_plan.md"
METHODS = {
    "e2": "Dự báo nhiệt từng phòng đến giờ làm bằng mô hình của bản nền và thời tiết quan sát hiện tại. "
          "Chờ nếu hai bước trôi tự do vẫn để lại đủ thời gian hồi nhiệt. Khoảng khởi động tối đa 3 giờ.",
    "e3": "Trong 3 giờ trước giờ làm, tận dụng gió ngoài nếu lạnh hơn gió hồi ước tính ít nhất 3 K "
          "và quan sát nhiệt độ cho thấy nhu cầu làm mát. AHU dùng 200 Pa, hồi gió 0 và van sưởi đóng.",
    "e4": "Dùng biên từng phòng theo 0,06 + 2,5 lần độ lệch chuẩn phần dư dự báo gần đây, "
          "giới hạn từ 0,06 đến 0,5 K. Phần biên làm mát giảm một nửa sau 09:00.",
    "e5": "Dùng ngưỡng lợi ích, độ nới 1,5 K, giờ dừng 19:00 và chốt cảm biến của P6. "
          "Với HBD, so lớp nhả phòng gốc, tắt cả hai lớp, chỉ P6 và ghép cả hai.",
}


def update_plan(phase, description):
    original = PLAN.read_text(encoding="utf-8")
    prefix = f"| {phase.upper()} |"
    lines = original.splitlines()
    status_heading = lines.index("## 5. Trạng thái")
    index = next(i for i in range(status_heading + 1, len(lines)) if lines[i].startswith(prefix))
    lines[index] = f"{prefix} {description} |"
    write_atomic(PLAN, "\n".join(lines) + "\n")


def diagnostics(result, key):
    numbers = []
    for _, _, row in result["pairs"]:
        if "policy_diagnostics" not in row:
            continue
        data = ast.literal_eval(row["policy_diagnostics"])
        if key in data:
            numbers.append(data[key])
    return sum(numbers) if numbers else None


def record_phase(phase, reference, tested, screens, validation, winner):
    path = REPORTS / (phase + ".md")
    report = path.read_text(encoding="utf-8")
    heading, body = report.split("\n\n", 1)
    extra = [METHODS[phase]]
    if phase in ("e2", "e3", "e4"):
        key, label = {"e2": ("energy_latest_steps", "bước kích hoạt khởi động theo mô hình"),
                      "e3": ("energy_flush_ahu_steps", "lượt AHU theo bước dùng gió ngoài"),
                      "e4": ("energy_margin_steps", "bước áp dụng biên theo nhiễu")}[phase]
        measured = diagnostics(compare("screen", reference, tested[0], 0.), key)
        if measured is not None:
            count = f"{measured:,}".replace(",", ".")
            extra.append(f"Trên 5 lượt sàng lọc, ghi nhận {count} {label}.")
    for result in validation:
        arm = result["candidate"]
        extra.append(f"Xác nhận `{arm}` trên 14 cặp cho mức đổi điểm {result['total']:+.3%}. "
                     f"[Báo cáo phát triển]({phase}-dev-{arm}.md)")
    if winner == reference:
        reason = "Giữ bản nền hiện tại."
        if not validation:
            reason = "Giữ bản nền hiện tại sau sàng lọc 5 cặp."
    else:
        reason = f"Chọn `{winner}` làm bản nền cho hướng kế tiếp."
    write_atomic(path, "\n\n".join((heading, *extra, body.rstrip(), reason)) + "\n")
    best = min(screens, key=lambda row: row["total"])
    update_plan(phase, f"{reason} Sàng lọc tốt nhất {best['total']:+.3%} so với `{reference}`. "
                       f"[Báo cáo](../reports/energy/{phase}.md)")


def stage(phase, reference, workers):
    candidates = [f"{reference}-{phase}"] if phase != "e5" else [f"{reference}-p6"]
    if phase == "e5" and reference.startswith("hbd"):
        candidates.extend((f"{reference}-hbdnoocc", f"{reference}-hbdnoocc-p6"))
    screens = run_comparisons("screen", reference, candidates, phase, max_workers=workers, hours=phase == "e2")
    eligible = sorted((row for row in screens if row["passed"] and not row["candidate"].endswith("-hbdnoocc")),
                      key=lambda row: row["total"])
    winner = reference
    validation = []
    for result in eligible:
        arm = result["candidate"]
        update_plan(phase, f"Đang xác nhận `{arm}` trên 14 cặp sau khi đạt sàng lọc ({result['total']:+.3%}).")
        dev, = run_comparisons("dev", reference, [arm], f"{phase}-dev-{arm}", max_workers=workers)
        validation.append(dev)
        if dev["passed"]:
            winner = arm
            break
    record_phase(phase, reference, candidates, screens, validation, winner)
    return winner, dict(reference=reference, winner=winner, screening=screens, development=validation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    e1, = read_json(RUN / "e1.json")
    validation, = read_json(RUN / "e1-dev.json")
    current = "hbd" if e1["passed"] and validation["passed"] else "cold"
    update_plan("e1", f"Sàng lọc {e1['total']:+.3%} trên 5 cặp. Xác nhận {validation['total']:+.3%} trên 14 cặp. "
                      f"Chọn `{current}`. [Sàng lọc](../reports/energy/e1.md) · [Phát triển](../reports/energy/e1-dev.md)")
    results = {"e1": dict(reference="cold", winner=current, screening=[e1], development=[validation])}
    for phase in ("e2", "e3", "e4", "e5"):
        current, results[phase] = stage(phase, current, args.workers)
        write_json(RUN / "choices.json", dict(selected=current, results=results))
    tested = dict.fromkeys(stage_result["winner"] for stage_result in results.values())
    paired = [compare("dev", "cold", arm, 0.) for arm in tested if arm != "cold"]
    final = min((row for row in paired if row["passed"]), key=lambda row: row["total"], default=None)
    if final is None:
        final = compare("dev", "cold", "cold", 0.)
    current = final["candidate"]
    body = report_comparison(final)
    write_atomic(REPORTS / "final.md", "\n\n".join(("# Tổng hợp E1–E6",
                 "Chọn cấu hình có điểm phát triển thấp nhất trong các ứng viên đã xác nhận và qua điều kiện so với ColdTank.",
                 body)) + "\n")
    result = {name: value for name, value in final.items() if name != "pairs"}
    write_json(RUN / "final.json", dict(selected=current, results=results, final=result))
    print(f"Hoàn tất E1–E5. Ứng viên `{current}` đổi điểm {result['total']:+.3%} so với ColdTank trên 14 cặp.", flush=True)


if __name__ == "__main__":
    main()
