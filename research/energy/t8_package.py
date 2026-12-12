"""Đóng gói v21 từ v6_rule sau khi khóa và qua xác nhận T8."""

import json
import re
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from research.energy import breakdown
from research.energy.package_preflush_coil import load_entry
from research.energy.t8 import ROOT, RUN, SEED, STEPS, candidate_type, config_for, digest, wait_for_memory
from research.energy.t8_report import assess
from research.occupancy.benchmark_p0 import write_atomic, write_json


NOTEBOOK = ROOT / "kaggle_submission/v21_weekend_flush.ipynb"
BASE = ROOT / "kaggle_submission/v6_rule.ipynb"
HBD = "https://www.kaggle.com/code/nmindui/smartbuildingbynmindui"


def build(frozen):
    book = json.loads(BASE.read_text(encoding="utf-8"))
    source = (ROOT / "hvac/policies/v21_weekend_flush/policy.py").read_text(encoding="utf-8")
    source = source.replace("from ..v6_preflush.policy import V6Policy", "V6Policy = SubmissionPolicy")
    for key, value in frozen["parameters"].items():
        source, count = re.subn(rf"(?m)^    {key} = .+$", f"    {key} = {value!r}", source)
        if count != 1:
            raise ValueError(f"Không nhúng được tham số {key}.")
    source += "\n\nSubmissionPolicy = V21Policy\n"
    start = next(i for i, cell in enumerate(book["cells"])
                 if "SmartBuildingsInferenceServer(SubmissionPolicy)" in "".join(cell["source"]))
    book["cells"].insert(start, {"cell_type": "code", "metadata": {}, "execution_count": None,
                                 "outputs": [], "source": source.splitlines(keepends=True)})
    preface = (
        "# Smart Buildings 2026 · v21_weekend_flush\n\n"
        "Xả nhiệt sớm đêm Chủ nhật trên nền v6_rule. "
        f"Mã và tham số ứng viên có SHA-256 `{frozen['sha256']}`.\n\n"
        f"Heat-Balance Dispatch của nmindui, phiên bản 2, giấy phép Apache-2.0. [Nguồn HBD]({HBD}).\n"
    )
    book["cells"][0]["source"] = preface.splitlines(keepends=True)
    return book


def verify(book, arm, case, starter):
    notebook_type = load_entry(book, starter)
    reference = candidate_type(arm)
    elapsed = []
    early = 0

    class Check(reference):
        def __init__(self, meta, spec):
            super().__init__(meta, spec)
            self.notebook = notebook_type(building_meta_data=meta, action_spec=spec)

        def get_action(self, obs):
            nonlocal early
            expected = super().get_action(obs)
            started = perf_counter_ns()
            actual = self.notebook.get_action(obs)
            elapsed.append((perf_counter_ns() - started) / 1e6)
            if expected.keys() != actual.keys() or any(
                expected[key].tobytes() != actual[key].tobytes() for key in expected
            ):
                raise AssertionError(f"Notebook lệch lệnh ở bước {self.k}.")
            if self.stats.get("guarded_steps") or self.notebook.stats.get("guarded_steps"):
                raise AssertionError(f"Dùng lệnh dự phòng ở bước {self.k}.")
            early += int(self._early_window and bool(self.flush_plans))
            return expected

    wait_for_memory(1_500_000_000)
    _, scale = breakdown.run(config_for(case), STEPS, SEED, Check)
    if len(elapsed) != STEPS or not early or max(elapsed) > 8.0:
        raise ValueError(f"Không đạt kiểm tra notebook. {early} bước xả sớm, tối đa {max(elapsed):.3f} ms.")
    return dict(case=case, steps=STEPS, seed=SEED, early_steps=early, max_ms=max(elapsed),
                p95_ms=float(np.quantile(elapsed, .95)), guarded_steps=0, action_sha=scale["action_sha"])


def main():
    from smart_buildings import __file__ as package_path

    result = assess()
    if result["status"] != "đi tiếp sang đóng gói":
        raise ValueError("Điều kiện xác nhận T8 chưa đạt.")
    arm = result["chosen"]
    rows = result["screen"][arm]["rows"]
    case = next(row["case"] for row in rows if row["early_steps"] > 0)
    book = build(result["frozen"])
    breakdown.STARTER = Path(package_path).resolve().parents[1]
    receipt = verify(book, arm, case, breakdown.STARTER)
    write_atomic(NOTEBOOK, json.dumps(book, ensure_ascii=False, indent=1) + "\n")
    receipt.update(sha256=digest(NOTEBOOK), base_sha256=digest(BASE), candidate_sha256=result["frozen"]["sha256"],
                   hbd_source=HBD, hbd_license="Apache-2.0", notebook=NOTEBOOK.relative_to(ROOT).as_posix())
    write_json(RUN / "notebook.json", receipt)
    print(f'Notebook khớp {STEPS} bước, tối đa {receipt["max_ms"]:.3f} ms/bước.', flush=True)


if __name__ == "__main__":
    main()
