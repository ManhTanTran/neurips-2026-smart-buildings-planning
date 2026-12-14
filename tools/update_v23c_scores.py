"""Cập nhật điểm công khai A và D1 từ Kaggle CLI theo mã bài nộp."""
import csv
import io
from math import isfinite
import os
from decimal import Decimal
from pathlib import Path
import shutil
import subprocess

REPORT = Path(__file__).resolve().parents[1] / "reports/v23c"
START, END = "<!-- scores:start -->", "<!-- scores:end -->"


def entries(history):
    rows = {r["id"]: r for r in history["notebook_submissions"]}
    for key in ("v23c_A", "v23c_D1"):
        row = rows[key]
        yield row["change"], row["kaggle"]


def apply_scores(history, data):
    """Chỉ nhận dòng khớp ID. Không suy ra điểm từ tên hoặc log."""
    expected = {str(kg["submission_id"]) for _, kg in entries(history)}
    rows = {}
    for row in csv.DictReader(io.StringIO(data.lstrip("\ufeff"))):
        ref = row["ref"]
        if ref not in expected:
            continue
        if ref in rows:
            raise ValueError(f"Trùng biên nhận cho bài {ref}.")
        rows[ref] = row
    changes = []
    for _, kg in entries(history):
        ref = str(kg["submission_id"])
        if ref not in rows:
            raise ValueError(f"Thiếu bài {ref}, kiểm tra trang kết quả.")
        row = rows[ref]
        status = row["status"].split(".")[-1].upper()
        score = row["publicScore"].strip()
        if status not in {"PENDING", "COMPLETE", "ERROR"} or bool(score) != (status == "COMPLETE"):
            raise ValueError(f"Điểm chưa xác nhận của {ref}.")
        value = float(score) if score else None
        if value is not None and (not isfinite(value) or value < 0):
            raise ValueError(f"Điểm không hợp lệ của bài {ref}.")
        if kg["public"] is not None and value != kg["public"]:
            raise ValueError(f"Điểm của bài {ref} đã thay đổi, cần đối chiếu lại nguồn.")
        changes.append((kg, status, value))
    for kg, status, value in changes:
        kg.update(status=status, public=value)


def dev14_files(history, folder=REPORT):
    base = Decimal(str(next(r["kaggle"]["public"] for r in history["versions"] if r["id"] == "v23c")))
    table = ["| Bản | Mã bài nộp | Trạng thái | Điểm public | Δ so với v23c |",
             "|---|---|---|---:|---:|"]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Bản", "ID", "Trạng thái", "Điểm public", "Δ %"])
    scores = folder / "kaggle.csv"
    for name, kg in entries(history):
        ref, status = kg["submission_id"], kg["status"]
        score = "" if kg["public"] is None else f"{kg['public']:.5f}"
        delta = f"{100 * (Decimal(score) / base - 1):+.4f}" if score else ""
        writer.writerow([name, ref, status, score, delta])
        link = f"https://www.kaggle.com/code/tantranmanh/v23c-{name.lower()}-dev14/versions/1"
        point = score.replace(".", ",") or "—"
        diff = delta.replace(".", ",") + "%" if delta else "—"
        table.append(f"| [{name}]({link}) | {ref} | {status} | {point} | {diff} |")
    path = folder / "README.md"
    text = path.read_text(encoding="utf8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError("Không xác định được vùng cập nhật điểm.")
    result = text.split(START)[0] + "\n".join([START, *table, END]) + text.split(END)[1]
    return {scores: buf.getvalue(), path: result}


def update(data):
    # Giữ cách gọi trực tiếp bằng python tools/update_v23c_scores.py.
    import sys
    if not __package__:
        sys.path.insert(0, str(REPORT.parents[1]))
    from tools.update_versions import history_lock, read_history, render

    with history_lock():
        history = read_history()
        apply_scores(history, data)
        render(history, save=True)
    print("Đã đồng bộ điểm A và D1 theo mã bài nộp.")


if __name__ == "__main__":
    cli = shutil.which("kaggle") or str(Path(os.environ.get("APPDATA", "")) /
                                        "Python/Python311/Scripts/kaggle.exe")
    update(subprocess.check_output([cli, "competitions", "submissions",
                                    "neurips-2026-smart-buildings", "--csv",
                                    "--page-size", "200"], encoding="utf8"))
