"""Đóng gói và kiểm tra notebook Kaggle của policy PW đã khóa."""

import argparse
import ast
from contextlib import chdir
import json
from pathlib import Path
from sys import stdlib_module_names
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from research.energy.preflush_coil_policy import ROOT, digest, load_arms, source
from research.energy.preflush_coil_replay import configure
from research.energy.preflush_coil_rollout import json_write, make_env
from research.energy.run_coil_hot_water_pilot import action_bytes, check_action
from research.energy.run_preflush_coil_pilot import MANIFEST
from research.submission.validate_notebook import install_inference_server_stub


NOTEBOOK = ROOT / "kaggle_submission/v10_preflush_coil_hot_water.ipynb"


def package(preflush, protocol):
    base_path = ROOT / protocol["artifacts"]["W"]["path"]
    water = json.loads(base_path.read_text(encoding="utf-8"))
    air = json.loads(preflush.read_text(encoding="utf-8"))
    added = [cell for cell in air["cells"]
             if any(tag in ("preflush_shared", "preflush_decision") for tag in cell["metadata"].get("tags", ()))]
    if len(added) != 2 or protocol["artifacts"]["P"]["submission"] != 59612289:
        raise ValueError("Các ô preflush khác quy tắc B đã khóa.")
    dispatch = (
        "class SubmissionPolicy(PreflushControl, RulePreflush, V8Policy, "
        "smart_buildings_inference_server.Policy):\n"
        '    """Bật B và 4C, áp dụng 4C lên tải coil của lệnh gió cuối."""\n\n'
        "    def __init__(self, building_meta_data, action_spec=None, use_p=True, use_w=True):\n"
        "        self.PREFLUSH_ENABLED = use_p\n"
        "        self.USE_COIL_HOT_WATER = use_w\n"
        "        super().__init__(building_meta_data, action_spec)\n"
    )
    added.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": dispatch.splitlines(keepends=True)})
    entry = next(index for index, cell in enumerate(water["cells"])
                 if "SmartBuildingsInferenceServer(SubmissionPolicy)" in source(cell))
    water["cells"][entry:entry] = added
    attribution = source(water["cells"][0]).strip().split("\n\n")[-1]
    water["cells"][0]["source"] = (
        "# Smart Buildings 2026 · v10 preflush + nước nóng theo tải coil\n\n"
        "Ghép đúng quy tắc B của bài #59612289 với điểm đặt nước 4C của bài #59613608. "
        "Giữ bộ tham số CMA g04-06 và chốt áp suất Phoenix. Chạy CPU ngoại tuyến.\n\n"
        f"{attribution}\n"
    ).splitlines(keepends=True)

    allowed = stdlib_module_names | {"numpy", "kaggle_evaluation"}
    for cell in water["cells"]:
        if cell["cell_type"] != "code":
            continue
        cell.update(outputs=[], execution_count=None)
        for node in ast.walk(ast.parse(source(cell))):
            if isinstance(node, ast.Import):
                imports = {name.name.split(".")[0] for name in node.names}
            elif isinstance(node, ast.ImportFrom):
                imports = {node.module.split(".")[0]} if node.module and not node.level else {""}
            else:
                continue
            if not imports <= allowed:
                raise ValueError(f"Ô Kaggle có import ngoài môi trường ngoại tuyến: {imports!r}")
    return water


def load_entry(book, starter):
    install_inference_server_stub()
    from kaggle_evaluation import smart_buildings_inference_server as server

    calls = []

    class LocalServer:
        def __init__(self, policy):
            if not issubclass(policy, server.Policy):
                raise ValueError("Lớp notebook sai interface Kaggle.")
            self.policy = policy

        def run(self, *, competition_data_folder):
            if Path(competition_data_folder).resolve() != starter:
                raise ValueError("Ô máy chủ nhận sai đường dẫn dữ liệu.")
            calls.append(self.policy)

    server.SmartBuildingsInferenceServer = LocalServer
    namespace = {}
    for i, cell in enumerate(c for c in book["cells"] if c["cell_type"] == "code"):
        code = source(cell)
        if i == 0:
            code = code.replace("/kaggle/input/competitions/neurips-2026-smart-buildings", starter.as_posix())
        exec(compile(code, f"<ô Kaggle {i + 1}>", "exec"), namespace)
    if calls != [namespace["SubmissionPolicy"]]:
        raise ValueError("Notebook chưa khởi tạo đúng lớp Kaggle.")
    return calls[0]


