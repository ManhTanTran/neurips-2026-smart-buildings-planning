"""Phân bổ reward chính thức của v7 theo khí hậu, thời gian và thành phần."""

from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from hvac.registry import ROOT, version
from research.energy import study

PHASE = ("Đêm không người", "Khởi động sáng", "Giờ làm có người", "Giờ làm không người", "Cuối ca")
PART = ("Tiện nghi", "Năng lượng", "Carbon")
OUT = ROOT / "reports/energy"


def divide(x, y):
    return np.divide(x, y, out=np.zeros_like(x, dtype=float), where=y != 0)


def phases(t):
    hour = t["hour"]
    nominal = (hour >= t["day_start"]) & (hour < t["day_end"])
    end = nominal & (hour >= t["day_end"] - 1 / 12 - 1e-6) & (t["last"] | (t["people"] > 0))
    # Từ lần đầu HBD vào chế độ khởi động tới giờ mở ca trong cùng ngày.
    morning = t["startup"].copy()
    for idx in np.flatnonzero(morning):
        if idx and morning[idx - 1]:
            continue
        j = idx
        while j < len(hour) and hour[j] < t["day_start"] and hour[j] >= hour[idx]:
            morning[j] = True
            j += 1
    work = nominal & ~end
    # Phân bổ tải chung theo gió thực cấp cho phòng có người, chia đều khi máy nghỉ.
    occupied = t["room_people"] > 0
    flow = t["flow"]
    total_flow = flow.sum(axis=1)
    fraction = np.divide(
        (flow * occupied).sum(axis=1), total_flow, out=occupied.mean(axis=1), where=total_flow > 0
    )
    effort = np.column_stack((~(nominal | morning), morning, work * fraction, work * (1 - fraction), end))
    comfort = effort.copy()
    comfort[:, 2] = work & (t["people"] > 0)
    comfort[:, 3] = work & (t["people"] == 0)
    if not (np.allclose(effort.sum(axis=1), 1) and np.allclose(comfort.sum(axis=1), 1)):
        raise ValueError("Phân bổ khung giờ sai.")
    return comfort, effort


def inspect_case(t):
    comfort, effort = phases(t)
    parts = np.column_stack([t[k] for k in study.COMPONENTS])
    absolute = np.column_stack([weights.T @ parts[:, i] for i, weights in enumerate((comfort, effort, effort))])
    off = ~t["discrete"][:, : len(t["fan_ahu_w"][0])].astype(bool).any(axis=1)
    # Sàn tối thiểu quan sát trên bước tắt của chính ca.
    floor = np.min(parts[off, 1:], axis=0) if off.any() else np.zeros(2)
    removable = np.maximum(0, parts[:, 1:] - floor)
    caps = absolute.copy()
    caps[:, 1:] = effort.T @ removable
    restart = np.zeros(2)
    night = effort[:, 0].astype(bool)
    for start in np.flatnonzero(night & ~np.r_[False, night[:-1]]):
        stop = start + 1
        while stop < len(night) and night[stop]:
            stop += 1
        # Phần vượt sàn ở tối đa một giờ khởi động ngay tiếp theo.
        idx = np.arange(stop, min(stop + 12, len(night)))
        measured = removable[idx][effort[idx, 1] > 0].sum(axis=0)
        restart += np.minimum(removable[start:stop].sum(axis=0), measured)
    caps[0, 1:] -= restart

    pressure = t["pressure_pa"]
    fan = t["fan_ahu_w"]
    if not np.allclose(fan.sum(axis=1), t["fan_w"], atol=0.05, rtol=1e-6):
        raise ValueError("Công suất từng quạt lệch công tơ.")
    flow = t["flow"] / t["max_flow"]
    fan_cut = np.zeros(len(parts))
    for a in range(pressure.shape[1]):
        required = np.maximum(200.0, 2000.0 * np.max(flow[:, t["zone_ahu"] == a], axis=1) ** 2)
        fan_cut += fan[:, a] * np.clip(1 - divide(required, pressure[:, a]), 0, 1) * (pressure[:, a] > 0)
    electricity = t["fan_w"] + t["pump_w"] + t["cooling_w"]
    ef = divide(t["electric_cost"], t["electric_cost"] + t["gas_cost"])
    cf = divide(t["electric_carbon"], t["all_carbon"])
    fan_budget = divide(fan_cut, electricity) * (parts[:, 1] * ef + parts[:, 2] * cf)

    hot, cold = t["hot_k"], t["cold_k"]
    dev = (hot + cold) / float(t["knee"])
    loss = np.where(dev <= 1, dev, 1 + (dev - 1) ** 2) * t["room_people"]
    costs = divide(loss, loss.sum(axis=1)[:, None]) * parts[:, 0, None]
    damper = t["continuous"][:, t["damper_slot"]]
    valve = t["continuous"][:, t["valve_slot"]]
    high_p = pressure[:, t["zone_ahu"]] >= 1990.0
    saturated = ((hot > 0) & ((damper >= 0.99) | high_p)) | ((cold > 0) & ((valve >= 0.99) | high_p))
    room_cost = comfort.T @ costs
    by_side = np.column_stack([comfort.T @ (costs * m).sum(axis=1) for m in (hot > 0, cold > 0, saturated)])
    if abs(absolute.sum() - t["score"].sum()) / len(parts) >= 1e-9:
        raise ValueError("Các ô không cộng về reward chính thức.")
    # CMA tập trung tham số khởi động và nhả phòng trống, giữ nguyên tải có người.
    cma = np.sum(removable.sum(axis=1) * (effort[:, 1] + effort[:, 3]))
    budgets = np.array([(costs * ~saturated).sum(), cma, fan_budget.sum()])
    return absolute, caps, by_side, room_cost, budgets, t["score"].mean(), restart


