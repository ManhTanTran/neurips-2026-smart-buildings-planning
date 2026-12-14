"""Đọc và kiểm tra sổ điểm trước khi sinh tài liệu, không kết nối Kaggle."""

from hashlib import sha256
from math import isfinite
from pathlib import Path

from hvac.registry import ROOT


STATUSES = {
    "COMPLETE": "COMPLETE", "PENDING": "PENDING", "ERROR": "ERROR",
    "INHERITED": "Kế thừa", "RESEARCH": "Nghiên cứu",
    "NOT_SUBMITTED": "Chưa nộp", "NO_SCORE": "Chưa có điểm", "CANDIDATE": "Ứng viên",
}


def rows_by_id(history):
    entries = history["versions"] + history["notebook_submissions"]
    rows = {r["id"]: r for r in entries}
    if len(rows) != len(entries):
        raise ValueError("Sổ có mã phiên bản trùng.")
    return rows


def submission_ids(kg):
    return [kg["submission_id"]] if kg["submission_id"] is not None else kg.get("submission_ids", [])


def notebooks(row):
    """Không suy ra tệp đã nộp từ notebook đối chiếu hay tệp dựng lại."""
    kg = row["kaggle"]
    if kg["notebook"]:
        if kg.get("inherited_from"):
            role = "Kế thừa từ " + kg["inherited_from"]
        elif kg["status"] in {"PENDING", "COMPLETE", "ERROR"}:
            role = "Theo sổ Kaggle"
        else:
            role = STATUSES[kg["status"]]
        yield kg, role
    for pin in row.get("references", []):
        yield pin, pin["role"]
    package = row.get("packaged")
    if package and package["notebook"] == kg["notebook"] and package["sha256"] != kg["sha256"]:
        raise ValueError(f"Hai SHA-256 khác nhau cho cùng tệp ở {row['id']}.")
    if package and package["notebook"] != kg["notebook"]:
        yield package, "Dựng từ mã Python"


def validate(history):
    rows = rows_by_id(history)
    primary = history["main_policy"]
    if primary not in {r["id"] for r in history["versions"]} or primary not in history["summary"]:
        raise ValueError("Bản chính phải có lớp Python và xuất hiện trong bảng tóm tắt.")
    if len(set(history["summary"])) != len(history["summary"]) or set(history["summary"]) - rows.keys():
        raise ValueError("Bảng tóm tắt có mã trùng hoặc thiếu.")
    files, ids = {}, set()
    for key, row in rows.items():
        parent = row["parent"]
        path = {key}
        while parent is not None:
            if parent not in rows or parent in path:
                raise ValueError(f"Nền không hợp lệ cho {key} ở {parent}.")
            path.add(parent)
            parent = rows[parent]["parent"]
        kg = row["kaggle"]
        status, value = kg["status"], kg["public"]
        if status not in STATUSES or (value is not None) != (status in {"COMPLETE", "INHERITED"}):
            raise ValueError(f"Trạng thái và điểm công khai không khớp ở {key}.")
        if value is not None and (not isfinite(value) or value < 0):
            raise ValueError(f"Điểm không hợp lệ ở {key}.")
        if status == "INHERITED" and value != rows[kg["inherited_from"]]["kaggle"]["public"]:
            raise ValueError(f"Sai điểm kế thừa ở {key}.")
        if kg["submission_id"] is not None and kg.get("submission_ids"):
            raise ValueError(f"Hai cách ghi mã bài ở {key}.")
        for ref in submission_ids(kg):
            if not isinstance(ref, int) or ref < 1 or ref in ids or status not in {"PENDING", "COMPLETE", "ERROR"}:
                raise ValueError(f"Mã bài thiếu căn cứ hoặc trùng ở {key}.")
            ids.add(ref)
        if not kg.get("source") or not (ROOT / kg["source"]).is_file():
            raise ValueError(f"Thiếu nguồn của {key}.")
        if bool(kg["notebook"]) != bool(kg["sha256"]):
            raise ValueError(f"Thiếu đường dẫn hoặc SHA-256 ở {key}.")
        if kg.get("notebook_status") == "chưa xác định" and kg["notebook"]:
            raise ValueError(f"Chưa có biên nhận gắn {key} với một tệp cụ thể.")
        for pin, _ in notebooks(row):
            name = pin["notebook"]
            file = ROOT / name
            if (not name.startswith(("notebooks/", "kaggle_submission/", "experiments/hvac/notebooks/"))
                    or ".." in Path(name).parts or file.suffix != ".ipynb" or not file.is_file()):
                raise ValueError(f"Không tìm thấy notebook của {key} trong kho.")
            if name not in files:
                files[name] = sha256(file.read_bytes()).hexdigest()
            if files[name] != pin["sha256"]:
                raise ValueError(f"Sai SHA-256 của {name}.")
        for field in ("train", "dev", "holdout"):
            result = row[field]
            if result and result.get("mean") is not None and not isfinite(result["mean"]):
                raise ValueError(f"Điểm {field} không hợp lệ ở {key}.")
    main = rows[primary]["kaggle"]
    if main["status"] != "COMPLETE":
        raise ValueError("Bản chính cần có điểm công khai đã xác nhận.")
    return rows
