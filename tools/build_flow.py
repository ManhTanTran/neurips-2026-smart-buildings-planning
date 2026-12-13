"""Sinh docs/FLOW.md từ docs/experiments/flow.json và điểm trong hvac/versions.json."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/experiments/flow.json"
OUTPUT = ROOT / "docs/FLOW.md"
REPO = "https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob"
STATES = {
    "nen": ("Nền hiện tại", "fill:#1a7f37,color:#fff,stroke:#116329"),
    "moc": ("Mốc cũ", "fill:#ddf4ff,color:#0a3069,stroke:#54aeff"),
    "hoa": ("Hòa", "fill:#eaeef2,color:#24292f,stroke:#8c959f"),
    "loai": ("Loại", "fill:#ffebe9,color:#82071e,stroke:#ff8182"),
    "dung": ("Dừng trước khi nộp", "fill:#fff,color:#57606a,stroke:#8c959f,stroke-dasharray:4 3"),
    "san_sang": ("Sẵn sàng nộp", "fill:#dafbe1,color:#116329,stroke:#4ac26b"),
    "cho_diem": ("Chờ điểm Kaggle", "fill:#fff8c5,color:#633c01,stroke:#d4a72c"),
    "dang_chay": ("Đang chạy", "fill:#fff1e5,color:#762c00,stroke:#fb8f44"),
    "loi": ("Lỗi khi nộp", "fill:#ffebe9,color:#82071e,stroke:#cf222e,stroke-width:3px"),
}


def read():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    versions = json.loads((ROOT / "hvac/versions.json").read_text(encoding="utf-8"))["versions"]
    public = {row["id"]: row["kaggle"]["public"] for row in versions}
    rows, seen = data["thi_nghiem"], set()
    for row in rows:
        if row["id"] in seen:
            raise ValueError(f"Trùng mã {row['id']}.")
        if row["cha"] is not None and row["cha"] not in seen:
            raise ValueError(f"{row['id']}: bản cha {row['cha']} phải đứng trước trong danh sách.")
        if row["trang_thai"] not in STATES:
            raise ValueError(f"{row['id']}: trạng thái lạ {row['trang_thai']}.")
        # Mã phiên bản thay cho số thì lấy điểm từ versions.json.
        if isinstance(row["kaggle"], str):
            row["kaggle"] = public[row["kaggle"]]
        source = row["nguon"]
        if source and ":" not in source and not (ROOT / source).is_file():
            raise ValueError(f"{row['id']}: không có tệp {source}.")
        seen.add(row["id"])
    if sum(row["trang_thai"] == "nen" for row in rows) != 1:
        raise ValueError("Cần đúng một bản ở trạng thái nen.")
    return data["cap_nhat"], rows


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
        lines.append(f'  {row["id"]}["<b>{row["id"]}</b> · {row["ten"]}{score}"]:::{row["trang_thai"]}')
    lines += [f"  {row['cha']} --> {row['id']}" for row in rows if row["cha"]]
    lines += [f"  classDef {name} {style}" for name, (_, style) in STATES.items()]
    return lines + ["```"]


def progress(rows):
    """Các bản lập kỷ lục điểm Kaggle theo thứ tự trong danh sách."""
    best, records = float("inf"), []
    for row in rows:
        if row["kaggle"] is not None and row["kaggle"] < best:
            best = row["kaggle"]
            records.append(row)
    return records


def table(rows):
    lines = ["| Bản | Ý tưởng | So với | Kết quả local | Kaggle | Trạng thái | Kết luận | Nguồn |",
             "|---|---|---|---|---:|---|---|---|"]
    for row in rows:
        lines.append(f"| **{row['id']}** · {row['ten']} | {row['y_tuong']} | {row['cha'] or '—'} | {row['local'] or '—'} "
                     f"| {points(row['kaggle'])} | {STATES[row['trang_thai']][0]} | {row['ket_luan']} | {link(row['nguon'])} |")
    return lines


def render():
    updated, rows = read()
    base = next(row for row in rows if row["trang_thai"] == "nen")
    first = next(row for row in rows if row["kaggle"] is not None)
    gain = 100 * (base["kaggle"] / first["kaggle"] - 1)
    records = progress(rows)
    low = min(row["kaggle"] for row in records) - 0.0001
    high = max(row["kaggle"] for row in records) + 0.0001
    gain_text = f"{gain:+.1f}%".replace(".", ",").replace("-", "−")
    good, bad = base["kaggle"] - 0.00002, base["kaggle"] + 0.00002
    count = lambda *names: sum(row["trang_thai"] in names for row in rows)
    lines = [
        "# Luồng thử nghiệm và kết quả", "",
        "<!-- Sinh tự động bằng python tools/build_flow.py. Sửa docs/experiments/flow.json, không sửa tệp này. -->", "",
        f"Cập nhật {'/'.join(reversed(updated.split('-')))}. Điểm Kaggle càng thấp càng tốt.", "",
        "## Tóm tắt", "",
        f"- **Nền hiện tại:** {base['id']} · {base['ten']}, Kaggle **{points(base['kaggle'])}**.",
        f"- **Tiến bộ:** {gain_text} so với {first['ten']} ({points(first['kaggle'])}).",
        f"- **Khối lượng:** {len(rows)} thử nghiệm, gồm {count('hoa', 'loai', 'dung')} đã kết luận hòa, loại hoặc dừng, "
        f"{count('cho_diem', 'dang_chay', 'san_sang', 'loi')} còn mở.", "",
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
        f"Ngưỡng tính từ nền {base['id']}: chênh 0.00001 coi như hòa.", "",
        "## Các bản phát triển từ đâu", "",
        "Mũi tên đi từ bản cha sang bản thử. Số dưới tên là điểm Kaggle.", "",
        *tree(rows), "",
        "Màu: " + " · ".join(f"**{label}** ({detail})" for label, detail in (
            ("xanh đậm", "nền"), ("xanh dương nhạt", "mốc cũ"), ("xám", "hòa"), ("đỏ nhạt", "loại hoặc lỗi"),
            ("trắng viền đứt", "dừng"), ("xanh lá nhạt", "sẵn sàng nộp"), ("vàng", "chờ điểm"), ("cam", "đang chạy"))), "",
        "## Điểm Kaggle tốt nhất qua từng bước", "",
        "```mermaid",
        '%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#1f6feb"}}}}%%', "xychart-beta",
        f"  x-axis [{', '.join(json.dumps(row['id']) for row in records)}]",
        f'  y-axis "Điểm Kaggle × 1000" {low * 1000:.1f} --> {high * 1000:.1f}',
        "  line [" + ", ".join(f"{1000 * row['kaggle']:.2f}" for row in records) + "]",
        "```", "",
        "Trục dọc không bắt đầu từ 0.", "",
    ]
    groups = list(dict.fromkeys(row["nhom"] for row in rows))
    lines += ["## Kết quả theo nhóm ý tưởng", ""]
    for group in groups:
        lines += [f"### {group}", "", *table([row for row in rows if row["nhom"] == group]), ""]
    lines += [
        "Các số local dùng tập chấm khác nhau nên chỉ so trong cùng một dòng, giữa bản thử và bản cha.", "",
        "## Khi có kết quả mới", "",
        "1. Sửa dòng tương ứng trong [flow.json](experiments/flow.json): `kaggle`, `trang_thai`, `ket_luan` và `cap_nhat`.",
        "2. Nếu có nền mới, đổi nền cũ sang `moc` và bản thắng sang `nen`.",
        "3. Chạy `python tools/build_flow.py`, rồi commit cả hai tệp.", "",
        "`trang_thai` nhận: " + ", ".join(f"`{name}` ({label.lower()})" for name, (label, _) in STATES.items()) + ".", "",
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
