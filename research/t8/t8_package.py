"""Đóng gói v21 từ v6_rule sau khi khóa và qua xác nhận T8."""

import json
import re
from time import perf_counter_ns

import numpy as np

from research.energy.package_preflush_coil import load_entry
from research.t8.t8 import ROOT, RUN, SEED, STEPS, candidate_type, digest, trace_path
from research.t8.t8_report import assess
from research.checkpoints import write_atomic, write_json


NOTEBOOK = ROOT / "experiments/hvac/notebooks/v21_weekend_flush.ipynb"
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
    path = trace_path("screen", arm, case)
    with np.load(path, allow_pickle=False) as replay:
        obs = replay["replay_obs"]
        meta = json.loads(str(replay["replay_metadata"]))
        meta["zone_map"] = replay["replay_zone_map"]
        actions = {key + "_action": replay["replay_" + key] for key in ("continuous", "discrete")}
        early = int(replay["early"].sum())
        action_sha = str(replay["action_sha"])
    if len(obs) != STEPS or not early or any(len(values) != STEPS for values in actions.values()):
        raise ValueError("Bản ghi phát lại thiếu bước hoặc chưa từng xả sớm.")
    original = reference(meta, None)
    packed = notebook_type(building_meta_data=meta, action_spec=None)
    elapsed = []
    for step, observation in enumerate(obs):
        expected = original.get_action(observation)
        started = perf_counter_ns()
        actual = packed.get_action(observation)
        elapsed.append((perf_counter_ns() - started) / 1e6)
        for reply in (expected, actual):
            if reply.keys() != actions.keys() or any(
                reply[k].tobytes() != values[step].tobytes() for k, values in actions.items()
            ):
                raise AssertionError(f"Lệch lệnh đã lưu ở bước {step}.")
        if original.stats.get("guarded_steps") or packed.stats.get("guarded_steps"):
            raise AssertionError(f"Dùng lệnh dự phòng ở bước {step}.")
    if max(elapsed) > 8.0:
        raise ValueError(f"Thời gian tối đa {max(elapsed):.3f} ms vượt 8 ms/bước.")
    return dict(case=case, steps=STEPS, seed=SEED, early_steps=early, max_ms=max(elapsed),
                p95_ms=float(np.quantile(elapsed, .95)), guarded_steps=0, action_sha=action_sha)


def main():
    result = assess()
    if result["status"] != "đi tiếp sang đóng gói":
        raise ValueError("Điều kiện xác nhận T8 chưa đạt.")
    arm = result["chosen"]
    rows = result["screen"][arm]["rows"]
    case = next(row["case"] for row in rows if row["early_steps"] > 0)
    book = build(result["frozen"])
    receipt = verify(book, arm, case, (ROOT / "starter-kit").resolve())
    write_atomic(NOTEBOOK, json.dumps(book, ensure_ascii=False, indent=1) + "\n")
    receipt.update(sha256=digest(NOTEBOOK), base_sha256=digest(BASE), candidate_sha256=result["frozen"]["sha256"],
                   hbd_source=HBD, hbd_license="Apache-2.0", notebook=NOTEBOOK.relative_to(ROOT).as_posix())
    write_json(RUN / "notebook.json", receipt)
    print(f'Notebook khớp {STEPS} bước, tối đa {receipt["max_ms"]:.3f} ms/bước.', flush=True)


if __name__ == "__main__":
    main()
