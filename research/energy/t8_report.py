"""Tổng hợp kết quả T8, áp dụng điều kiện đã định và khóa ứng viên."""

from collections import Counter
import json
from statistics import mean

import numpy as np

from research.energy.t8 import ARMS, CONFIRM, ROOT, RUN, SCREEN, SEED, STEPS, policy_manifest, trace_path
from research.energy.t8_io import write_atomic, write_json


PARTS = ("score", "comfort", "energy", "carbon")
WARM = "phòng còn xa biên trên"
REPORT = ROOT / "reports/tracks"


def load(stage, arm, case):
    path = trace_path(stage, arm, case)
    if path.is_file():
        with np.load(path) as trace:
            return {key: trace[key] for key in trace.files if not key.startswith("replay_")}
    return None


def windows(trace):
    day, hour = trace["weekday"], trace["hour"]
    starts = np.flatnonzero((day == 6) & (hour == 19))
    if len(starts) != 2:
        raise ValueError("Cần đúng hai đêm Chủ nhật.")
    for start in starts:
        if (start + 288 > len(day) or
                (day[start + 287], hour[start + 287]) != (0, 18 + 55 / 60)):
            raise ValueError("Cửa sổ Chủ nhật 19:00 tới thứ Hai 19:00 thiếu bước.")
    return starts


def baseline_stats(trace):
    nights = []
    score = trace["score"]
    monday = trace["weekday"] == 0
    other = (trace["weekday"] >= 1) & (trace["weekday"] <= 4)
    for start in windows(trace):
        early = slice(start, start + 90)
        row = {"ngày": str(trace["date"][start]), "A": activation(trace, start),
               "điểm_A": float(score[start:start + 288].mean())}
        for k in (1, 2):
            reason = trace[f"opportunity_{k}k"][early]
            if np.any(reason == ""):
                raise ValueError("Cửa sổ đo cơ hội bị thiếu bước.")
            row[f"điều_kiện_{k}K"] = dict(Counter(reason.tolist()))
        row["biên_ấm_là_điều_kiện_duy_nhất_1K"] = int(trace["v6_warm_block"][early].sum())
        nights.append(row)
    return dict(nights=nights, monday_steps=int(monday.sum()), other_weekday_steps=int(other.sum()),
                monday_share=float(score[monday].sum() / score.sum()),
                monday_score=float(score[monday].mean()), other_weekday_score=float(score[other].mean()),
                steps=len(score), action_sha=str(trace["action_sha"]),
                occupancy_sha=str(trace["occupancy_sha"]))


def activation(trace, start):
    interval = slice(start, start + 132)
    flush = np.flatnonzero(trace["flush"][interval])
    first = start + int(flush[0]) if flush.size else None
    return {
        "start_hour": float(trace["hour"][first]) if first is not None else None,
        "start_date": str(trace["date"][first]) if first is not None else None,
        "oat_k": float(trace["oat_k"][first]) if first is not None else None,
        "mean_zone_k": float(trace["estimated_mean_k"][first]) if first is not None else None,
        "min_zone_k": float(trace["min_zone_k"][interval].min()),
        "early_steps": int(trace["early"][interval].sum()),
        "warm_block_steps": int(np.count_nonzero(trace["reason"][start:start + 90] == WARM)),
    }


