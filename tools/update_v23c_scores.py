"""Cập nhật điểm công khai A và D1 từ Kaggle CLI theo mã bài nộp."""
import csv
import io
import os
from decimal import Decimal
from pathlib import Path
import shutil
import subprocess

REPORT = Path(__file__).resolve().parents[1] / "reports/v23c"
IDS = {"A": "59854779", "D1": "59847507"}
BASE = Decimal("0.00936")
START, END = "<!-- scores:start -->", "<!-- scores:end -->"


def update(data, folder=REPORT):
    rows = {r["ref"]: r for r in csv.DictReader(io.StringIO(data.lstrip("\ufeff")))}
    table = ["| Bản | Mã bài nộp | Trạng thái | Điểm public | Δ so với v23c |",
             "|---|---|---|---:|---:|"]
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Bản", "ID", "Trạng thái", "Điểm public", "Δ %"])
    scores = folder / "kaggle.csv"
    old = {}
    if scores.exists():
        with scores.open(encoding="utf8") as stream:
            old = {r["ID"]: r["Điểm public"] for r in csv.DictReader(stream)}
    for name, ref in IDS.items():
        if ref not in rows:
            raise ValueError(f"Thiếu bài {ref}, kiểm tra tài khoản và trang kết quả.")
        row = rows[ref]
        status = row["status"].split(".")[-1].upper()
        if not status.isalpha():
            raise ValueError("Trạng thái Kaggle không hợp lệ")
        score = row["publicScore"].strip()
        if old.get(ref) and not score:
            raise ValueError(f"Kaggle không còn trả điểm của {ref}, giữ bản trước.")
        delta = ""
        if score:
            value = Decimal(score)
            if not value.is_finite() or status != "COMPLETE":
                raise ValueError(f"Điểm chưa xác nhận của {ref}")
            score = format(value, "f")
            delta = f"{100 * (value / BASE - 1):+.4f}"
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
    for target, content in [(scores, buf.getvalue()), (path, result)]:
        if not target.exists() or target.read_text(encoding="utf8") != content:
            target.write_text(content, encoding="utf8", newline="\n")
    print(buf.getvalue())


if __name__ == "__main__":
    cli = shutil.which("kaggle") or str(Path(os.environ.get("APPDATA", "")) /
                                        "Python/Python311/Scripts/kaggle.exe")
    update(subprocess.check_output([cli, "competitions", "submissions",
                                    "neurips-2026-smart-buildings", "--csv",
                                    "--page-size", "200"], encoding="utf8"))
