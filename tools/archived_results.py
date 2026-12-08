"""Đọc bảng điểm CMA-ES đã khóa cho các cặp phát triển của v3."""

import re

import numpy as np

from hvac.registry import ROOT


def cma_rows(folder, jobs, components, read_json):
    rows = {}
    for case, _, steps, seed in jobs:
        path = ROOT / folder / (case.replace("/", "__") + ".json")
        row = read_json(path)
        if (row["case"], row["steps"], row["seed"]) != (case, steps, seed):
            raise ValueError(f"Kết quả CMA-ES khác cấu hình dev: {path}.")
        parts = np.array([row["parts"][key] for key in components], dtype=float)
        if not np.isfinite(parts).all() or not np.isclose(parts.sum(), row["score"], atol=1.e-8, rtol=1.e-6):
            raise ValueError(f"Tổng thành phần CMA-ES không khớp: {path}.")
        hashes = {key: row[key] for key in ("initial_sha", "occupancy_sha", "action_sha")}
        if any(not re.fullmatch("[0-9a-f]{64}", value) for value in hashes.values()):
            raise ValueError(f"Thiếu mã kiểm tra CMA-ES: {path}.")
        rows[case] = dict(parts=parts, score=row["score"], seconds=row["seconds"], **hashes)
    return rows
