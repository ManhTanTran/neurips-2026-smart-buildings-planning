"""Sinh lịch sử và báo cáo phiên bản từ hvac/versions.json."""

import argparse
from contextlib import contextmanager
import json
import os
import posixpath
from pathlib import Path
from tempfile import NamedTemporaryFile

from hvac.registry import ROOT, VERSIONS_PATH, read_history
from tools import build_flow
from tools.update_v23c_scores import dev14_files
from tools.version_ledger import STATUSES, notebooks, rows_by_id, submission_ids, validate


def write_atomic(path, content):
    previous = path.read_bytes() if path.is_file() else b""
    if previous.decode("utf-8").replace("\r\n", "\n") == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False,
                            mode="w", encoding="utf-8", newline="\n") as stream:
        temporary = Path(stream.name)
        stream.write(content)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def score(value):
    return "—" if value is None else f"{value:.8f}"


def percent(value):
    if value is None:
        return "—"
    places = 6 if 0 < abs(value) < 0.0005 else 3
    return f"{value:+.{places}f}%"


def kaggle_score(row):
    value = row["kaggle"]["public"]
    if value is not None:
        return f"{value:.5f}"
    return "—"


def interval(values):
    return "—" if values is None else " đến ".join(map(percent, values))


def best_version(rows):
    eligible = [row for row in rows if row.get("decision") in {"giữ", "chờ Kaggle"}]
    public = [row for row in eligible if row["kaggle"]["public"] is not None]
    if public:
        best = min(public, key=lambda row: row["kaggle"]["public"])
        return f"`{best['id']}` đạt **{kaggle_score(best)}** trên Kaggle."
    development = [row for row in eligible if row["dev"]["mean"] is not None]
    if not development:
        return "Chưa có điểm đủ điều kiện."
    best = min(development, key=lambda row: row["dev"]["mean"])
    return f"`{best['id']}` đạt **{score(best['dev']['mean'])}** trên tập phát triển."


def ids(row):
    return ", ".join(map(str, submission_ids(row["kaggle"]))) or "—"


def link(source, root, label="Nguồn"):
    if not source:
        return "—"
    return f"[{label}]({posixpath.relpath(source, root)})"


