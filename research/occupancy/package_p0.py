"""Đóng gói bản nền được chọn sau khi chấm đủ P0."""

import json
from contextlib import chdir

import numpy as np

from .base_policy import (COLD_TANK_SOURCE, HOT_LOOP_SHA256, ROOT, STARTER,
                          ColdTankPolicy, SmoothRefinedRecoveryPolicy, notebook_source)
from .benchmark_p0 import CASES, OCC_SEED, OUTPUT, SCENARIOS, STEPS, sha256, write_atomic

NOTEBOOK_PATH = ROOT / "kaggle_submission/occupancy-p0.ipynb"
REPORT_PATH = ROOT / "reports/occupancy/p0.md"
SERVE = '''from kaggle_evaluation import smart_buildings_inference_server

smart_buildings_inference_server.SmartBuildingsInferenceServer(SubmissionPolicy).run(
    competition_data_folder=DATA_ROOT.as_posix() + "/"
)
'''


def code_cell(source):
    compile(source, "occupancy-p0", "exec")
    return {"cell_type": "code", "source": source.splitlines(keepends=True),
            "execution_count": None, "metadata": {}, "outputs": []}


def make_notebook(policy):
    if policy not in ("ColdTankPolicy", "SmoothRefinedRecoveryPolicy"):
        raise ValueError(f"Controller P0 không hợp lệ: {policy}")
    original, source = notebook_source()
    original_intro = "".join(original["cells"][0]["source"])
    attribution = original_intro.split("\n\n")[2].split("\nOnly supplied", 1)[0]
    intro = ("# Smart Buildings 2026 — Bản nền P0\n\n"
             f"Controller được chọn: `{policy}`.\n\n{attribution}\n")
    setup = "".join(original["cells"][1]["source"]).replace(
        "Attach the Smart Buildings competition data", "Hãy gắn dữ liệu cuộc thi Smart Buildings"
    )
    entry = f'''from kaggle_evaluation import smart_buildings_inference_server


class SubmissionPolicy({policy}, smart_buildings_inference_server.Policy):
    pass
'''
    return {
        "cells": [{"cell_type": "markdown", "metadata": {}, "source": intro.splitlines(keepends=True)},
                  code_cell(setup), code_cell(source), code_cell(COLD_TANK_SOURCE),
                  code_cell(entry), code_cell(SERVE)],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}},
        "nbformat": 4, "nbformat_minor": 4,
    }


def verify_policy(notebook, policy):
    """Kiểm tra lớp nhúng qua interface và action spec của simulator thật."""
    from smart_buildings import evaluate
    from research.submission.validate_notebook import install_inference_server_stub

    install_inference_server_stub()
    namespace = {}
    for cell in notebook["cells"][2:-1]:
        exec(compile("".join(cell["source"]), "occupancy-p0", "exec"), namespace)
    case = SCENARIOS / CASES[0]
    with chdir(STARTER):
        env = evaluate.load_hybrid_environment(case / "config.gin")
        env.metrics_path = None
        env._occupancy_normalization_constant = 125.0
        spec = env.action_spec()
        metadata = evaluate.create_building_meta_data(env, case)
        reference = {"ColdTankPolicy": ColdTankPolicy,
                     "SmoothRefinedRecoveryPolicy": SmoothRefinedRecoveryPolicy}[policy](metadata, spec)
        submission = namespace["SubmissionPolicy"](metadata, spec)
        env.building._occupancy._random_state.seed(OCC_SEED)
        obs, _ = env.reset()
        expected = evaluate.validate_action(reference.get_action(obs), spec)
        actual = evaluate.validate_action(submission.get_action(obs), spec)
        for key in expected:
            if not np.array_equal(expected[key], actual[key]):
                raise ValueError(f"Lệnh đầu tiên của notebook không khớp: {key}.")


def main():
    results = json.loads((OUTPUT / "paired.json").read_text(encoding="utf-8"))
    rows = results["cases"]
    if (tuple(row["case"] for row in rows) != CASES or results["steps"] != STEPS
            or results["occ_seed"] != OCC_SEED):
        raise ValueError("Kết quả thiếu kịch bản hoặc không khớp cấu hình P0.")
    mean_delta = sum(row["delta"] for row in rows) / len(rows)
    policy = "ColdTankPolicy" if mean_delta < 0 else "SmoothRefinedRecoveryPolicy"
    if results["policy"] != policy or results["mean_delta"] != mean_delta:
        raise ValueError("Kết luận P0 không khớp điểm theo cặp.")
    notebook = make_notebook(policy)
    verify_policy(notebook, policy)
    write_atomic(NOTEBOOK_PATH, json.dumps(notebook, ensure_ascii=False, indent=1) + "\n")
    base_mean = sum(row["hot_loop"] for row in rows) / len(rows)
    table = "\n".join(
        f"| `{row['case']}` | {row['hot_loop']:.8f} | {row['cold_tank']:.8f} | {row['delta']:+.8f} |"
        for row in rows
    )
    report = f'''# P0 — Khóa bản nền

Chọn `{policy}`. ColdTank thay đổi điểm trung bình {mean_delta:+.8f}
({mean_delta / base_mean:+.2%}) so với `SaturatedHotLoopPolicy`.
Điểm thấp hơn là tốt hơn. Mỗi cặp chạy {STEPS} bước với seed người {OCC_SEED}.

| Kịch bản | Hot Loop gốc | ColdTank | Chênh lệch |
| --- | ---: | ---: | ---: |
{table}

Notebook: `kaggle_submission/occupancy-p0.ipynb`.

- SHA-256 nguồn Hot Loop: `{HOT_LOOP_SHA256}`.
- SHA-256 notebook: `{sha256(NOTEBOOK_PATH.read_bytes())}`.
- Lệnh đầu tiên của notebook khớp lớp nguồn trên simulator cục bộ (`{CASES[0]}`).
- Điểm Kaggle: chưa có, đang chờ chủ dự án duyệt nộp.
'''
    write_atomic(REPORT_PATH, report)
    print(f"Đã đóng gói {policy} vào {NOTEBOOK_PATH.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