def verify_case(cls, reference, starter, case, protocol, output, measured):
    env, meta, spec = make_env(starter, case, protocol)
    packed = cls(building_meta_data=meta, action_spec=spec)
    original = reference(meta, spec)
    always_packed = cls(building_meta_data=meta, action_spec=spec)
    always_original = reference(meta, spec)
    file = output / case["name"].replace("/", "__") / "PW.npz"
    if digest(file) != measured["trace_sha256"]:
        raise ValueError(f"Trace {case['name']} sai SHA-256.")
    times = []
    with np.load(file, allow_pickle=False) as trace:
        for step, obs in enumerate(trace["observation"]):
            if step == protocol["treatment_steps"]:
                configure(packed, "A")
                configure(original, "A")
            clock = perf_counter_ns()
            deployed_action = check_action(always_packed, obs, spec, env)[0]
            times.append((perf_counter_ns() - clock) / 1e6)
            if action_bytes(deployed_action) != action_bytes(check_action(always_original, obs, spec, env)[0]):
                raise ValueError(f"Lệnh bật cả hai công tắc bị lệch ở bước {step}.")
            observed = trace["continuous"][step].tobytes(), trace["discrete"][step].tobytes()
            if (action_bytes(check_action(packed, obs, spec, env)[0]) != observed
                    or action_bytes(check_action(original, obs, spec, env)[0]) != observed):
                raise ValueError(f"Notebook lệch lệnh đã chạy pilot ở bước {step}.")
        return dict(steps=len(times), mean_ms=float(np.mean(times)), p95_ms=float(np.quantile(times, .95)),
                    p_steps=int(trace["p_effect"].sum()), w_steps=int(trace["w_effect"].sum()),
                    trace_sha256=digest(file))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starter", required=True, type=Path)
    parser.add_argument("--preflush", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    args = parser.parse_args()
    starter, preflush, results = (value.resolve() for value in (args.starter, args.preflush, args.results))
    protocol = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pilot = json.loads(results.read_text(encoding="utf-8"))
    if pilot["manifest_sha256"] != digest(MANIFEST):
        raise ValueError("Kết quả pilot lệch manifest đã khóa.")
    for path, expected in protocol["code_sha256"].items():
        if digest(ROOT / path) != expected:
            raise ValueError(f"Mã pilot sai SHA-256 ở {path}.")
    _, reference = load_arms(protocol, preflush)
    book = package(preflush, protocol)
    cls = load_entry(book, starter)
    measurements = {}
    with chdir(starter), threadpool_limits(1):
        for case, decision in zip(protocol["cases"], pilot["cases"], strict=True):
            if case["name"] != decision["case"]:
                raise ValueError("Kết quả và manifest khác ca.")
            measurements[case["name"]] = verify_case(
                cls, reference, starter, case, protocol, results.parent, decision["arms"]["PW"])
            result = measurements[case["name"]]
            print(f"{case['name']} · {result['steps']} lệnh khớp, P95 {result['p95_ms']:.3f} ms.", flush=True)
    if not any(v["p_steps"] and v["w_steps"] for v in measurements.values()):
        raise ValueError("Kiểm tra cần trace có đủ hai cơ chế đổi lệnh.")

    payload = (json.dumps(book, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if NOTEBOOK.exists():
        if NOTEBOOK.read_bytes() != payload:
            raise ValueError("Đường dẫn v10 đã có notebook khác.")
    else:
        with NOTEBOOK.open("xb") as file:
            file.write(payload)
    json_write(results.parent / "package_v10.json", {
        "notebook": NOTEBOOK.relative_to(ROOT).as_posix(), "sha256": digest(NOTEBOOK),
        "version": "v10", "manifest_sha256": digest(MANIFEST), "entry_point_checked": True,
        "candidate": "PW đã khóa", "cases": measurements,
    })
    print(f"Notebook ngoại tuyến {NOTEBOOK.name} · SHA-256 {digest(NOTEBOOK)}.", flush=True)


if __name__ == "__main__":
    main()