def compare(case, base, new):
    for key in ("occupancy_sha", "initial_sha", "seed", "steps", "date", "hour", "weekday"):
        if not np.array_equal(base[key], new[key]):
            raise ValueError(f"A và ứng viên khác {key} tại {case}.")
    change = {key: new[key] - base[key] for key in PARTS}
    delta = {key: float(value.mean()) for key, value in change.items()}
    baseline = float(base["score"].mean())
    starts = windows(base)
    nights = []
    for index, start in enumerate(starts):
        end = start + 288
        following = starts[index + 1] if index + 1 < len(starts) else len(base["score"])
        choose = slice(start, end)
        nights.append({
            "date": str(base["date"][start]),
            "A": activation(base, start),
            "candidate": activation(new, start),
            "delta": {key: float(value[choose].mean()) for key, value in change.items()},
            "base": float(base["score"][choose].mean()),
            "candidate_score": float(new["score"][choose].mean()),
            "after_to_end": float(change["score"][end:].mean()),
            "after_until_next_window": float(change["score"][end:following].mean()),
        })
    return {
        "case": case, "base": baseline, "candidate_score": float(new["score"].mean()),
        "delta": delta, "relative": delta["score"] / baseline,
        "occupancy_sha": str(new["occupancy_sha"]), "initial_sha": str(new["initial_sha"]),
        "fan_delta_kwh": float((new["fan_w"] - base["fan_w"]).sum() / 12000.0),
        "cooling_delta_kwh": float((new["cooling_w"] - base["cooling_w"]).sum() / 12000.0),
        "early_steps": int(new["early"].sum()), "nights": nights,
    }


def summary(rows, expected, screening):
    if not rows:
        return dict(count=0, rows=[], relative=None, passed=False)
    relative = mean(row["delta"]["score"] for row in rows) / mean(row["base"] for row in rows)
    delta = {key: mean(row["delta"][key] for row in rows) for key in PARTS}
    saved = -delta["energy"] - delta["carbon"]
    second = mean(row["nights"][1]["delta"]["score"] for row in rows)
    gates = {
        "mean_score": relative <= -0.002 if screening else relative < 0,
        "per_case": all(row["relative"] <= 0.003 for row in rows),
        "comfort": delta["comfort"] <= 0.25 * max(0.0, saved),
    }
    if screening:
        gates["second_monday"] = second < 0
    return dict(count=len(rows), rows=rows, relative=relative, delta=delta, gates=gates,
                second_monday_delta=second, passed=len(rows) == expected and all(gates.values()))


def collect(stage, arm, cases):
    rows = []
    for case in cases:
        base, new = load(stage, "A", case), load(stage, arm, case)
        if base is not None and new is not None:
            rows.append(compare(case, base, new))
    return summary(rows, len(cases), stage == "screen")


def assess():
    parity = load("parity", "A", CONFIRM[0])
    baseline = {}
    for case in SCREEN:
        trace = load("screen", "A", case)
        if trace is not None:
            baseline[case] = baseline_stats(trace)
    opportunity = sum(row["điều_kiện_1K"].get("cơ hội", 0) for case in baseline.values()
                      for row in case["nights"])
    screen = {arm: collect("screen", arm, SCREEN) for arm in ("B", "C")}
    chosen = None
    confirmation = None
    frozen = None
    state = "chờ kiểm tra khớp lệnh"
    if parity is not None:
        state = "chờ đo cơ hội trên bốn ca"
    if len(baseline) == len(SCREEN):
        state = "chờ sàng lọc"
        if opportunity == 0:
            state = "dừng sớm vì không có cơ hội"
    if all(result["count"] == len(SCREEN) for result in screen.values()):
        chosen = min(screen, key=lambda arm: screen[arm]["relative"])
        state = "dừng sau sàng lọc"
        if screen[chosen]["passed"]:
            frozen = policy_manifest(chosen)
            frozen_path = RUN / "frozen.json"
            if frozen_path.exists():
                if json.loads(frozen_path.read_text(encoding="utf-8")) != frozen:
                    raise ValueError("Ứng viên khác bản đã khóa.")
            else:
                write_json(frozen_path, frozen)
            confirmation = collect("confirm", chosen, CONFIRM)
            state = "đi tiếp sang xác nhận"
            if confirmation["count"] == len(CONFIRM):
                state = "đi tiếp sang đóng gói" if confirmation["passed"] else "dừng sau xác nhận"
    package = None
    receipt = RUN / "notebook.json"
    if state == "đi tiếp sang đóng gói" and receipt.is_file():
        package = json.loads(receipt.read_text(encoding="utf-8"))
        state = "dừng và chờ chủ dự án nộp"
    return dict(status=state, seed=SEED, steps=STEPS, arms=ARMS,
                parity=None if parity is None else {"steps": int(parity["steps"]),
                                                    "action_sha": str(parity["action_sha"])},
                baseline=baseline, opportunities=opportunity if baseline else None, screen=screen, chosen=chosen,
                frozen=frozen, confirmation=confirmation, package=package)