def results(history, root="."):
    rows = rows_by_id(history)
    selected = [rows[key] for key in history["summary"]]
    public = sorted((r for r in selected if r["kaggle"]["status"] == "COMPLETE"),
                    key=lambda r: r["kaggle"]["public"])
    remaining = [r for r in selected if r["kaggle"]["status"] != "COMPLETE"]
    baseline = rows["v6"]["kaggle"]["public"]
    titles = {
        "v23c": "v23c · g01-02", "t12_p1": "T12 P1", "v23c_t13_n2": "v23c + T13-N2",
        "v23d": "v23d H2", "v23c_A": "v23c + A", "v23c_D1": "v23c + D1",
    }

    def title(row):
        key = row["id"]
        name = titles.get(key, row["change"] if key.startswith("v23") or key == "early15" else key)
        book = row["kaggle"].get("notebook")
        refs = row.get("references", [])
        if not book and row["kaggle"]["status"] == "COMPLETE" and len(refs) == 1:
            book = refs[0]["notebook"]
        return link(book, root, name) if book else name

    lines = [
        "## Kết quả chính",
        "",
        "> [!NOTE]",
        "> " + build_flow.headline(history),
        "",
        "### Kaggle · Điểm công khai",
        "",
        "Điểm càng thấp càng tốt. Cột Δ dùng điểm hiển thị của v6 làm mốc. "
        "Các bài có thể được chấm trên những tập con khác nhau.",
        "",
        "| Phiên bản | Điểm public ↓ | Δ so với v6 | Bản nền | Mã bài |",
        "|:---|---:|---:|:---|---:|",
    ]
    for row in public:
        value = row["kaggle"]["public"]
        delta = "Mốc" if row["id"] == "v6" else percent(100 * (value / baseline - 1)).replace("-", "−")
        name, points = title(row), kaggle_score(row)
        if value == public[0]["kaggle"]["public"]:
            name, points = f"**{name}**", f"**{points}**"
        lines.append(f"| {name} | {points} | {delta} | {row['parent']} | {ids(row)} |")
    lines += [
        "",
        "Tên phiên bản dẫn đến notebook. "
        + link("docs/experiments/kaggle-results.md", root, "Biên nhận Kaggle") + " "
        "ghi nguồn xác nhận điểm. Bảng chỉ gồm các bản dùng hằng số do nhóm hiệu chỉnh.",
        "",
    ]
    if remaining:
        lines += [
            "<details>",
            f"<summary><strong>Chưa có điểm công khai ({len(remaining)})</strong></summary>",
            "",
            "| Phiên bản | Nhánh | Mã bài | Trạng thái |",
            "|:---|:---|---:|:---|",
        ]
        for row in remaining:
            status = row["kaggle"]["status"]
            label = {"PENDING": "Chờ điểm", "ERROR": "Lỗi chấm"}.get(status, STATUSES[status])
            if status == "PENDING" and ids(row) == "—":
                label = "Chưa xác nhận mã bài"
            lines.append(f"| {title(row)} | {row['track']} | {ids(row)} | {label} |")
        lines += ["", "</details>", ""]

    trial = rows["v23d_t11"]["holdout"]
    recovery = rows["v6_t11"]["recovery"]
    lines += [
        "### K2 · Kiểm thử nội bộ",
        "",
        f"**v23d + T11 đạt {trial['criteria_passed']}/{trial['criteria_total']} tiêu chí** "
        f"trên {trial['cases']} ca, mỗi ca {trial['days']} ngày. So với H2, "
        f"bản này thắng {trial['wins_vs_v23d']} ca, hòa {trial['ties_vs_v23d']} và thua {trial['losses_vs_v23d']}.",
        "",
        "| Phiên bản | Điểm K2 ↓ | Δ so với v6 | Δ so với H2 |",
        "|:---|---:|---:|---:|",
    ]
    holdouts = {"v23d_t11": "v23d + T11 1,5 K", "v23d": "v23d H2", "v6": "v6"}
    for key in sorted(holdouts, key=lambda k: rows[k]["holdout"]["mean"]):
        name = holdouts[key]
        mean = rows[key]["holdout"]["mean"]
        changes = []
        for ref in ("v6", "v23d"):
            change = 100 * (mean / rows[ref]["holdout"]["mean"] - 1)
            changes.append("Mốc" if key == ref else percent(change).replace("-", "−"))
        lines.append(f"| {name} | {score(mean)} | {changes[0]} | {changes[1]} |")
    lines += [
        "",
        f"Trong phép thử riêng trên {recovery['cases']} ca kéo dài {recovery['days']} ngày, "
        f"mức thay đổi khi thêm T11 vào v6 là **{percent(recovery['delta_vs_v6_pct']).replace('-', '−')}**.",
        "",
        "<details>",
        "<summary>Nguồn điểm và cách đối chiếu</summary>",
        "",
        "- Chủ dự án xác nhận điểm v23c + T11, T12 P1 và v23d + T11 bằng ảnh Kaggle.",
        "- Liên kết v23d + T11 dẫn đến notebook đối chiếu K2. Ảnh xác nhận điểm, chưa xác minh SHA-256 của tệp nộp.",
        f"- H2 dùng ngưỡng −5 °C và độ trễ 4 K. Hai notebook cho cùng lệnh điều khiển. "
        f"Tệp nộp cho bài {ids(rows['v23d'])} "
        f"{rows['v23d']['kaggle'].get('notebook_status') or rows['v23d']['kaggle']['notebook']}.",
        "- Dấu — nghĩa là chưa xác nhận được mã bài. K2 và Kaggle dùng hai tập chấm riêng.",
        "",
        "</details>",
        "",
    ]
    return lines


def notebook_index_rows(history, root):
    lines = [
        "## Notebook và SHA-256",
        "",
        "Mã băm tính trên byte gốc. Tệp dựng lại và tệp đối chiếu không chứng minh đã nộp. "
        "Hai tệp H2 cùng khớp lệnh. Vị trí W01 chỉ tệp ngoài Git ở checkout chính.",
        "",
        "| Mã | Notebook | Vai trò | SHA-256 |",
        "|---|---|---|---|",
    ]
    for key, row in rows_by_id(history).items():
        kg = row["kaggle"]
        for pin, role in notebooks(row):
            book = pin["notebook"]
            lines.append(f"| `{key}` | {link(book, root, Path(book).name)} | {role} | `{pin['sha256']}` |")
        if kg.get("external"):
            lines.append(f"| `{key}` | `{kg['external']}` | Ngoài Git | `{kg['external_sha256']}` |")
    return lines + [""]


