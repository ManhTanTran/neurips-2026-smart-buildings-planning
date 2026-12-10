"""Sinh lịch sử và báo cáo phiên bản từ hvac/versions.json."""

from contextlib import contextmanager
import json
import msvcrt
import posixpath
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from hvac.registry import ROOT, VERSIONS_PATH, read_history


def write_atomic(path, content, *, newline=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False,
                            mode="w", encoding="utf-8", newline=newline) as stream:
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
    return "Chờ" if row.get("decision") == "chờ Kaggle" else "—"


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


def table(history):
    rows = history["versions"]
    lines = [
        "# Lịch sử phiên bản HVAC",
        "",
        "<!-- Sinh tự động từ hvac/versions.json bằng python -m tools.update_versions. -->",
        "",
        "| Bản | Thay đổi | Screen | Δ screen | Dev | Δ dev | Kaggle | Quyết định | Báo cáo |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        scr, dev = row["screen"], row["dev"]
        delta = percent(dev["delta_vs_parent_pct"])
        if dev.get("against") == "ColdTank":
            delta += " so với ColdTank"
        lines.append(f"| `{row['id']}` | {row['change']} | {score(scr['mean'])} | {percent(scr['delta_vs_parent_pct'])} "
                     f"| {score(dev['mean'])} | {delta} | {kaggle_score(row)} "
                     f"| {row.get('decision') or 'Chưa quyết định'} | [Chi tiết](../{row['report']}) |")
    lines += [
        "",
        "Screen gồm 5 cặp, 1.440 bước mỗi lượt, seed 72001. Dev gồm 14 cặp, 8.640 bước mỗi lượt, seed 71004. "
        "Các thay đổi của v4 và v5 tính so với phiên bản cha. Điểm càng thấp càng tốt.",
        "",
        "## Đã thử và loại",
        "",
        "| Nhánh | Kết quả | Kaggle | Nguồn |",
        "| --- | --- | ---: | --- |",
    ]
    for row in history["rejected"]:
        value = "—" if row["public"] is None else f"{row['public']:.5f}"
        lines.append(f"| {row['change']} | {row['result']} | {value} | [Chi tiết](../{row['source']}) |")
    lines += ["", "**Tốt nhất trong các policy đã đăng ký ở bảng trên** · " + best_version(rows), ""]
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


def version_overview(rows, first_column, link):
    lines = [
        f"| {first_column} | Thay đổi | Dev (14 cặp) | Kaggle | Quyết định |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for row in rows:
        decision = row.get("decision") or "Chưa chấm đủ"
        lines.append(f"| {link(row)} | {row['change']} | {score(row['dev']['mean'])} "
                     f"| {kaggle_score(row)} | {decision} |")
    return lines


def notebook_link(row):
    artifact = row.get("packaged")
    if artifact is None:
        return f"`{row['id']}`"
    name = Path(artifact["notebook"]).name
    return f"[`{name}`]({name})"


def write_managed_section(path, name, lines):
    with path.open("r", encoding="utf-8", newline="") as stream:
        original = stream.read()
    newline = "\r\n" if "\r\n" in original else "\n"
    start = f"<!-- {name}:start -->"
    end = f"<!-- {name}:end -->"
    section = newline.join((start, *lines, end))
    if start in original:
        before, _, rest = original.partition(start)
        if end not in rest:
            raise ValueError(f"Thiếu dấu đóng {end} trong {path}.")
        _, _, after = rest.partition(end)
        updated = before + section + after
    else:
        first_section = original.index("## ")
        updated = original[:first_section] + section + newline * 2 + original[first_section:]
    if updated != original:
        write_atomic(path, updated, newline="")


def render(history):
    write_atomic(ROOT / "docs/VERSIONS.md", table(history))
    rows = history["versions"]
    for row in rows:
        write_atomic(ROOT / row["report"], report(row))

    ledger = (ROOT / "docs/experiments/README.md").read_text(encoding="utf-8")
    start = ledger.index("<!-- methods:start -->") + len("<!-- methods:start -->")
    end = ledger.index("<!-- methods:end -->", start)
    overview = re.sub(
        r"\]\((?![a-z]+:|#)([^)]+)\)",
        lambda m: "](" + posixpath.normpath(posixpath.join("docs/experiments", m[1])) + ")",
        ledger[start:end].strip(),
    )
    write_managed_section(ROOT / "README.md", "hvac-versions", [
        "## Phương pháp và kết quả",
        "",
        *overview.splitlines(),
        "",
        "[Hướng đã dừng và kế hoạch](docs/experiments/README.md) · [Dữ liệu cho world model](docs/experiments/world-model-preflush.md)",
        "",
        "<details><summary>Lịch sử phiên bản đã đăng ký và điểm dev</summary>",
        "",
        "Tốt nhất trong các policy đã đăng ký ở bảng dưới · " + best_version(rows),
        "",
        "[Điểm Kaggle của toàn bộ bài nộp, gồm hai bản v6](docs/experiments/kaggle-results.md) · [Bản nền và kế hoạch thử tiếp](docs/experiments/README.md)",
        "",
        *version_overview(rows, "Bản", lambda row: f"[`{row['id']}`]({row['report']})"),
        "",
        "Điểm v1 kế thừa v0 vì hai policy khớp lệnh từng byte trên hai tòa thử. "
        "Điểm Kaggle của v0 và v3 lấy từ các notebook đã nộp có lệnh tương đương.",
        "",
        "[Bảng đầy đủ gồm sàng lọc, kết quả bị loại và báo cáo từng phiên bản](docs/VERSIONS.md)",
        "",
        "</details>",
    ])

    notebook_index = ROOT / "kaggle_submission/README.md"
    if notebook_index.is_file():
        write_managed_section(notebook_index, "hvac-notebooks", [
            f"## Notebook sinh từ controller {rows[0]['id']}–{rows[-1]['id']}",
            "",
            *version_overview(rows, "Notebook", notebook_link),
            "",
            "Điểm Kaggle ở bảng này theo policy. v0 và v3 lấy điểm từ notebook HBD đã nộp tương đương. "
            "v1 kế thừa điểm của v0. Dấu — biểu thị chưa có điểm trên tập tương ứng.",
        ])


@contextmanager
def history_lock():
    path = ROOT / "experiments/hvac/versions.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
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
        write_atomic(VERSIONS_PATH, json.dumps(history, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        render(history)


def main():
    with history_lock():
        render(read_history())
    print("Đã cập nhật lịch sử phiên bản và báo cáo.", flush=True)


if __name__ == "__main__":
    main()