def when(row):
    if row["start_hour"] is None:
        return "—"
    minute = round(row["start_hour"] * 60)
    return (f'{row["start_date"]} {minute // 60:02d}:{minute % 60:02d}, '
            f'{row["oat_k"]:.2f} / {row["mean_zone_k"]:.2f} K')


def markdown(result):
    status = result["status"]
    chosen = result["chosen"]
    confirmation = result["confirmation"]
    selected = confirmation if confirmation and confirmation["count"] == len(CONFIRM) else (
        result["screen"][chosen] if chosen else None)
    if selected is not None:
        opening = f'{status.capitalize()}. Nhánh {chosen} đổi điểm trung bình {selected["relative"]:+.3%} trên {selected["count"]} ca.'
    elif status.startswith("dừng"):
        opening = f'Dừng sớm. Cả {len(result["baseline"])} ca đều có 0 bước cơ hội. Chênh điểm trung bình chưa đo.'
    else:
        opening = f'Chưa thể quyết định đi tiếp hay dừng. Chênh điểm trung bình chưa xác định, {len(result["baseline"])}/4 ca có dữ liệu nền.'
    lines = ["# T8 · Xả nhiệt sớm đêm Chủ nhật", "", f"**{opening}**", "",
             "Mỗi lượt chấm 2.592 bước, cách nhau 5 phút, seed 72001. "
             "A là v6 (3,5 giờ), B mở từ 23:00 và C mở từ 19:00 Chủ nhật. "
             "B và C dùng chênh nhiệt 2,0 K ở phần mở thêm. Δ âm là giảm điểm.", "",
             "## Kiểm tra kỹ thuật", "",
             "**Hòa vốn điện lý tưởng khoảng 1,29 K.** Mã AHU tính công suất mỗi quạt bằng lưu lượng nhân áp suất chia hiệu suất. "
             "Gió ngoài hoàn toàn dùng cả quạt cấp và quạt thải. Điện lạnh bằng nhiệt lấy đi chia COP. "
             "Với 200 Pa, hiệu suất 0,9, COP 3,5, mật độ khí 1,2 kg/m³ và nhiệt dung 1.006 J/(kg·K), "
             "chênh nhiệt là `2 × 200 × 3,5 / (0,9 × 1,2 × 1006)`. "
             "Phép tính giả định toàn bộ phần mát thay thế tải lạnh, với cùng giá điện và cường độ carbon. "
             "Ngưỡng 2,0 K giữ dư địa cho thất thoát trước 06:00.", ""]
    parity = result["parity"]
    if parity:
        lines.extend([f'Đã khớp từng byte trên {parity["steps"]} bước ở `{CONFIRM[0]}`, '
                      f'seed {SEED}. SHA-256 của chuỗi lệnh đã xác thực là `{parity["action_sha"]}`.', ""])
    else:
        lines.extend(["Kiểm tra từng byte đang chờ lượt mô phỏng hợp lệ.", ""])
    lines.extend(["## Cơ hội trên v6", "",
                  "Cửa sổ đo từ 19:00 Chủ nhật đến trước 02:30 thứ Hai, 90 bước mỗi đêm. "
                  "Mỗi bước được gán theo chốt chặn đầu tiên. Cơ hội cần ít nhất một AHU có kế hoạch xả hợp lệ. "
                  "Cột biên ấm đếm các bước ở ngưỡng 1,0 K có AHU đủ điều kiện và chỉ bị chặn bởi `WARM_MARGIN_K`.", "",
                  "| Ca | Chủ nhật | Cơ hội 1 K | Cơ hội 2 K | Biên ấm | Phân bổ ở 1 K |",
                  "| --- | --- | ---: | ---: | ---: | --- |"])
    for case, row in result["baseline"].items():
        for night in row["nights"]:
            reasons = night["điều_kiện_1K"]
            reason_text = ", ".join(f"{key} ({count})" for key, count in reasons.items() if key != "cơ hội")
            lines.append(f'| {case} | {night["ngày"]} | {reasons.get("cơ hội", 0)} | '
                         f'{night["điều_kiện_2K"].get("cơ hội", 0)} | '
                         f'{night["biên_ấm_là_điều_kiện_duy_nhất_1K"]} | {reason_text or "—"} |')
    if result["baseline"]:
        lines.extend(["", "| Ca | Tỷ trọng điểm thứ Hai | Số bước thứ Hai / thứ Ba–Sáu | Điểm/bước thứ Hai / thứ Ba–Sáu |",
                      "| --- | ---: | ---: | ---: |"])
        for case, row in result["baseline"].items():
            lines.append(f'| {case} | {row["monday_share"]:.2%} | {row["monday_steps"]} / {row["other_weekday_steps"]} | '
                         f'{row["monday_score"]:.7f} / {row["other_weekday_score"]:.7f} |')
    if any(row["count"] for row in result["screen"].values()):
        lines.extend(["", "## Kết quả sàng lọc", "",
                      "Δ điểm trong mỗi cửa sổ là thay đổi trung bình mỗi bước. "
                      "Tỷ lệ của nhóm là chênh giữa hai điểm trung bình trên các ca chia cho điểm trung bình A. "
                      "Khoảng sau thứ Hai thứ nhất đến trước 19:00 Chủ nhật kế tiếp đo phần trả lại giữa hai đợt. "
                      "JSON cũng ghi phần sau mỗi thứ Hai đến hết lượt.", ""])
        groups = [*result["screen"].items()]
        if confirmation and confirmation["count"]:
            groups.append((f"{chosen} · xác nhận", confirmation))
        for arm, group in groups:
            if group["count"] == 0:
                continue
            labels = dict(mean_score="điểm trung bình", per_case="mức tăng mỗi ca",
                          comfort="phạt tiện nghi", second_monday="điểm thứ Hai thứ hai")
            gates = ", ".join(f"{labels[key]} {'đạt' if value else 'trượt'}"
                              for key, value in group["gates"].items())
            lines.extend([f'### {arm} · {group["relative"]:+.3%} trên {group["count"]} ca', "", gates + ".", "",
                          "| Ca | Δ tổng (%) | Δ tổng | Δ tiện nghi | Δ năng lượng | Δ carbon | Δ thứ Hai 1 | Δ thứ Hai 2 | Δ sau thứ Hai 1 | Δ sau thứ Hai 2 | Δ quạt (kWh) | Δ lạnh (kWh) | Xả sớm (bước) |",
                          "| --- | " + " | ".join(["---:"] * 12) + " |"])
            for row in group["rows"]:
                n1, n2 = row["nights"]
                deltas = " | ".join(f'{row["delta"][key]:+.8f}' for key in PARTS)
                lines.append(f'| {row["case"]} | {row["relative"]:+.3%} | {deltas} | '
                             f'{n1["delta"]["score"]:+.8f} | {n2["delta"]["score"]:+.8f} | '
                             f'{n1["after_until_next_window"]:+.8f} | {n2["after_until_next_window"]:+.8f} | '
                             f'{row["fan_delta_kwh"]:+.3f} | {row["cooling_delta_kwh"]:+.3f} | {row["early_steps"]} |')
        lines.extend(["", "## Kết quả theo đêm", "",
                      "Ô bắt đầu ghi giờ địa phương và nhiệt độ ngoài trời / trung bình phòng tại lúc ra lệnh. "
                      "Nhiệt độ thấp nhất lấy theo mọi phòng từ 19:00 tới trước 06:00. "
                      "Điểm A là mốc Δ bằng 0. Số bước chặn biên ấm là số bước gặp chốt `WARM_MARGIN_K` ở phần sớm.", "",
                      "| Ca | Chủ nhật | Nhánh | Bắt đầu, OAT / phòng | Phòng thấp nhất (K) | Xả sớm | Chặn biên ấm | Δ điểm 19:00–19:00 |",
                      "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |"])
        by_night = {}
        for arm, group in groups:
            for row in group["rows"]:
                for night in row["nights"]:
                    key = row["case"], night["date"]
                    values = by_night.setdefault(key, {"A": (night["A"], 0.0)})
                    values[arm] = (night["candidate"], night["delta"]["score"])
        winners = Counter()
        for (case, date), arms in by_night.items():
            for arm, (info, delta) in arms.items():
                lines.append(f'| {case} | {date} | {arm} | {when(info)} | {info["min_zone_k"]:.2f} | '
                             f'{info["early_steps"]} | {info["warm_block_steps"]} | {delta:+.8f} |')
            if all(arm in arms for arm in ("A", "B", "C")):
                best = min(delta for _, delta in arms.values())
                tied = " = ".join(arm for arm, (_, delta) in arms.items() if abs(delta - best) <= 1.e-12)
                winners[tied] += 1
        if winners:
            unique = sum(1 for key in winners if " = " not in key)
            winner_text = ", ".join(f"{key} ({value} đêm)" for key, value in sorted(winners.items()))
            change = "Cửa sổ thắng riêng thay đổi giữa các đêm." if unique > 1 else "Chưa quan sát thấy các cửa sổ khác nhau thắng riêng theo đêm."
            lines.extend(["", f"Điểm thấp nhất từng đêm thuộc về {winner_text}. {change}"])
    elif result["baseline"]:
        lines.extend(["", "## Xả thực tế theo đêm", "",
                      "Giờ địa phương và nhiệt độ lúc bắt đầu xả. Nhiệt độ thấp nhất tính từ 19:00 tới trước 06:00.",
                      "Δ điểm A bằng 0 theo định nghĩa. Dấu gạch ở B/C nghĩa là chưa có lượt đo.", "",
                      "| Ca | Chủ nhật | A bắt đầu, OAT / phòng | Phòng thấp nhất (K) | Δ A | Δ B | Δ C |",
                      "| --- | --- | --- | ---: | ---: | ---: | ---: |"])
        for case, row in result["baseline"].items():
            for night in row["nights"]:
                info = night["A"]
                lines.append(f'| {case} | {night["ngày"]} | {when(info)} | {info["min_zone_k"]:.2f} | 0 | — | — |')
    lines.extend(["", "## Phạm vi", ""])
    if result["frozen"]:
        lines.append(f'Ứng viên {chosen} đã khóa trước khi chạy xác nhận. '
                     f'SHA-256 mã và tham số `{result["frozen"]["sha256"]}`.')
    if not confirmation:
        lines.append("Chưa mở lượt chấm xác nhận. Ca Denver thuộc nhóm này chỉ được dùng cho kiểm tra khớp lệnh bắt buộc.")
    if confirmation and not confirmation["passed"]:
        lines.append("Chưa đạt điều kiện đóng gói notebook từ tập xác nhận.")
    if result["package"]:
        pack = result["package"]
        lines.append(f'Notebook `{pack["notebook"]}` khớp từng byte trong {pack["steps"]} bước ở '
                     f'`{pack["case"]}`, với {pack["early_steps"]} bước xả sớm và '
                     f'0 bước dự phòng. Tối đa {pack["max_ms"]:.3f} ms/bước. '
                     f'SHA-256 `{pack["sha256"]}`.')
        lines.append(f'Heat-Balance Dispatch của nmindui dùng giấy phép {pack["hbd_license"]}. '
                     f'[Nguồn HBD]({pack["hbd_source"]})')
    else:
        lines.append("Chưa có notebook hoặc phép kiểm tra tương đương và thời gian của bản đóng gói.")
    lines.append("Thử nghiệm này không huấn luyện mô hình ML và không nộp Kaggle.")
    return "\n".join(lines) + "\n"


def main():
    result = assess()
    REPORT.mkdir(parents=True, exist_ok=True)
    write_json(REPORT / "t8.json", result)
    write_atomic(REPORT / "t8.md", markdown(result))
    print(result["status"].capitalize() + ".", flush=True)


if __name__ == "__main__":
    main()