def score_table(history, root):
    lines = [
        "## Sổ Kaggle theo mã phiên bản",
        "",
        "Kế thừa nghĩa là dùng lại điểm của nền đã đối chiếu. Một mã có thể có nhiều bài nộp. "
        "Cột nguồn dẫn đến biên nhận hoặc ghi nhận của chủ dự án. Không ghép ID chỉ vì trùng điểm.",
        "",
        "| Mã | Nền | Track | Mô tả | Mã bài | Trạng thái | Public | Nguồn |",
        "|---|---|---|---|---|---|---:|---|",
    ]
    for key, row in rows_by_id(history).items():
        kg = row["kaggle"]
        source = kg["source"]
        if kg.get("evidence", "").endswith("@1223259"):
            ref = "Dòng dò · 1223259"
        elif source == "docs/experiments/kaggle-results.md" and root == "docs/experiments":
            ref = kg.get("evidence") or "Bảng gốc bên dưới"
        else:
            ref = link(source, root)
        lines.append(f"| `{key}` | {row['parent'] or '—'} | {row['track']} | {row['change']} | "
                     f"{ids(row)} | {STATUSES[kg['status']]} | {kaggle_score(row)} | {ref} |")
    return lines + [""]


def track_table(history):
    lines = [
        "## Tên cũ và mã tra cứu",
        "",
        "Dùng mã ngắn hoặc bí danh track với `hvac.registry.policy_type`. "
        "S21–S24 là dòng dò mô phỏng riêng, chỉ có notebook. Tên tệp nộp được giữ nguyên.",
        "",
        "| Tên cũ | Lớp theo track | Mã dò | Tệp dò gốc |",
        "|---|---|---|---|",
    ]
    rows = rows_by_id(history)
    for code in ("S21", "S22", "S23", "S23b", "S24"):
        old = "—" if code == "S23b" else "v" + code[1:]
        alias = rows.get(old, {}).get("aliases", ["—"])[0]
        name = rows[code]["kaggle"]["notebook"]
        lines.append(f"| {old} | {alias} | {code} | {link(name, 'docs', Path(name).name)} |")
    return lines + [
        "",
        "T8/v21 dùng nhánh C với cửa sổ 11 giờ. T9/v22 cấp mã cho T13. T10/v24 là khung đổi bộ. "
        "Dùng v23d để nạp H2. S23b là biến thể của S22.",
        "",
    ]


def simulation_table(history, root):
    lines = [
        "## Dòng dò mô phỏng S21–S24",
        "",
        "Nguồn origin/track/v21-v24-tung-ban tại 1223259. Tỷ lệ so với nền thuộc phép đo nội bộ.",
        "",
        "| Mã | Notebook | Đo nội bộ | Trạng thái | Public |",
        "|---|---|---|---|---:|",
    ]
    for row in history["notebook_submissions"]:
        if "simulation" in row:
            kg = row["kaggle"]
            lines.append(f"| {row['id']} | {link(kg['notebook'], root, Path(kg['notebook']).name)} "
                         f"| {row['simulation']} | {STATUSES[kg['status']]} | {kaggle_score(row)} |")
    return lines + [""]


