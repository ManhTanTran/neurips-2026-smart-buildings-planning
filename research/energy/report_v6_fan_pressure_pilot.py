"""Tổng hợp ba cặp đã khóa và quyết định có mở bước đóng gói hay không."""

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

import numpy as np

from research.energy.preflush_coil_rollout import json_write
from research.energy.run_v6_fan_pressure_pilot import DATA, MANIFEST_SHA, pressure_comparison, protocol
from research.energy.run_coil_hot_water_pilot import ROOT


COMFORT = ("comfort_mean", "comfort_in_shift", "comfort_occupied")
DELTA = (
    "fan_kwh", "cooling_kwh", "pump_kwh", "gas_kwh", "reheat_kwh", "cost_currency", "carbon_kg",
    "comfort_mean", "energy_mean", "carbon_mean", "score_mean", "score_total",
    "comfort_in_shift", "comfort_occupied",
)
GATES = {
    "denver_preflush": "Denver A phát lệnh preflush",
    "powered_midpoint": "Có lệnh điểm giữa tới AHU dưới tải",
    "disabled_reset_parity": "Khớp byte khi tắt và sau reset, action spec và chốt ngoại lệ đạt",
    "phoenix_guard": "Xác minh chốt Phoenix cả hai nhánh",
    "thermal_recovery": "Cả ba ca hồi phục theo dung sai bồn, zone và lưới",
    "fan_kwh": "Điện quạt trung bình ghép cặp giảm",
    "official_score": "Điểm chính thức trung bình ghép cặp giảm",
    "tank_adjusted_score": "Điểm bù bồn trung bình ghép cặp giảm",
    "case_score": "Điểm đo và bù bồn từng ca tăng tối đa 1%",
    "comfort": "Tiện nghi từng ca đạt ba dung sai qua hồi phục",
}
TIMING = {
    "same_preflush_ahu": "Cùng AHU đang preflush",
    "preflush_other_ahu": "Cùng bước preflush ở AHU khác",
    "prewindow_without_preflush": "02:30–06:00, bước đó không preflush",
    "in_shift_after_same_morning_preflush": "Trong ca sau preflush sáng đó",
    "in_shift_without_same_morning_preflush": "Trong ca không có preflush sáng đó",
    "outside_other": "Ngoài các khung trên",
}


def day_timing(folder, case, end, step_seconds):
    records = {}
    for arm in ("A", "B"):
        with np.load(folder / f"{arm}.npz", allow_pickle=False) as trace:
            masks = {"preflush": trace["preflush"][:end].any(axis=1),
                     "powered_midpoint": trace["powered_midpoint"][:end].any(axis=1)}
            for metric, mask in masks.items():
                start = datetime.fromisoformat(case["start"])
                for index in np.flatnonzero(mask):
                    stamp = start + timedelta(seconds=int(index) * step_seconds)
                    counters = records.setdefault(stamp.date().isoformat(), {})
                    series = counters.setdefault(f"{arm}_{metric}", [])
                    series.append(stamp.strftime("%H:%M"))
    for counters in records.values():
        for key, stamps in counters.items():
            counters[key] = dict(steps=len(stamps), first=stamps[0], last=stamps[-1])
    return dict(sorted(records.items()))


