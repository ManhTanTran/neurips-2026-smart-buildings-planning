"""Đóng gói mỗi phase năng lượng thành một notebook nộp thẳng lên Kaggle.

Mỗi notebook là HBD cộng đúng một lớp, nên điểm Kaggle của nó so trực tiếp với HBD (0.00953).
Lệnh của notebook được so từng byte với policy gốc trên một chuỗi quan sát P2.

    python -m research.energy.build_phase_notebooks [arm ...]
"""

import inspect
import json
import sys
import time

from . import kaggle_layers, package
from .external.heat_balance_dispatch import HeatBalanceDispatchPolicy
from .study import file_sha, policy_type
from research.occupancy.base_policy import ROOT
from research.occupancy.benchmark_p0 import write_atomic, write_json
from research.occupancy.benchmark_recovery import read_json
from research.occupancy.package_p0 import code_cell

OUT = ROOT / "kaggle_submission"
LOG = ROOT / "experiments/energy/kaggle_phases.json"
ARMS = {
    "hbd": "E1 — HBD nguyên bản, kiểm tra bản sao khớp 0.00953",
    "hbd-e2": "E2 — Khởi động muộn nhất theo mô hình",
    "hbd-e3": "E3 — Làm mát ban đêm bằng gió ngoài",
    "hbd-e4": "E4 — Biên tiện nghi thích nghi theo sai số dự báo",
    "hbd-p6": "E5 — Ghép nhận biết phòng trống P6",
    "hbd-coldramp": "E2b — Đêm lạnh làm ấm sớm và từ từ (ý tưởng từ cpu_b + occupancy)",
}
LOCAL = {"coldramp": kaggle_layers.HbdColdRamp}


def local_notebook(arm):
    mixin = LOCAL[arm.split("-", 1)[1]]
    reference = type("Hbd" + mixin.__name__, (mixin, HeatBalanceDispatchPolicy), {})
    book = package.make_notebook("hbd", HeatBalanceDispatchPolicy)
    cells = book["cells"]
    entry = next(i for i, cell in enumerate(cells)
                 if cell["cell_type"] == "code" and "class SubmissionPolicy" in "".join(cell["source"]))
    cells.insert(entry, code_cell(inspect.getsource(kaggle_layers)))
    cells[entry + 1] = code_cell("from kaggle_evaluation import smart_buildings_inference_server\n\n"
                                 f"class SubmissionPolicy({mixin.__name__}, HeatBalanceDispatchPolicy, "
                                 "smart_buildings_inference_server.Policy):\n    pass\n")
    return book, reference


def build(arm):
    if arm in ("hbd",) or arm.split("-", 1)[-1] not in LOCAL:
        reference = policy_type(arm)
        book = package.make_notebook(arm, reference)
    else:
        book, reference = local_notebook(arm)
    header = "".join(book["cells"][0]["source"]).split("\n", 1)[1].replace(
        "Ứng viên đã xác nhận trên tập phát triển", "Nhánh thử nghiệm, chưa xác nhận trên tập phát triển:")
    book["cells"][0]["source"] = f"# Smart Buildings 2026 — {ARMS[arm]}\n{header}".splitlines(keepends=True)
    started = time.perf_counter()
    checked = package.verify(book, reference)
    path = OUT / f"energy-{arm}.ipynb"
    write_atomic(path, json.dumps(book, ensure_ascii=False, indent=1) + "\n")
    return dict(arm=arm, phase=ARMS[arm], notebook=path.relative_to(ROOT).as_posix(), sha256=file_sha(path),
                verify_seconds=round(time.perf_counter() - started, 1), **checked)


def build_tuned():
    from . import tune_hbd

    confirmed = read_json(tune_hbd.OUT / "confirmed.json")
    choice = read_json(tune_hbd.OUT / "selected.json")
    if choice != confirmed["selection"]:
        raise ValueError("Cần xác nhận đúng bộ tham số đã khóa trước khi đóng gói.")
    base = choice["base"]
    reference = tune_hbd.tuned_policy(base, choice["params"])
    book = package.make_notebook(base, policy_type(base))
    summary = (f"# Smart Buildings 2026 — HBD với bộ tham số CMA-ES\n\n"
               f"Ứng viên `{choice['winner']}` trên nền `{base}`. "
               f"Đổi điểm {confirmed['delta']:+.3%} trên 14 cặp phát triển và "
               f"{'đạt' if confirmed['passed'] else 'không đạt'} điều kiện xác nhận.\n\n")
    header = "".join(book["cells"][0]["source"]).split("\n\n", 2)[2]
    book["cells"][0]["source"] = (summary + header).splitlines(keepends=True)
    entry = next(i for i, cell in enumerate(book["cells"])
                 if cell["cell_type"] == "code" and "class SubmissionPolicy" in "".join(cell["source"]))
    inherited = "".join(book["cells"][entry]["source"]).replace("class SubmissionPolicy(", "class TunedBasePolicy(", 1)
    constants = "\n".join(f"    {name} = {choice['params'][name]!r}" for name in tune_hbd.BOUNDS)
    book["cells"][entry] = code_cell(inherited + "\n\nclass SubmissionPolicy(TunedBasePolicy):\n" + constants + "\n")
    checked = package.verify(book, reference)
    dest = OUT / "energy-hbd-cma.ipynb"
    write_atomic(dest, json.dumps(book, ensure_ascii=False, indent=1) + "\n")
    return dict(arm="hbd-cma", notebook=dest.relative_to(ROOT).as_posix(), sha256=file_sha(dest),
                development_passed=confirmed["passed"], **checked)


def main():
    arms = sys.argv[1:] or list(ARMS)
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    for arm in arms:
        log[arm] = build_tuned() if arm == "hbd-cma" else build(arm)
        write_json(LOG, log)
        print(json.dumps(log[arm], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
