"""Sinh docs/FLOW.md từ docs/experiments/flow.json và điểm trong hvac/versions.json."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/experiments/flow.json"
OUTPUT = ROOT / "docs/FLOW.md"
REPO = "https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob"
STATES = {
    "nen": ("Bản chính", "fill:#1a7f37,color:#fff,stroke:#116329"),
    "moc": ("Mốc cũ", "fill:#ddf4ff,color:#0a3069,stroke:#54aeff"),
    "hoa": ("Hòa", "fill:#eaeef2,color:#24292f,stroke:#8c959f"),
    "loai": ("Loại", "fill:#ffebe9,color:#82071e,stroke:#ff8182"),
    "dung": ("Dừng", "fill:#fff,color:#57606a,stroke:#8c959f,stroke-dasharray:4 3"),
    "san_sang": ("Sẵn sàng nộp", "fill:#dafbe1,color:#116329,stroke:#4ac26b"),
    "cho_diem": ("Chờ điểm Kaggle", "fill:#fff8c5,color:#633c01,stroke:#d4a72c"),
    "thieu_diem": ("Chưa có điểm công khai", "fill:#fff1e5,color:#762c00,stroke:#fb8f44"),
    "thieu": ("Chưa có kết quả", "fill:#fff1e5,color:#762c00,stroke:#fb8f44"),
    "dang_chay": ("Đang chạy", "fill:#fff1e5,color:#762c00,stroke:#fb8f44"),
    "loi": ("Lỗi khi nộp", "fill:#ffebe9,color:#82071e,stroke:#cf222e,stroke-width:3px"),
}


def measured(row, local):
    """Chỉ rõ đối chứng trên tập đo, có thể khác nền mã nguồn."""
    def delta(change):
        return f"{change:+.3f}%".replace("-", "−")

    trial = row.get("holdout")
    if trial and "delta_vs_v6_pct" in trial:
        text = (f"K2 · {trial['cases']} ca × {trial['days']} ngày, {trial['mean']:.8f}, "
                f"{delta(trial['delta_vs_v6_pct'])} so với v6")
        if "delta_vs_v23d_pct" in trial:
            text += f", {delta(trial['delta_vs_v23d_pct'])} so với H2"
        return text + f", đạt {trial['criteria_passed']}/{trial['criteria_total']}"
    recovery = row.get("recovery")
    if recovery:
        return (f"Hồi phục · {recovery['cases']} ca × {recovery['days']} ngày, "
                f"{delta(recovery['delta_vs_v6_pct'])} so với v6")
    values = []
    for name, label in (("train", "Train"), ("dev", "Dev"), ("pilot", "Pilot")):
        result = row.get(name)
        if not result or result.get("mean") is None:
            continue
        change = result.get("delta_vs_parent_pct")
        if "delta_weighted_pct" in result:
            change = result["delta_weighted_pct"]
            label += " có trọng số"
        if change is None:
            values.append(f"{label} {result['mean']:.9f} (mốc)")
        else:
            against = result.get("against") or row["parent"]
            values.append(f"{label} {delta(change)} so với {against}")
    return " · ".join(values) or row.get("simulation") or local


def load_history():
    return json.loads((ROOT / "hvac/versions.json").read_text(encoding="utf-8"))


def read(history=None, data=None):
    if data is None:
        data = json.loads(SOURCE.read_text(encoding="utf-8"))
    history = load_history() if history is None else history
    versions = {r["id"]: r for r in history["versions"] + history["notebook_submissions"]}
    primary = history["main_policy"]
    rows, seen = [], set()
    for item in data["thi_nghiem"]:
        row = item.copy()
        key = row["id"]
        if key in seen:
            raise ValueError(f"Trùng mã {key}.")
        if row["cha"] is not None and row["cha"] not in seen:
            raise ValueError(f"{key} cần đặt sau bản cha {row['cha']}.")
        for parent in row.get("bo_sung", {}):
            if parent not in seen or parent == row["cha"]:
                raise ValueError(f"Nguồn bổ sung không hợp lệ cho {key} từ {parent}.")
        if row["trang_thai"] not in STATES or row["trang_thai"] in {"nen", "cho_diem", "thieu_diem", "loi"}:
            raise ValueError(f"Kiểm tra trạng thái {key}. Bản chính và điểm chờ lấy từ sổ.")
        ref = row["kaggle"]
        if ref != (key if key in versions else None):
            raise ValueError(f"{key} cần tham chiếu đúng mã trong sổ, không ghi điểm trực tiếp.")
        if ref:
            entry = versions[ref]
            kg = entry["kaggle"]
            row["kaggle"] = kg["public"]
            row["local"] = measured(entry, row["local"])
            row["submission"] = kg["submission_id"] or ", ".join(map(str, kg.get("submission_ids", [])))
            row["status"] = kg["status"]
            if key == primary:
                row.update(trang_thai="nen", ten=entry["change"])
            elif kg["status"] == "PENDING":
                row["trang_thai"] = "cho_diem" if kg["submission_id"] else "thieu_diem"
            elif kg["status"] == "ERROR":
                row["trang_thai"] = "loi"
            if kg.get("notebook_status"):
                row["ket_luan"] += f". Tệp nộp {kg['notebook_status']}"
        source = row["nguon"]
        if source and ":" not in source and not (ROOT / source).is_file():
            raise ValueError(f"{key} thiếu tệp {source}.")
        seen.add(key)
        rows.append(row)
    if primary not in seen or versions[primary]["kaggle"]["status"] != "COMPLETE":
        raise ValueError("FLOW cần có bản chính đã xác nhận trong sổ phiên bản.")
    return history["updated"], rows


def points(value):
    return "—" if value is None else f"{value:.5f}"


def link(source):
    if not source:
        return "—"
    if ":" in source:
        branch, path = source.split(":", 1)
        return f"[Báo cáo]({REPO}/{branch}/{path})"
    return f"[Báo cáo]({Path('../' + source).as_posix().replace('../docs/', '')})"


def tree(rows):
    lines = ["```mermaid", "flowchart LR"]
    for row in rows:
        score = f"<br/>{points(row['kaggle'])}" if row["kaggle"] is not None else ""
        if row.get("status") == "INHERITED":
            score += " (kế thừa)"
        if row.get("status") == "PENDING":
            score = "<br/>PENDING"
        lines.append(f'  {row["id"]}["<b>{row["id"]}</b> · {row["ten"]}{score}"]:::{row["trang_thai"]}')
    for row in rows:
        if row["cha"]:
            lines.append(f"  {row['cha']} --> {row['id']}")
        for parent, role in row.get("bo_sung", {}).items():
            lines.append(f"  {parent} -->|{role}| {row['id']}")
    lines += [f"  classDef {name} {style}" for name, (_, style) in STATES.items()]
    return lines + ["```"]


def progress(rows):
    """Các lần giảm điểm Kaggle trong phạm vi sổ, theo thứ tự danh sách."""
    best, records = float("inf"), []
    for row in rows:
        if row.get("status") == "COMPLETE" and row["kaggle"] < best:
            best = row["kaggle"]
            records.append(row)
    return records


def public_result(row):
    status = row.get("status")
    if status == "INHERITED":
        return f"{points(row['kaggle'])} (kế thừa)"
    if status == "NOT_SUBMITTED":
        return "Chưa nộp"
    if status in {"PENDING", "ERROR"}:
        return status + (" · chưa rõ mã bài" if not row.get("submission") else "")
    return points(row["kaggle"])


def table(rows):
    lines = ["| Bản | Ý tưởng | Nhánh gốc | Kết quả nội bộ | Kaggle public | Mã bài | Trạng thái | Kết luận | Nguồn |",
             "|---|---|---|---|---:|---|---|---|---|"]
    for row in rows:
        lines.append(f"| **{row['id']}** · {row['ten']} | {row['y_tuong']} | {row['cha'] or '—'} | {row['local'] or '—'} "
                     f"| {public_result(row)} | {row.get('submission') or '—'} | {STATES[row['trang_thai']][0]} | {row['ket_luan']} | {link(row['nguon'])} |")
    return lines


def headline(history):
    """Điểm mới có thể tốt hơn bản đang giữ trong khi chờ duyệt đổi nền."""
    entries = history["versions"] + history["notebook_submissions"]
    main = next(r for r in entries if r["id"] == history["main_policy"])
    best = min((r for r in entries if r["kaggle"]["status"] == "COMPLETE"),
               key=lambda r: r["kaggle"]["public"])
    score = best["kaggle"]["public"]
    lead = f"**Bản chính là {main['change']}.** "
    if main["kaggle"]["public"] == score:
        if main["kaggle"]["submission_id"] is not None:
            lead += f"Với bài {main['kaggle']['submission_id']}, "
    else:
        lead += f"Bản chính đạt {points(main['kaggle']['public'])}. Với {best['id']}, "
    return lead + f"**{points(score)}** là điểm tốt nhất trong các bản dùng hằng số do nhóm dò."


def render(history=None):
    history = load_history() if history is None else history
    updated, rows = read(history)
    base = next(row for row in rows if row["trang_thai"] == "nen")
    first = next(row for row in rows if row["kaggle"] is not None)
    gain = 100 * (base["kaggle"] / first["kaggle"] - 1)
    records = progress(rows)
    low = min(row["kaggle"] for row in records) - 0.0001
    high = max(row["kaggle"] for row in records) + 0.0001
    gain_text = f"{gain:+.1f}%".replace(".", ",").replace("-", "−")
    good, bad = base["kaggle"] - 0.00002, base["kaggle"] + 0.00002
    def count(*names):
        return sum(row["trang_thai"] in names for row in rows)

    lines = [
        "# Luồng thử nghiệm và kết quả", "",
        "<!-- Sinh tự động bằng python tools/build_flow.py. Nguồn gồm docs/experiments/flow.json và hvac/versions.json. -->", "",
        f"Cập nhật {'/'.join(reversed(updated.split('-')))}. Điểm Kaggle càng thấp càng tốt.", "",
        "## Tóm tắt", "",
        "- " + headline(history),
        "- Các bài thử với hằng số bên ngoài không nằm trong sổ này.",
        f"- Điểm thay đổi {gain_text} so với {first['ten']} ({points(first['kaggle'])}).",
        f"- Trong {len(rows)} thử nghiệm, có {count('hoa', 'loai', 'dung')} đã kết luận hòa, loại hoặc dừng, "
        f"{count('cho_diem')} bài chờ điểm có mã nộp.",
        "- Dấu — ở cột mã bài nghĩa là chưa xác nhận được ID, kể cả khi đã có điểm công khai. K2 là phép đo nội bộ.",
        "- [Đối chiếu tập chấm và SHA-256](VERSIONS.md) · [Báo cáo T1–T15](../reports/tracks/README.md)", "",
        "## Một ý tưởng đi qua những bước nào", "",
        "```mermaid", "flowchart LR",
        '  A["Ý tưởng"] --> B["Đo trần tiết kiệm<br/>từ log có sẵn"]',
        '  B -->|"Trần quá nhỏ"| X["Dừng, ghi lý do"]',
        '  B -->|"Đáng thử"| C["So từng cặp với nền<br/>cùng kịch bản, cùng seed"]',
        '  C -->|"Không có lợi"| X',
        '  C -->|"Có lợi"| D["Đóng gói notebook<br/>đối chiếu lệnh"]',
        '  D --> E["Nộp Kaggle"]',
        f'  E -->|"≤ {points(good)}"| F["Làm nền mới"]',
        f'  E -->|"Ở giữa"| G["Hòa, giữ để ghép"]',
        f'  E -->|"≥ {points(bad)}"| H["Loại, ghi lý do"]',
        "```", "",
        f"Ngưỡng tính từ {base['ten']}. Chênh 0.00001 được coi là hòa.", "",
        "## Các bản phát triển từ đâu", "",
        "Mũi tên đi từ bản cha sang bản thử. Nhãn trên mũi tên ghi các thành phần bổ sung hoặc mốc so sánh. Số dưới tên là điểm Kaggle.", "",
        *tree(rows), "",
        "Chú giải · " + " · ".join(f"**{label}** ({detail})" for label, detail in (
            ("xanh đậm", "bản chính"), ("xanh dương nhạt", "mốc cũ"), ("xám", "hòa"), ("đỏ nhạt", "loại hoặc lỗi"),
            ("trắng viền đứt", "dừng"), ("xanh lá nhạt", "sẵn sàng nộp"), ("vàng", "chờ điểm"), ("cam", "chưa có kết quả hoặc đang chạy"))), "",
        "## Các mốc giảm điểm Kaggle trong sổ", "",
        "```mermaid",
        '%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f6feb"}}}}%%', "xychart-beta",
        f"  x-axis [{', '.join(json.dumps(row['id']) for row in records)}]",
        f'  y-axis "Điểm Kaggle × 1000" {low * 1000:.1f} --> {high * 1000:.1f}',
        "  line [" + ", ".join(f"{1000 * row['kaggle']:.2f}" for row in records) + "]",
        "```", "",
        "Các mốc theo thứ tự trình bày, chỉ lấy điểm công khai đã xác nhận. Trục dọc không bắt đầu từ 0.", "",
    ]
    groups = list(dict.fromkeys(row["nhom"] for row in rows))
    lines += ["## Kết quả theo nhóm ý tưởng", ""]
    for group in groups:
        lines += [f"### {group}", "", *table([row for row in rows if row["nhom"] == group]), ""]
    lines += [
        "Chỉ so kết quả nội bộ trên cùng tập chấm và cùng đối chứng. Nhánh gốc thể hiện quan hệ phát triển. Bản đối chứng của phép đo có thể khác nhánh gốc.", "",
        "## Khi có kết quả mới", "",
        "1. Cập nhật điểm trong [sổ phiên bản](../hvac/versions.json). Dùng mã phiên bản cho trường Kaggle trong [flow.json](experiments/flow.json).",
        "2. Đặt `main_policy` trong sổ. Sơ đồ tự đánh dấu bản chính và các bài chờ điểm.",
        "3. Chạy `python -m tools.update_versions` rồi `python -m tools.update_versions --check`.", "",
        "`trang_thai` dùng các giá trị " + ", ".join(f"`{name}` ({label.lower()})" for name, (label, _) in STATES.items() if name not in {"nen", "cho_diem", "thieu_diem", "loi"}) + ".", "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Báo lỗi nếu FLOW.md chưa khớp nguồn.")
    args = parser.parse_args()
    content = render()
    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text(encoding="utf-8") != content:
            raise SystemExit("docs/FLOW.md đã cũ. Chạy python tools/build_flow.py.")
        return
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(OUTPUT)


if __name__ == "__main__":
    main()
