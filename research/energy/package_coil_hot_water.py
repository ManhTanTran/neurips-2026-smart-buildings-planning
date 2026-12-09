"""Đóng gói v8 ngoại tuyến và kiểm tra lệnh trên trace Atlanta có tải coil."""

import argparse
import ast
from contextlib import chdir
import hashlib
import inspect
import json
from pathlib import Path
from sys import stdlib_module_names

import numpy as np
from smart_buildings import evaluate
from threadpoolctl import threadpool_limits

from hvac.policies.v8_coil_hot_water.policy import V8Policy
from research.energy.run_coil_hot_water_pilot import (
    MANIFEST_SHA, ROOT, action_bytes, check_action, notebook_policy,
)


OUTPUT = ROOT / "kaggle_submission/v8_coil_hot_water.ipynb"


def package():
    base_path = ROOT / "kaggle_submission/v3_cma.ipynb"
    book = json.loads(base_path.read_text(encoding="utf-8"))
    introduction = "".join(book["cells"][0]["source"])
    attribution = introduction.split("\n\n")[-1]
    book["cells"][0]["source"] = (
        "# Smart Buildings 2026 — v8_coil_hot_water\n\n"
        "V3 CMA `g04-06` với chốt Phoenix và điểm đặt nước nóng theo tải coil 4C. "
        "Ứng viên đạt điều kiện pilot trên hai ca train ghép cặp.\n\n"
        f"{attribution.rstrip()}\n").splitlines(keepends=True)
    entry = next(cell for cell in book["cells"]
                 if "class SubmissionPolicy(V3Policy," in "".join(cell["source"]))
    source = (
        "import math\n\nimport numpy as np\nfrom kaggle_evaluation import smart_buildings_inference_server\n\n"
        + inspect.getsource(V8Policy)
        + "\n\nclass SubmissionPolicy(V8Policy, smart_buildings_inference_server.Policy):\n    pass\n")
    entry["source"] = source.splitlines(keepends=True)
    allowed = stdlib_module_names | {"numpy", "kaggle_evaluation"}
    for index, cell in enumerate(book["cells"]):
        if cell["cell_type"] != "code":
            continue
        tree = ast.parse("".join(cell["source"]))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                imports = [node.module] if node.module and not node.level else [""]
            else:
                continue
            if any(name.split(".")[0] not in allowed for name in imports):
                raise ValueError(f"Ô {index + 1} có import ngoài môi trường Kaggle ngoại tuyến.")
        compile(tree, f"<ô Kaggle {index + 1}>", "exec")
    return json.dumps(book, ensure_ascii=False, indent=1) + "\n"


def verify(path, starter, trace):
    packed = notebook_policy(path)
    config = starter / "smart_buildings/training_scenarios/building_train_8/atlanta_1/config.gin"
    with chdir(starter), threadpool_limits(1), np.load(trace, allow_pickle=False) as data:
        env = evaluate.load_hybrid_environment(config)
        meta = evaluate.create_building_meta_data(env, config.parent)
        spec = env.action_spec()
        expected = V8Policy(meta, spec)
        actual = packed(meta, spec)
        observations = data["observations"]
        active = 0
        for step, obs in enumerate(observations, 1):
            reference = check_action(expected, obs, spec, env)[0]
            candidate = check_action(actual, obs, spec, env)[0]
            if action_bytes(reference) != action_bytes(candidate):
                raise ValueError(f"Lệnh notebook lệch policy Python ở bước {step}.")
            active += expected.coil_changed and expected.coil_has_load
        if len(observations) != 1440 or active == 0:
            raise ValueError("Trace Atlanta thiếu độ dài hoặc thiếu bước 4C đổi lệnh dưới tải.")
    return dict(building="building_train_8", weather="atlanta_1", steps=len(observations), rooms=expected.nz,
                steps_changed_under_load=active, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), ok=True,
                notebook=OUTPUT.relative_to(ROOT).as_posix(), against=["policy Python v8"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True, help="JSON pilot từ thư mục chứa trace.")
    args = parser.parse_args()
    result = json.loads(args.results.read_text(encoding="utf-8"))
    if result["manifest_sha256"] != MANIFEST_SHA or not result["passed"] or not all(result["checks"].values()):
        raise ValueError("Chỉ đóng gói khi kết quả từ manifest đã khóa đạt mọi tiêu chí.")
    trace = args.results.resolve().with_name("atlanta_1-4c.npz")
    temporary = args.results.resolve().with_name(OUTPUT.name)
    text = package()
    temporary.write_text(text, encoding="utf-8", newline="\n")
    checked = verify(temporary, args.starter.resolve(), trace)
    with OUTPUT.open("xb") as stream:
        stream.write(temporary.read_bytes())
    args.results.resolve().with_name("package.json").write_text(
        json.dumps(checked, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Notebook v8 khớp {checked['steps']} bước tại Atlanta, gồm "
          f"{checked['steps_changed_under_load']} bước 4C đổi lệnh dưới tải. "
          f"SHA-256 {checked['sha256']}.", flush=True)


if __name__ == "__main__":
    main()