def internal_results(history):
    rows = rows_by_id(history)
    base = rows["v23c"]["train"]
    recovery = rows["v6_t11"]["recovery"]
    lines = [
        "## Train, phát triển và tập để dành",
        "",
        f"**Dò tham số T6.** g01-02 đạt {base['mean']:.10f} trên {base['runs']} lượt train, "
        f"{percent(base['delta_weighted_pct'])} so với v20 ({base['mean_parent']:.10f}). "
        f"Có {base['comfort_violations']}/{base['runs']} lượt vượt ngưỡng tiện nghi. "
        "Điểm train có trọng số này khác điểm nền trong vòng A–H. [Báo cáo T6](../reports/tracks/t6.md).",
        "",
        "**A–H trên v23c.** [Train](../reports/v23c/t6/xep_hang.csv) gồm 20 lượt, hai seed, 7 ngày. "
        "[Dev_14](../reports/v23c/dev14/ket_qua.csv) gồm 14 cặp, 30 ngày, seed 71004. "
        "Δ so với v23c trên cùng tập. F đo độ ổn định của nền. AD, ADB và AM chỉ có kết quả dev ở bảng này.",
        "",
        "| Mã | Train | Δ train | Dev_14 | Δ dev | Ca dev vượt ngưỡng tiện nghi | Public |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key in ("v23c", "v23c_A", "v23c_B", "v23c_C", "v23c_D1", "v23c_E", "v23c_G",
                "v23c_H", "v23c_AD", "v23c_ADB", "v23c_AM"):
        r = rows[key]
        train = r.get("train_ah") or r["train"] or {}
        dev = r["dev"] or {}
        mean = train.get("mean")
        delta = train.get("delta_vs_parent_pct")
        lines.append(f"| {key} | {score(mean)} | {percent(delta)} | {score(dev.get('mean'))} | "
                     f"{percent(dev.get('delta_vs_parent_pct'))} | {dev.get('comfort_violations', '—')} | {kaggle_score(r)} |")
    lines += [
        "",
        "**K2 và hồi phục.** [K2](../reports/tracks/t10_k2p2t11.md) dùng 11 ca, seed 73001. "
        "Tòa 1017 và 1011 từng tham gia chọn bộ ấm T6. Hai cột dưới dùng tập và thời lượng khác nhau.",
        "",
        "| Bản | K2 · 7 ngày | Hồi phục · 10 ngày | Kaggle public |",
        "|---|---:|---:|---:|",
    ]
    for key in ("v6", "v6_t11", "v23d", "v23d_t11"):
        row = rows[key]
        long = recovery["mean_parent"] if key == "v6" else (row.get("recovery") or {}).get("mean")
        long_score = "—" if long is None else f"{long:.9f}"
        lines.append(f"| {key} | {score((row.get('holdout') or {}).get('mean'))} | {long_score}"
                     f" | {kaggle_score(row)} |")
    early = rows["early15"]["train"]
    return lines + [
        "",
        "[Hồi phục](../reports/tracks/t11_recovery.md) chỉ đo trên nền v6. "
        f"[Early15](../reports/tracks/t14_1.md) dùng {early['runs']} lượt train riêng của T14.1, "
        f"đạt {score(early['mean'])}, {early['delta_vs_parent_pct']:+.4f}% so với v23c trên cùng mẫu. "
        "T14.2 là một thí nghiệm khác.",
        "",
    ]