def main():
    jobs = study.jobs("dev")
    cases = []
    rooms_by_case = {}
    scores = []
    total_steps = sum(j[2] for j in jobs)
    for job in jobs:
        case = job[0]
        climate = study.CLIMATES[case.split("/")[1].split("_")[0]]
        with np.load(study.out_path("dev", "hvac:v7", case)) as t:
            absolute, caps, side, room, budgets, score, restart = inspect_case(t)
            cases.append((climate, absolute, caps, side, budgets, restart))
            rooms_by_case[case] = (t["zone_names"], room)
            scores.append(score)
    score = float(np.mean(scores))
    if abs(score - version("v7")["dev"]["mean"]) >= 1e-9:
        raise ValueError("Tổng điểm không khớp lịch sử.")
    climate_names = sorted(set(c[0] for c in cases))
    arrays = [
        np.array([sum(c[i] for c in cases if c[0] == name) for name in climate_names]) / total_steps
        for i in (1, 2)
    ]
    actual, cap = arrays
    if abs(actual.sum() - score) >= 1e-9:
        raise ValueError("Sai số phân rã vượt 1e-9.")
    rng = np.random.default_rng(72001)
    ix = rng.integers(0, len(cases), (5000, len(cases)))
    lo, hi = np.quantile(np.asarray(scores)[ix].mean(axis=1), [0.025, 0.975])
    lines = [
        "# Ngân sách điểm dev của v7",
        "",
        f"14 ca × 8.640 bước, seed 71004. Tổng {score:.10f}, "
        f"bootstrap 95% theo ca [{lo:.8f}, {hi:.8f}]. Sai số cộng ô {abs(actual.sum()-score):.2e}.",
        "",
        "Mốc top khoảng 0,0086 do chủ dự án cung cấp. Từ v6 công khai 0,00941, khoảng cách là 0,00081 "
        "(8,61% điểm v6). Bảng dưới định lượng phần chi phí có thể tác động trên dev của v7. "
        "Muốn quy từng phần chênh trên Kaggle cho một thiết bị hoặc giờ cụ thể cần trace của đội top trên cùng ca.",
        "",
        "Mỗi ô dưới đây là đóng góp trên 120.960 bước. Số cặp theo khí hậu khác nhau. "
        "Giờ làm lấy theo metadata cả ngày nghỉ. Cuối ca lấy bước cuối khi có người hoặc v4 bật chốt. "
        "Trong giờ làm, phạt tiện nghi thuộc các phòng có người. Chi phí thiết bị chung phân bổ theo lưu lượng cấp đo tại từng phòng. Khi tổng gió bằng 0, "
        "chia đều chi phí chờ rồi gộp theo có người hay trống. Đây là quy ước kế toán khi thiếu công tơ phòng.",
        "",
        "Trần tiện nghi giả định xóa toàn bộ phạt. Trần năng lượng và carbon giả định có thể về sàn "
        "thấp nhất từng thành phần đo khi mọi AHU tắt cùng ca. Riêng ban đêm giữ dự phòng cho phần trên sàn "
        "trong tối đa 12 bước khởi động liền sau, giới hạn bằng phần có thể tiết kiệm trong đêm đó. "
        "Đây là giả định về chi phí phục hồi tăng thêm. Trace một policy chỉ đo được chi phí khởi động thực tế. "
        "Các trần mô tả từng ô riêng và không bảo đảm đạt đồng thời.",
        "",
    ]

    def rankings(array):
        return [
            (climate_names[c], PHASE[p], PART[k], array[c, p, k])
            for c, p, k in [np.unravel_index(i, array.shape) for i in np.argsort(array.ravel())[-3:][::-1]]
        ]

    for title, array in (("Ba ô đóng góp nhiều nhất", actual), ("Ba ô có trần lớn nhất", cap)):
        lines.extend(["## " + title, ""])
        lines.extend(f"- {c} · {p} · {k}: {v:.8f} ({100*v/score:.2f}%)." for c, p, k, v in rankings(array))
        lines.append("")
    reserve = sum(c[5] for c in cases) / total_steps
    lines += [
        f"Dự phòng phục hồi đã trừ trong trần đêm: {reserve[0]:.8f} điểm năng lượng "
        f"và {reserve[1]:.8f} điểm carbon trên toàn dev.",
        "",
    ]
    lines += [
        "Trace từng ca nằm ở `experiments/hvac/study/dev/v7/`. Mỗi hàng tương ứng năm phút. "
        "`hot_k` và `cold_k` lưu độ lệch từng phòng, lấy số phần tử dương theo hàng để đếm phòng, "
        "lấy tổng theo hàng để có K·bước từng phía. `room_people` chứa số người theo phòng, "
        "`continuous`, `discrete` và các chỉ số slot ghi lệnh HVAC. Điện và gas dùng W, nhân 300/3.600.000 để đổi kWh.",
        "",
    ]
    lines += ["## Tổng theo thành phần", "", "| Thành phần | Điểm | % tổng dev |",
              "|---|---:|---:|"]
    for name, amount in zip(PART, actual.sum(axis=(0, 1))):
        lines.append(f"| {name} | {amount:.10f} | {100*amount/score:.3f}% |")
    lines += ["", f"Tổng ba thành phần: {actual.sum():.10f}.", ""]
    for idx, climate in enumerate(climate_names):
        lines.extend(
            [
                f"## {climate} ({sum(c[0] == climate for c in cases)} ca)",
                "",
                "Giá trị trong mỗi cột gồm điểm, % tổng dev, trần điểm và % trần.",
                "",
                "| Khung giờ | Tiện nghi | Năng lượng | Carbon |",
                "|---|---:|---:|---:|",
            ]
        )
        for p, phase in enumerate(PHASE):
            cells = [
                f"{v:.8f} · {100*v/score:.2f}% · {r:.8f} · {100*r/score:.2f}%"
                for v, r in zip(actual[idx, p], cap[idx, p])
            ]
            lines.append("| " + " | ".join([phase, *cells]) + " |")
        lines.append("")
    ci, pj = np.unravel_index(np.argmax(actual[:, :, 0]), actual[:, :, 0].shape)
    focus = climate_names[ci]
    sd = sum(c[3][pj] for c in cases if c[0] == focus)
    # Cùng tòa và phòng có thể xuất hiện ở nhiều khí hậu, chỉ lấy ca thuộc ô đã chọn.
    concentration = Counter()
    for job in jobs:
        if study.CLIMATES[job[0].split("/")[1].split("_")[0]] != focus:
            continue
        names, room = rooms_by_case[job[0]]
        for i, z in enumerate(names):
            concentration[(job[0].split("/")[0], z)] += room[pj, i]
    denom = sum(concentration.values())
    top = concentration.most_common(3)
    lines.extend(
        [
            "## Chẩn đoán tiện nghi",
            "",
            f"Ô lớn nhất ở {focus}, {PHASE[pj]}. Phía nóng {100*sd[0]/denom:.2f}%, lạnh {100*sd[1]/denom:.2f}%. "
            f"Ba phòng đứng đầu chiếm {100*sum(v for _,v in top)/denom:.2f}% trong {len(concentration)} phòng: "
            + ", ".join(f"{b}/{z} ({100*v/denom:.1f}%)" for (b, z), v in top)
            + ".",
            "",
            f"{100*sd[2]/denom:.2f}% phạt trùng với damper (nóng) hoặc van reheat (lạnh) mở ≥99,5%, "
            "hoặc áp suất AHU ≥1.990 Pa. Phần còn lại còn dư trên cả hai lệnh. "
            "Phân bổ theo hàm năng suất gốc, có trọng số người và chuẩn hóa theo bước. "
            "Bão hòa lệnh là dấu hiệu giới hạn điều khiển. Dữ liệu quan sát chưa tách được sai số dự báo, "
            "độ trễ và thiếu công suất vật lý.",
            "",
        ]
    )
    saturated_share = sd[2] / denom
    top_share = sum(v for _, v in top) / denom
    lines += [
        (
            "Phần lớn phạt đi kèm bão hòa lệnh, nên kiểm tra giới hạn cấp nhiệt hoặc gió trước khi thử Ridge."
            if saturated_share >= 0.5
            else "Phần lớn phạt xảy ra khi còn dư lệnh. Sai dự báo hoặc điều phối là hai giả thuyết cần phân biệt bằng sai số dự báo theo phòng."
        ),
        (
            "Ba phòng chiếm đa số phạt của ô này."
            if top_share >= 0.5
            else "Phần lớn phạt của ô nằm ngoài ba phòng đứng đầu."
        ),
        "",
    ]
    options = ["Ridge sửa dự báo", "CMA-ES lượt 3, 7–10 ngày", "Học nấc áp suất AHU"]
    details = [
        "Xóa mọi phạt tiện nghi ở phòng còn dư lệnh, giữ nguyên điểm thiết bị.",
        "Xóa phần trên sàn của thiết bị trong khởi động và phần phân bổ cho phòng trống trong giờ làm. "
        "Ràng buộc giữ tiện nghi, ít tham số. Trần phụ thuộc phạm vi cửa sổ giả định.",
        "Giữ lưu lượng thực từng phòng, mở damper tới tối đa, chọn áp suất liên tục thấp nhất từ 200 Pa. "
        "Với Q ∝ damper·√P, P cần = max(200, 2000·max(Q/Qđm)²). Quạt tiêu thụ ∝ Q·P. "
        "Quy đổi số W giảm theo tỷ trọng điện trong chi phí và carbon của bước.",
    ]
    b = np.array([c[4] for c in cases]) / 8640
    ratios = b.mean(axis=0) / score
    lines += [
        "## Thứ tự thử nghiệm",
        "",
        "| Hướng | Trần điểm | % tổng dev | Bootstrap 95% theo ca | Quyết định | Giả định |",
        "|---|---:|---:|---|---|---|",
    ]
    for i in np.argsort(-ratios):
        ci = np.quantile(b[ix, i].mean(axis=1) / np.asarray(scores)[ix].mean(axis=1), [0.025, 0.975])
        status = "đáng thử" if ratios[i] >= 0.01 else ("dừng" if ratios[i] < 0.003 else "chưa ưu tiên")
        lines.append(
            f"| {options[i]} | {b[:,i].mean():.8f} | {100*ratios[i]:.3f}% | "
            f"{100*ci[0]:.3f}% đến {100*ci[1]:.3f}% | {status} | {details[i]} |"
        )
    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    totals = actual.sum(axis=0) / score * 100
    left = np.zeros(len(PHASE))
    for i, color in enumerate(("#bc6246", "#287764", "#557bbe")):
        ax.barh(PHASE, totals[:, i], left=left, label=PART[i], color=color)
        left += totals[:, i]
    ax.set_xlabel("Tỷ lệ tổng điểm dev (%)")
    ax.invert_yaxis()
    ax.legend()
    fig.savefig(OUT / "score_budget_v7.png", dpi=150)
    plt.close(fig)
    lines += ["", "![Đóng góp theo khung giờ và thành phần](score_budget_v7.png)", ""]
    (OUT / "score_budget_v7.md").write_text("\n".join(lines), "utf8")
    print(f"Đã đối soát {total_steps} bước, tổng {score:.10f}.", flush=True)


if __name__ == "__main__":
    main()
