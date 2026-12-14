"""Tổng hợp mức điểm theo khung giờ trên 16 cặp P4.6."""

from statistics import mean

from .base_policy import ROOT
from .benchmark_p0 import write_atomic
from .benchmark_recovery import ARMS, PHASES, RUN, pairs_for, read_json, recovery_episodes


def percent(rate):
    return f"{rate:+.3%}".replace(".", ",")


def points(value):
    return f"{1000 * value:+.6f}".replace(".", ",")


def main():
    result = read_json(RUN / "p4_6.json")
    alternatives = [arm for arm in ARMS if arm != "19"]
    lines = [
        "# P4.6 — Giảm chi phí hồi phục", "",
        "Đã so với hai bản điều khiển 1,5 K dùng ở P4.0 và P4.5, trên đúng 16 cặp và cùng seed. "
        "Bản khởi động sớm điều chỉnh dải nhiệt theo đường hồi dài hơn 30 phút ở phòng đã nới hôm trước. "
        "Việc điều chỉnh bắt đầu khi có tín hiệu tiện nghi trong giờ tới. Giới hạn này tránh làm nóng "
        "hoặc làm mát sớm vào ngày lịch tiện nghi chưa xác nhận.", "",
        "Đi qua khi điểm giảm thêm ít nhất 0,10% so với mức 1,5 K hiện tại và từng lượt Atlanta trên "
        "building_0855 có điểm không cao hơn ColdTank. Điểm âm là cải thiện.", "",
        "| Lịch | Đổi điểm so với 1,5 K | Atlanta 1 so với ColdTank | Atlanta 2 so với ColdTank | Qua |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for arm in alternatives:
        metrics = result["results"][arm]
        rows = metrics["rows"]
        atlanta = sorted((row for row in rows if row["case"].startswith("building_0855/atlanta_")),
                         key=lambda row: row["case"])
        lines.append(f"| {arm} | {percent(metrics['relative'])} | {percent(atlanta[0]['cold_relative'])} | "
                     f"{percent(atlanta[1]['cold_relative'])} | {'Có' if metrics['passed'] else 'Không'} |")
    lines.extend([
        "", "Đổi điểm trung bình so với 1,5 K theo từng nhóm cặp.", "",
        "| Lịch | 6 cặp P4.0 | 10 cặp P4.5 |",
        "| --- | ---: | ---: |",
    ])
    for arm in alternatives:
        rows = result["results"][arm]["rows"]
        by_suite = [percent(mean(row["relative"] for row in rows if row["suite"] == suite))
                    for suite in ("p40", "p45")]
        lines.append(f"| {arm} | {' | '.join(by_suite)} |")
    lines.extend([
        "", "Mức đổi điểm theo khung dùng chung mẫu số 1.000 bước cả ngày. Tổng bốn cột bằng thay đổi "
        "điểm tuyệt đối trên 1.000 bước. Sáng có người là 06–13 giờ với nhãn thật có người.", "",
        "| Lịch | 13–19 giờ | Tối và đêm | Sáng có người | Sáng trống | Lượt phòng được hồi sớm |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for arm in alternatives:
        rows = result["results"][arm]["rows"]
        by_phase = [points(mean(row["phases"][phase] for row in rows)) for phase in PHASES]
        lines.append(f"| {arm} | {' | '.join(by_phase)} | {sum(row['recovery_steps'] for row in rows)} |")
    for arm in ("17", "18"):
        before = result["results"][arm]["rows"]
        after = result["results"][f"{arm}-am"]["rows"]
        all_day = mean((1 + new["relative"]) / (1 + previous["relative"]) - 1
                       for previous, new in zip(before, after, strict=True))
        occupied_morning = mean(new["phases"]["morning_occupied"] - previous["phases"]["morning_occupied"]
                                for previous, new in zip(before, after, strict=True))
        lines.extend(["", f"Chỉ xét thêm hồi sớm khi cùng dừng lúc {arm}:00, điểm cả ngày đổi "
                      f"{percent(all_day)} và điểm sáng có người đổi {points(occupied_morning)} mỗi 1.000 bước."])
    lines.extend([
        "", "Tách mức đổi điểm tiện nghi và mức đổi năng lượng cộng carbon trong các khung hồi nhiệt. "
        "Mỗi ô ghi tiện nghi / năng lượng và carbon, cùng đơn vị điểm trên 1.000 bước.", "",
        "| Lịch | Tối và đêm | Sáng có người | Sáng trống |",
        "| --- | ---: | ---: | ---: |",
    ])
    episodes = list(recovery_episodes())
    for arm in alternatives:
        paired = pairs_for(episodes, "19", arm)
        hourly = []
        for phase in PHASES[1:]:
            parts = [mean((after["phases"][phase][part] - before["phases"][phase][part]) / episode.steps
                          for episode, before, after in paired)
                     for part in ("comfort_sum", "energy_sum", "carbon_sum")]
            hourly.append(f"{points(parts[0])} / {points(sum(parts[1:]))}")
        lines.append(f"| {arm} | {' | '.join(hourly)} |")
    chosen = result["selected"]
    lines.extend(["", "## Quyết định", "",
                  ("Giữ lịch nới 1,5 K đến 19 giờ vì chưa có lịch mới qua hai điều kiện."
                   if chosen == "19" else f"Chọn lịch {chosen} để chấm P5.1."), ""])
    write_atomic(ROOT / "reports/occupancy/p4_6.md", "\n".join(lines))
    print("Đã ghi báo cáo theo khung giờ P4.6.", flush=True)


if __name__ == "__main__":
    main()
