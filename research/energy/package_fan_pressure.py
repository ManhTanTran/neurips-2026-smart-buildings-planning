"""Đóng gói ngoại tuyến v9 và đối chiếu từng byte trên ba trace B đã chấm."""

import argparse
import ast
from contextlib import chdir
import hashlib
import inspect
import json
from pathlib import Path
from sys import stdlib_module_names
from time import perf_counter

import numpy as np
from smart_buildings import evaluate
from threadpoolctl import threadpool_limits

from hvac.policies.v1_modular.dispatch import HbdDispatch
from hvac.policies.v9_fan_pressure.policy import V9Policy
from research.energy.run_fan_pressure_pilot import (
    MANIFEST_SHA, ROOT, action_bytes, check_action, notebook_policy,
)


OUTPUT = ROOT / "kaggle_submission/v9_fan_pressure.ipynb"


def package():
    book = json.loads((ROOT / "kaggle_submission/v3_cma.ipynb").read_text(encoding="utf-8"))
    intro = book["cells"][0]
    attribution = "".join(intro["source"]).strip().split("\n\n")[-1]
    intro["source"] = (
        "# Smart Buildings 2026 — v9_fan_pressure\n\n"
        "V3 CMA `g04-06` thử thêm một điểm áp suất quạt giữa mức thắng và mức liền dưới. "
        "Chốt áp suất Phoenix xử lý lệnh đã chọn. Ứng viên đạt pilot ghép cặp trên ba ca train.\n\n"
        f"{attribution}\n").splitlines(keepends=True)
    dispatch = next(cell for cell in book["cells"] if "class HbdDispatch:" in "".join(cell["source"]))
    dispatch["source"] = ("import math\n\nimport numpy as np\n\n\n"
                          + inspect.getsource(HbdDispatch)).splitlines(keepends=True)
    entry = next(cell for cell in book["cells"] if "class SubmissionPolicy(" in "".join(cell["source"]))
    entry["source"] = ("from kaggle_evaluation import smart_buildings_inference_server\n\n\n"
                       + inspect.getsource(V9Policy)
                       + "\n\nclass SubmissionPolicy(V9Policy, smart_buildings_inference_server.Policy):\n"
                         "    pass\n").splitlines(keepends=True)
    allowed = stdlib_module_names | {"numpy", "kaggle_evaluation"}
    for index, cell in enumerate(book["cells"], 1):
        if cell["cell_type"] == "code":
            tree = ast.parse("".join(cell["source"]))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [item.name for item in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module if not node.level else ""]
                else:
                    continue
                if any(not name or name.split(".")[0] not in allowed for name in names):
                    raise ValueError(f"Ô {index} có import ngoài môi trường ngoại tuyến.")
            compile(tree, f"<ô Kaggle {index}>", "exec")
    return (json.dumps(book, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def verify(notebook_type, starter, trace_dir, pilot):
    cases = []
    with chdir(starter), threadpool_limits(1):
        for pair in pilot["pairs"]:
            case = pair["case"]
            expected = pair["b"]
            config = starter / "smart_buildings/training_scenarios" / case / "config.gin"
            trace = trace_dir / f"{config.parent.name}-midpoint.npz"
            env = evaluate.load_hybrid_environment(config)
            spec = env.action_spec()
            meta = evaluate.create_building_meta_data(env, config.parent)
            packed = notebook_type(meta, spec)
            python = V9Policy(meta, spec)
            packed_seconds = python_seconds = 0.
            with np.load(trace, allow_pickle=False) as data:
                observations = data["observations"]
            for pass_index in range(2):
                digest = hashlib.sha256()
                for step, obs in enumerate(observations, 1):
                    started = perf_counter()
                    packed_action = action_bytes(check_action(packed, obs, spec, env)[0])
                    packed_seconds += perf_counter() - started
                    started = perf_counter()
                    python_action = action_bytes(check_action(python, obs, spec, env)[0])
                    python_seconds += perf_counter() - started
                    if python_action != packed_action:
                        raise ValueError(f"Notebook lệch policy Python tại {case}, bước {step}.")
                    for value in packed_action:
                        digest.update(value)
                if len(observations) != pilot["steps"] or digest.hexdigest() != expected["action_sha256"]:
                    raise ValueError(f"Notebook lệch lệnh pilot tại {case}, lượt {pass_index + 1}.")
                packed.reset()
                python.reset()
                if packed.energy_cooling_guard_steps or packed.cooling_pressure_saturation.any():
                    raise ValueError("Notebook chưa xóa trạng thái chốt khi reset.")
            cases.append(dict(case=case, steps=len(observations), rooms=packed.nz, reset_match=True,
                              active_steps=expected["midpoint_steps"], action_sha256=digest.hexdigest(),
                              notebook_ms_per_action=1000 * packed_seconds / (2 * len(observations)),
                              python_ms_per_action=1000 * python_seconds / (2 * len(observations))))
            print(f"Notebook khớp {case} hai lượt, mỗi lượt {len(observations)} bước, "
                  f"gồm {expected['midpoint_steps']} bước dùng điểm giữa.", flush=True)
    if not any(case["active_steps"] for case in cases):
        raise ValueError("Trace kiểm tra không dùng điểm giữa.")
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True, help="Kết quả nằm cùng thư mục với trace B.")
    args = parser.parse_args()
    trace_dir = args.results.resolve().parent
    pilot = json.loads(args.results.read_text(encoding="utf-8"))
    if pilot["manifest_sha256"] != MANIFEST_SHA or not pilot["passed"] or not all(pilot["checks"].values()):
        raise ValueError("Chỉ đóng gói khi pilot đã khóa đạt toàn bộ tiêu chí.")
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    payload = package()
    temporary = trace_dir / OUTPUT.name
    temporary.write_bytes(payload)
    cases = verify(notebook_policy(temporary), args.starter.resolve(), trace_dir, pilot)
    with OUTPUT.open("xb") as stream:
        stream.write(payload)
    digest = hashlib.sha256(payload).hexdigest()
    report = dict(notebook=OUTPUT.relative_to(ROOT).as_posix(), sha256=digest,
                  action_spec=True, ok=True, cases=cases)
    (trace_dir / "package.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8", newline="\n")
    print(f"Notebook ngoại tuyến đã khóa SHA-256 {digest}.", flush=True)


if __name__ == "__main__":
    main()