def table(history):
    rows = [r for r in history["versions"] if r.get("report")]
    all_rows = rows_by_id(history)
    lines = [
        "# Sổ kết quả HVAC",
        "",
        "<!-- Sinh tự động từ hvac/versions.json bằng python -m tools.update_versions. -->",
        "",
        "[Tập chấm](#tap-cham) · [Đổi tên](#doi-ten) · [Kaggle](#kaggle) · [SHA-256](#notebook) · [Lịch sử](#lich-su)",
        "",
        *results(history, "docs"),
        '<a id="tap-cham"></a>', "",
        *internal_results(history),
        *simulation_table(history, "docs"),
        '<a id="doi-ten"></a>', "",
        *track_table(history),
        '<a id="kaggle"></a>', "",
        *score_table(history, "docs"),
        '<a id="notebook"></a>', "",
        *notebook_index_rows(history, "docs"),
        '<a id="lich-su"></a>', "",
        "## Lịch sử v0–v20",
        "",
        "| Bản | Thay đổi | Screen | Δ screen | Dev | Δ dev | Kaggle | Quyết định | Báo cáo |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        scr, dev = row["screen"], row["dev"]
        delta = percent(dev["delta_vs_parent_pct"])
        if dev.get("against"):
            delta += " so với " + dev["against"]
        lines.append(f"| `{row['id']}` | {row['change']} | {score(scr['mean'])} | {percent(scr['delta_vs_parent_pct'])} "
                     f"| {score(dev['mean'])} | {delta} | {kaggle_score(row)} "
                     f"| {row.get('decision') or 'Chưa quyết định'} | [Chi tiết](../{row['report']}) |")
    lines += [
        "",
        "Screen gồm 5 cặp, 1.440 bước mỗi lượt, seed 72001. Dev gồm 14 cặp, 8.640 bước mỗi lượt, seed 71004. "
        "Cột Δ dev ghi rõ đối chứng. Riêng v6 kế thừa v3 nhưng được so với v4 ở cả screen và dev.",
        "",
        "## Đã thử và loại",
        "",
        "| Nhánh | Kết quả | Kaggle | Nguồn |",
        "| --- | --- | ---: | --- |",
    ]
    for row in history["rejected"]:
        value = kaggle_score(all_rows[row["version"]]) if "version" in row else "—"
        lines.append(f"| {row['change']} | {row['result']} | {value} | [Chi tiết](../{row['source']}) |")
    lines += ["", "**Tốt nhất trong nhóm v0–v20 được giữ lại** · " + best_version(rows), ""]
    return "\n".join(lines)


def steps_text(count):
    return f"{count:,}".replace(",", ".")


def comparison_sections(result, count_key):
    lines = [
        f"Cấu hình gồm {result[count_key]} cặp, {steps_text(result['steps'])} bước mỗi lượt, seed {result['seed']}.",
        "",
    ]
    if result["mean"] is None:
        lines.append(result.get("status") or "Chưa có điểm.")
        return lines
    if result.get("against"):
        lines.extend([f"Đối chứng `{result['against']}`.", ""])
    lines.extend([
        "| Điểm nền | Điểm ứng viên | Δ trung bình | Bootstrap 95% |",
        "| ---: | ---: | ---: | --- |",
        f"| {score(result.get('mean_parent'))} | {score(result['mean'])} "
        f"| {percent(result['delta_vs_parent_pct'])} | {interval(result.get('bootstrap_pct'))} |",
    ])
    bounds = result.get("bootstrap_pct")
    if bounds == [0., 0.]:
        lines.extend(["", "Điểm tổng hợp khớp trên các cặp trong phép so này."])
    elif bounds and bounds[0] <= 0. <= bounds[1]:
        lines.extend(["", "Khoảng bootstrap chứa 0. Mức chênh nằm trong sai số của phép so theo cặp này."])
    if result.get("passed") is not None:
        gate = "đạt" if result["passed"] else "không đạt"
        lines.extend(["", f"Kết quả {gate} điều kiện chấm của tập này."])
    if result.get("observation"):
        lines.extend(["", result["observation"]])
    if result.get("component_delta"):
        parts = result["component_delta"]
        lines.extend(["", f"Đổi điểm mỗi bước. Tiện nghi {parts['comfort']:+.8f}, năng lượng {parts['energy']:+.8f}, "
                      f"carbon {parts['carbon']:+.8f}. Điều kiện tiện nghi "
                      f"{'đạt' if result['comfort_gate'] else 'không đạt'}."])
    if result.get("pairs_data"):
        lines.extend(["", "| Kịch bản | Điểm nền | Điểm ứng viên | Δ |", "| --- | ---: | ---: | ---: |"])
        for pair in result["pairs_data"]:
            lines.append(f"| `{pair['case']}` | {score(pair['parent'])} | {score(pair['candidate'])} "
                         f"| {percent(pair['delta_pct'])} |")
    if result.get("per_climate_pct"):
        lines.extend(["", "| Khí hậu | Số cặp | Δ |", "| --- | ---: | ---: |"])
        for name, value in result["per_climate_pct"].items():
            lines.append(f"| {name} | {result.get('climate_counts', {}).get(name, '—')} | {percent(value)} |")
    if result.get("missing_hourly"):
        lines.extend(["", "Kết quả đối chứng lưu điểm tổng hợp từng cặp nên thiếu dữ liệu cho bảng theo giờ."])
    if result.get("source"):
        lines.extend(["", f"[Báo cáo chi tiết](../../{result['source']})"])
    return lines


def report(row):
    lines = [f"# {row['folder']}", "", "## Thay đổi và lý do", "", row["description"],
             "", "## Kiểm tra lệnh", ""]
    parity = row.get("parity")
    if parity:
        lines.append(f"Đối chiếu với {parity['against']}.")
        lines.extend(["", "| Tòa / thời tiết | Phòng | Bước | Seed |", "| --- | ---: | ---: | ---: |"])
        for case in parity["cases"]:
            lines.append(f"| `{case['building']}/{case['weather']}` | {case['rooms']} | {case['steps']} | {case['seed']} |")
    artifact = row.get("packaged")
    if artifact:
        lines.extend(["", f"Notebook khớp policy Python qua {steps_text(artifact['steps'])} bước trên "
                      f"`{artifact['building']}/{artifact['weather']}` ({artifact['rooms']} phòng).",
                      f"SHA-256 `{artifact['sha256']}`. [Notebook sinh tự động](../../{artifact['notebook']})"])
        previous_books = [name for name in artifact["against"] if name.endswith(".ipynb")]
        if previous_books:
            names = ", ".join(f"`{name}`" for name in previous_books)
            lines.append(f"Trên cùng ca kiểm tra, lệnh cũng khớp {names}.")
    elif not parity:
        lines.append("Chưa xác minh notebook.")
    if row.get("archive_check"):
        check = row["archive_check"]
        lines.extend(["", f"Kiểm tra chéo CMA-ES trên `{check['case']}`, {check['steps']} bước, seed {check['seed']}. "
                      "Điểm, action_sha, trạng thái ban đầu và checksum người đều khớp."])
    lines += ["", "## Sàng lọc", "", *comparison_sections(row["screen"], "cases"),
              "", "## Phát triển", "", *comparison_sections(row["dev"], "pairs"),
              "", "## Kaggle", "", f"Điểm công khai **{kaggle_score(row)}**."]
    if row["kaggle"]["notebook"]:
        lines.append(f"[Notebook ghi trong lịch sử Kaggle](../../{row['kaggle']['notebook']})")
    lines.extend(["", "## Quyết định", "", (row.get("decision") or "Chưa quyết định") + "."])
    if row.get("decision_reason"):
        lines.extend(["", row["decision_reason"]])
    return "\n".join(lines) + "\n"


def managed(path, name, lines):
    original = path.read_text(encoding="utf-8")
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    if original.count(start) != 1 or original.count(end) != 1 or original.index(start) >= original.index(end):
        raise ValueError(f"Thiếu hoặc trùng vùng {name} trong {path}.")
    before, _, rest = original.partition(start)
    return before + "\n".join((start, *lines, end)) + rest.partition(end)[2]


def documents(history):
    validate(history)
    rows = [r for r in history["versions"] if r.get("report")]
    output = {
        ROOT / "docs/VERSIONS.md": table(history),
        ROOT / "docs/FLOW.md": build_flow.render(history),
        **{ROOT / row["report"]: report(row) for row in rows},
    }
    root = ROOT / "README.md"
    output[root] = managed(root, "hvac-versions", [
        *results(history),
        "[Các tập chấm và SHA-256](docs/VERSIONS.md) · [Các hướng đã dừng](docs/experiments/README.md)",
    ])
    log = ROOT / "docs/experiments/kaggle-results.md"
    output[log] = managed(log, "simulation", [
        *score_table(history, "docs/experiments"), *simulation_table(history, "docs/experiments"),
    ])
    index = ROOT / "kaggle_submission/README.md"
    output[index] = managed(index, "hvac-notebooks", [
        *score_table(history, "kaggle_submission"),
        *notebook_index_rows(history, "kaggle_submission"),
    ])
    output.update(dev14_files(history))
    return output


def render(history, *, check=False, save=False):
    output = documents(history)
    if save:
        output[VERSIONS_PATH] = json.dumps(history, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if check:
        stale = [str(p.relative_to(ROOT)) for p, text in output.items()
                 if not p.is_file() or p.read_text(encoding="utf-8") != text]
        if stale:
            raise ValueError("Tệp chưa đồng bộ với sổ phiên bản · " + ", ".join(stale))
    else:
        for path, content in output.items():
            write_atomic(path, content)


@contextmanager
def history_lock():
    path = ROOT / "experiments/hvac/versions.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        if os.name != "nt":
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)
            return
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def update(version_id, fields):
    with history_lock():
        history = read_history()
        row = next(row for row in history["versions"] if row["id"] == version_id)
        row.update(fields)
        render(history, save=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Kiểm tra đồng bộ mà không ghi tệp.")
    args = parser.parse_args()
    if args.check:
        render(read_history(), check=True)
        print("Sổ, báo cáo, notebook và sơ đồ đã đồng bộ.")
    else:
        with history_lock():
            render(read_history())
        print("Đã cập nhật lịch sử phiên bản và báo cáo.")


if __name__ == "__main__":
    main()
