"""Trích đúng bộ chuyển v23a và so lệnh với notebook trên quan sát giả."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

SOURCE_SHA = "c9ccdac6bf2820c5c60090684661b548231643944c6c503047f1e66bcb024d6c"


def verified_source(path, meta, observe):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Notebook v23a khác bản đã đối chiếu.")
    cells = json.loads(raw)["cells"]
    # Chỉ nạp định nghĩa policy. Thay lớp giao diện máy chủ bằng lớp rỗng.
    reference = {"smart_buildings_inference_server": SimpleNamespace(Policy=object)}
    for i in range(2, 9):
        source = "".join(cells[i]["source"])
        if i == 4:
            source = source.removeprefix("from kaggle_evaluation import smart_buildings_inference_server\n")
        exec(compile(source, f"v23a-{i}", "exec"), reference)
    module = "from hvac.policies.v6_preflush.policy import V6Policy as SubmissionPolicy\n" + source
    candidate = {}
    exec(compile(module, "v23a_k2", "exec"), candidate)
    regimes = candidate["REGIMES"]
    if (set(regimes) != {"mild", "cold"} or len(regimes["mild"]) != 23
            or regimes["mild"].keys() != regimes["cold"].keys()
            or candidate["WeatherRegime"].THRESHOLD_K != 273.15 - 16):
        raise ValueError("Sai cấu hình v23a đầy đủ.")
    for cold_start in (True, False):
        policies = [namespace["SubmissionPolicy"](meta()) for namespace in (reference, candidate)]
        for step in range(2016):
            row = observe(step)
            cold = (step // 504 % 2 == 0) == cold_start
            row[1] = np.nan if step % 67 == 6 else (236. if cold else 303.)
            left, right = [p.get_action(row.copy()) for p in policies]
            if left.keys() != right.keys() or any(
                left[k].dtype != right[k].dtype or left[k].shape != right[k].shape
                or left[k].tobytes() != right[k].tobytes() for k in left
            ):
                raise ValueError(f"Lệnh v23a lệch tại bước {step + 1}.")
        if any(p.regime_switches < 3 or p.stats.get("guarded_steps", 0) for p in policies):
            raise ValueError("Thiếu lần chuyển bộ hoặc có lỗi khi tính lệnh.")
    return module


if __name__ == "__main__":
    import runpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    fixtures = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tests/t10/test_k1.py"))
    code = verified_source(args.notebook, fixtures["meta"], fixtures["observe"])
    print("Khớp từng byte qua 4.032 bước giả. SHA-256 mã v23a", sha256(code.encode()).hexdigest())