def collect(runtime, design):
    pairs = []
    for case in design["cases"]:
        folder = runtime / case["name"].split("/")[-1]
        pair = json.loads((folder / "pair.json").read_text(encoding="utf-8"))
        if pair["manifest_sha256"] != MANIFEST_SHA or pair["case"] != case["name"]:
            raise ValueError("Kết quả không thuộc đúng manifest hoặc ca đã khóa.")
        # Tính thời điểm với lịch đầy đủ để nhận diện cả cửa sổ 3,5 giờ trước mốc 06:00.
        with (np.load(folder / "A.npz", allow_pickle=False) as a,
              np.load(folder / "B.npz", allow_pickle=False) as b):
            for steps, entry in pair["endpoints"].items():
                entry["pressure"] = pressure_comparison(a, b, int(steps), design)
        pairs.append(pair)
    selected = next((step for step in design["endpoints"]
                     if all(pair["endpoints"][str(step)]["recovered"] for pair in pairs)), None)
    end = selected or design["endpoints"][-1]
    for pair, case in zip(pairs, design["cases"], strict=True):
        pair["timing_by_day"] = day_timing(runtime / case["name"].split("/")[-1], case, end,
                                          design["step_seconds"])
        pair["weight"] = case["weight"]
        for endpoint in pair["endpoints"].values():
            a, b = (endpoint["arms"][name] for name in ("A", "B"))
            endpoint["delta"] = {key: b["full"][key] - a["full"][key] for key in DELTA}
            endpoint["delta"]["score_adjusted_mean"] = b["score_adjusted_mean"] - a["score_adjusted_mean"]
            endpoint["recovery_delta"] = {key: b["recovery"][key] - a["recovery"][key] for key in DELTA}
    aggregate = {
        str(step): {
            key: sum(pair["weight"] * pair["endpoints"][str(step)]["delta"][key] for pair in pairs)
            for key in (*DELTA, "score_adjusted_mean")
        }
        for step in design["endpoints"]
    }

    results = [pair["endpoints"][str(end)] for pair in pairs]
    limits = design["thresholds"]
    mean = aggregate[str(end)]
    phoenix = next(pair for pair in pairs if pair["case"].endswith("/phoenix_4"))
    controlled = phoenix["phoenix_controlled"] or {}
    gates = dict(
        denver_preflush=any(pair["case"].endswith("/denver_6") and result["arms"]["A"]["full"]["preflush_steps"] > 0
                            for pair, result in zip(pairs, results, strict=True)),
        powered_midpoint=any(result["pressure"]["powered_midpoint"]["steps"] > 0 for result in results),
        disabled_reset_parity=all(
            all(row["disabled_byte_match"] and row["reset_byte_match"] for row in pair["parity"].values())
            for pair in pairs),
        phoenix_guard=all(phoenix["guard"][arm]["steps"] > 0 or controlled.get(arm) is not None
                          for arm in ("A", "B")),
        thermal_recovery=selected is not None,
        fan_kwh=mean["fan_kwh"] < -limits["fan_kwh"],
        official_score=mean["score_mean"] < -limits["score_mean"],
        tank_adjusted_score=mean["score_adjusted_mean"] < -limits["score_mean"],
        case_score=all(
            result["delta"]["score_mean"] <= limits["max_relative_case_score"] * result["arms"]["A"]["full"]["score_mean"]
            and result["delta"]["score_adjusted_mean"] <= limits["max_relative_case_score"]
            * result["arms"]["A"]["score_adjusted_mean"] for result in results),
        comfort=all(all(result["delta"][metric] <= limits["comfort_mean"] for metric in COMFORT)
                    for result in results),
    )
    return dict(manifest_sha256=MANIFEST_SHA, scored_endpoint=end, first_common_recovery_step=selected,
                checks=gates, passed=all(gates.values()), kaggle_submitted=False, aggregate=aggregate, pairs=pairs)


def diff(number):
    return f"{number:+.7g}".replace(".", ",").replace("-", "−") if number else "0"


def number(value):
    return f"{value:.8g}".replace(".", ",").replace("-", "−")


def report(result, design):
    end = str(result["scored_endpoint"])
    agg = result["aggregate"][end]
    failed = [GATES[key] for key, passed in result["checks"].items() if not passed]
    recovery = (f"Cả ba cặp hồi phục tại bước {end}."
                if result["first_common_recovery_step"] else f"Báo số đo tại hạn {end} bước.")
    decision = "Đạt điều kiện pilot." if result["passed"] else "Dừng trước khi nộp Kaggle."
    lines = [
        "# Pilot áp suất quạt trung gian trên v6 Rule",
        "",
        f"**{decision}** {recovery} Trung bình ghép cặp B−A là "
        f"**{diff(agg['fan_kwh'])} kWh điện quạt/ca**, **{diff(agg['cost_currency'])} chi phí điện và gas/ca** "
        f"và **{diff(agg['score_mean'])} điểm chính thức/bước**. "
        f"Điểm bù nhiệt bồn thay đổi {diff(agg['score_adjusted_mean'])} điểm/bước.",
        "",
        "A chạy mã v6 Rule Version 2 của bài #59612289 (0.00941). "
        "B dùng đúng đề xuất điểm giữa từ v9 Version 1, trên nền A. "
        "Kaggle v9 đạt 0.00943 khi ghép với v3 CMA.",
        "",
        f"[Manifest khóa tại 8df522e](../../experiments/energy/v6-fan-pressure/manifest.json) · "
        f"[Số liệu đầy đủ](../../experiments/energy/v6-fan-pressure/results.json) · "
        "[Mã trình chạy](../../research/energy/run_v6_fan_pressure_pilot.py)",
        "",
        "## Thiết kế",
        "",
        "Denver 6 đại diện ca có preflush, Fairbanks 8 có tải quạt và Phoenix 4 là đối chứng nóng cho chốt Phoenix. "
        "Cả ba thuộc building_train_8 công khai và có trọng số 1/3. Lịch người dùng seed 72001. "
        "Python và NumPy dùng seed 1701. Mỗi bước dài 300 giây. SHA-256 dữ liệu ca, trạng thái đầu và lịch người "
        "được kiểm tra trước khi tính chênh. Khoảng can thiệp kết thúc lúc 19:00 ngày thứ Ba ở bước 732. "
        "Qua hồi phục, hai nhánh đều dùng v6 Rule và tiếp tục preflush theo quy tắc sẵn có trên trạng thái riêng.",
        "",
        "## Kết quả từng cặp",
        "",
        f"Các cột Δ là B−A qua bước {end}. Chi phí năng lượng và carbon trong điểm đều đã nhân trọng số chính thức. "
        "Cột Δ tiền ghi chi phí điện và gas theo đơn vị của simulator. Cột tổng là tổng âm reward của các bước.",
        "",
        "| Ca | Quạt A kWh | Quạt B kWh | Δ quạt kWh | Δ tiền | Δ carbon kg | Điểm A/bước | Điểm B/bước | Δ điểm/bước | Tổng A | Tổng B | Δ tổng điểm |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for pair in result["pairs"]:
        values = pair["endpoints"][end]
        a, b = (values["arms"][arm]["full"] for arm in ("A", "B"))
        d = values["delta"]
        lines.append(f"| {pair['case']} | {number(a['fan_kwh'])} | {number(b['fan_kwh'])} | "
                     f"{diff(d['fan_kwh'])} | {diff(d['cost_currency'])} | {diff(d['carbon_kg'])} | "
                     f"{number(a['score_mean'])} | {number(b['score_mean'])} | {diff(d['score_mean'])} | "
                     f"{number(a['score_total'])} | {number(b['score_total'])} | {diff(d['score_total'])} |")
    lines += [
        "",
        "| Ca | Δ tiện nghi/bước | Δ trong ca/bước | Δ giờ có người/bước | Δ điểm chi phí/bước | Δ điểm carbon/bước | Δ điểm bù bồn/bước |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for pair in result["pairs"]:
        d = pair["endpoints"][end]["delta"]
        keys = (*COMFORT, "energy_mean", "carbon_mean", "score_adjusted_mean")
        lines.append(f"| {pair['case']} | " + " | ".join(diff(d[key]) for key in keys) + " |")
    lines += [
        "",
        "## Lệnh áp suất và preflush",
        "",
        f"Điểm giữa trực tiếp được tính khi áp suất đến đúng AHU trong {number(design['thresholds']['pressure_pa'])} Pa "
        f"và quạt AHU tiêu thụ hơn {number(design['thresholds']['fan_w'])} W. Chênh áp vòng kín dùng lệnh và giá trị đo "
        "cùng vượt dung sai khi ít nhất một nhánh có tải. Chênh vòng kín gồm hệ quả của trạng thái tích lũy.",
        "",
        "| Ca | Preflush A/B (bước) | Điểm giữa trực tiếp (bước / bước–AHU) | Chênh áp vòng kín khi can thiệp (bước) | Chênh áp vòng kín khi hồi phục (bước) | Tăng áp Phoenix A/B (bước, qua hạn chạy) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for pair in result["pairs"]:
        values = pair["endpoints"][end]
        pressure = values["pressure"]
        direct = pressure["powered_midpoint"]
        a, b = (values["arms"][arm]["full"] for arm in ("A", "B"))
        lines.append(f"| {pair['case']} | {a['preflush_steps']} / {b['preflush_steps']} | "
                     f"{direct['steps']} / {direct['ahu_steps']} | "
                     f"{pressure['closed_loop_powered_pressure_treatment']['steps']} | "
                     f"{pressure['closed_loop_powered_pressure_recovery']['steps']} | "
                     f"{pair['guard']['A']['steps']} / {pair['guard']['B']['steps']} |")
    lines.append("")
    for pair in result["pairs"]:
        sample = pair["endpoints"][end]["pressure"]["first_midpoint"]
        if sample:
            lines.append(f"- {pair['case']}, bước {sample['step']}, `{sample['ahu']}` nhận "
                         f"{number(sample['applied_pa'])} Pa, so với điểm giữa {number(sample['intended_pa'])} Pa. "
                         f"Công suất quạt là {number(sample['fan_w'])} W.")
    lines += [
        "",
        "| Thời điểm điểm giữa, tính theo bước–AHU | Denver | Fairbanks | Phoenix |",
        "|---|---:|---:|---:|",
    ]
    for key, label in TIMING.items():
        values = [pair["endpoints"][end]["pressure"]["midpoint_timing"][key]["ahu_steps"]
                  for pair in result["pairs"]]
        lines.append(f"| {label} | " + " | ".join(map(str, values)) + " |")
    lines += [
        "",
        "Giờ simulator của bước đầu–cuối trong ngày được ghi dưới đây. Số trong ngoặc là số bước.",
        "",
        "| Ca và ngày | Preflush A | Preflush B | Điểm giữa B dưới tải |",
        "|---|---|---|---|",
    ]
    for pair in result["pairs"]:
        for date, row in pair["timing_by_day"].items():
            def interval(key):
                item = row.get(key)
                return f"{item['first']}–{item['last']} ({item['steps']})" if item else "—"

            lines.append(f"| {pair['case']} · {date} | "
                         + " | ".join(interval(key) for key in ("A_preflush", "B_preflush", "B_powered_midpoint")) + " |")
    lines += ["", "## Hồi phục", "",
              "Chọn mốc chung khi cả ba cặp đạt trong 12 bước cuối liên tiếp. "
              "Bảng ghi chênh lớn nhất trong 12 bước, cùng chênh điện quạt và điểm tính riêng đoạn hồi phục. "
              "Lưới nhiệt lấy max trên các ô sai phân và khối nhiệt bên trong.",
              "",
              "| Ca | Bước cuối | Δ bồn max K (<0,10) | Δ zone max K (<0,10) | Δ lưới max K (<0,15) | Hồi phục | Δ quạt đoạn hồi phục kWh | Δ điểm đoạn hồi phục/bước |",
              "|---|---:|---:|---:|---:|---|---:|---:|"]
    for pair in result["pairs"]:
        for step in design["endpoints"]:
            item = pair["endpoints"][str(step)]
            if step > int(end):
                break
            states = [item["state"][key]["stable_max"] for key in ("tank_k", "zone_max_k", "grid_max_k")]
            lines.append(f"| {pair['case']} | {step} | " + " | ".join(number(n) for n in states)
                         + f" | {'Đạt' if item['recovered'] else 'Chưa đạt'} | "
                         f"{diff(item['recovery_delta']['fan_kwh'])} | {diff(item['recovery_delta']['score_mean'])} |")
    lines.extend(["", "## Parity và quyết định", "",
                  "Mã nguồn mọi ô của notebook A trùng bản tải từ Kaggle Version 2. "
                  "Kiểm action spec ở từng bước, so A với bản tải trong simulator và phát lại lệnh từng byte qua 12.096 quan sát của cả "
                  "trace A lẫn B trước và sau reset. Khi tắt điểm giữa, cả hai policy cho cùng lệnh trên cùng quan sát. "
                  "Khi phát lại B theo lịch bật/tắt của pilot, SHA-256 chuỗi lệnh khớp lượt chấm.",
                  ""])
    phoenix = next(pair for pair in result["pairs"] if pair["case"].endswith("/phoenix_4"))
    if phoenix["phoenix_controlled"]:
        for label, example in phoenix["phoenix_controlled"].items():
            if example:
                lines.append(f"Replay chốt Phoenix ngoài lượt chấm, nhánh {label} tăng "
                             f"{number(example['before_pa'])} → {number(example['after_pa'])} Pa "
                             f"khi {example['triggered_zones']} zone nóng bão hòa.")
        lines.append("")
    lines.extend(f"- {'Đạt' if passed else '**Trượt**'} — {GATES[key]}." for key, passed in result["checks"].items())
    if failed:
        threshold = design["thresholds"]["comfort_mean"]
        for pair in result["pairs"]:
            delta = pair["endpoints"][end]["delta"]
            gates = [("cả cửa sổ", "comfort_mean"), ("trong ca", "comfort_in_shift"),
                     ("trong ca có người", "comfort_occupied")]
            for name, key in gates:
                if delta[key] > threshold:
                    lines.append(f"- {pair['case']}, phạt tiện nghi {name} tăng {diff(delta[key])} điểm/bước "
                                 f"so với dung sai {number(threshold)}.")
        lines.extend(["", "Đã dừng ở pilot, trước bước đóng gói và nộp Kaggle."])
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    args = parser.parse_args()
    design = protocol()
    result = collect(args.runtime.resolve(), design)
    json_write(DATA / "results.json", result)
    target = ROOT / "reports/energy/v6_fan_pressure_pilot.md"
    target.write_text(report(result, design), encoding="utf-8", newline="\n")
    print(f"Pilot {'đạt' if result['passed'] else 'trượt'} · {target}", flush=True)


if __name__ == "__main__":
    main()
