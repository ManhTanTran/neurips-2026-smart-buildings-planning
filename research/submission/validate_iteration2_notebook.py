"""Đối chiếu notebook Iteration 2 với controller đã chấm, hoàn toàn offline."""

from __future__ import annotations

import argparse
from hashlib import sha256 as digest
import json
from math import isfinite
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

import numpy as np

from build_iteration2_notebook import CONTROLLERS, DEFAULT_OUTPUT, RL, ROOT, STARTER, selected_sources
from build_notebook import sha256
from validate_notebook import install_inference_server_stub, source_text

TRACE_ROOT = ROOT / "experiments/model/dynamics-p6-v1/transitions"
CASES = ("building_train_8/denver_6", "building_train_2/denver_8")
STEPS = 8640
MAX_SECONDS = 9 * 3600


def replay(make_policy):
    from smart_buildings import evaluate

    original = Path.cwd()
    rows = []
    os.chdir(STARTER)
    try:
        for case in CASES:
            source = TRACE_ROOT / (case + ".npz")
            receipt = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))
            if sha256(source) != receipt["dataset_sha256"] or receipt["steps"] != STEPS:
                raise ValueError(f"Trace P6 không khớp receipt: {case}")
            directory = STARTER / "smart_buildings/training_scenarios" / case
            env = evaluate.load_hybrid_environment(directory / "config.gin")
            try:
                metadata = evaluate.create_building_meta_data(env, directory)
                spec = env.action_spec()
            finally:
                env.close()
            if metadata["observation_field_names"] != receipt["feature_names"]:
                raise ValueError(f"Schema quan sát không khớp trace: {case}")
            policy = make_policy(metadata, spec)
            with np.load(source, allow_pickle=False) as contents:
                observations = contents["obs"]
            if len(observations) != STEPS + 1 or not np.isfinite(observations).all():
                raise ValueError(f"Trace không đủ quan sát hợp lệ: {case}")
            action_hash = digest()
            start, cpu = time.perf_counter(), time.process_time()
            for obs in observations[:-1]:
                action = policy.get_action(obs)
                action_hash.update(action["continuous_action"].tobytes())
                action_hash.update(action["discrete_action"].tobytes())
            rows.append({
                "scenario": case, "steps": STEPS, "zones": receipt["zone_count"], "ahus": receipt["ahu_count"],
                "trace_sha256": receipt["dataset_sha256"], "actions_sha256": action_hash.hexdigest(),
                "replay_wall_seconds": time.perf_counter() - start, "replay_cpu_seconds": time.process_time() - cpu,
            })
            print(f"Đã phát lại {STEPS:,} bước: {case}.", flush=True)
    finally:
        os.chdir(original)
    return rows


def reference_replay(decision_path):
    _, definition, _ = selected_sources(decision_path)
    for path in (STARTER, CONTROLLERS, RL):
        sys.path.insert(0, str(path))
    from iteration2_policy_factory import checked_action, policy_type

    parent = policy_type("iteration2_selected", definition)

    class CheckedPolicy(parent):
        def __init__(self, metadata, spec):
            super().__init__(metadata, spec)
            self._validation_spec = spec

        def get_action(self, obs):
            return checked_action(super().get_action(obs), self._validation_spec)

    return replay(CheckedPolicy)


def replay_notebook(path, embedded_sha256, recipe_sha256):
    notebook = json.loads(path.read_text(encoding="utf-8"))
    setup, policy_cell, serve = [source_text(row) for row in notebook["cells"] if row["cell_type"] == "code"]
    for index, source in enumerate((setup, policy_cell, serve)):
        compile(source, f"notebook-cell-{index}", "exec")
    install_inference_server_stub()
    invocations = []

    class StubServer:
        def __init__(self, controller):
            self.controller = controller

        def run(self, *, competition_data_folder):
            invocations.append((self.controller, competition_data_folder))

    sys.modules["kaggle_evaluation.smart_buildings_inference_server"].SmartBuildingsInferenceServer = StubServer
    with TemporaryDirectory(prefix="iteration2-offline-") as location:
        working = Path(location).resolve()
        setup = setup.replace('Path("/kaggle/working/iteration2_final")', f"Path({working.as_posix()!r})")
        setup = setup.replace('Path("/kaggle/input/competitions/neurips-2026-smart-buildings")', f"Path({STARTER.as_posix()!r})")
        namespace = {}
        exec(setup, namespace)
        if namespace["RECIPE_SHA256"] != recipe_sha256 or namespace["CHECKSUMS"] != embedded_sha256:
            raise ValueError("Recipe hoặc source nhúng khác manifest.")
        if any(sha256(working / name) != checksum for name, checksum in embedded_sha256.items()):
            raise ValueError("Source/checkpoint sau giải nén khác manifest.")
        exec(policy_cell, namespace)
        for relative in (name for name in embedded_sha256 if name.endswith(".py")):
            module = relative[:-3].replace("/", ".")
            if module in sys.modules and Path(sys.modules[module].__file__).resolve() != working / relative:
                raise ValueError(f"Notebook import nhầm module bên ngoài: {module}.")
        exec(serve, namespace)
        if invocations != [(namespace["CompetitionPolicy"], STARTER.as_posix() + "/")]:
            raise ValueError("InferenceServer nhận sai class hoặc đường dẫn.")
        return replay(namespace["CompetitionPolicy"])


def runtime_budget(d5_seconds, replay_rows):
    # D5 đã bao gồm simulator và controller. Cộng thêm 10% và một lượt
    # inference trên topology chậm nhất cho mỗi ca để dự phòng khác biệt.
    elapsed = [row["replay_wall_seconds"] for row in replay_rows]
    if not elapsed or not all(isfinite(value) and value > 0 for value in (d5_seconds, *elapsed)):
        raise ValueError("Thời gian D5 và replay phải hữu hạn và dương.")
    extra = 30 * max(elapsed)
    estimate = 1.10 * d5_seconds + extra
    return {"d5_serial_wall_seconds": d5_seconds, "extra_replay_seconds": extra,
            "estimated_seconds": estimate, "limit_seconds": MAX_SECONDS, "pass": estimate <= MAX_SECONDS}


def validate(directory, decision_path):
    manifest = json.loads((directory / "source_manifest.json").read_text(encoding="utf-8"))
    notebook = directory / manifest["notebook"]
    if sha256(notebook) != manifest["notebook_sha256"] or sha256(decision_path) != manifest["decision_sha256"]:
        raise ValueError("Notebook hoặc quyết định D5 đã đổi.")
    decision = json.loads(decision_path.read_text(encoding="utf-8"))
    with TemporaryDirectory(prefix="iteration2-reference-") as temporary:
        reference = Path(temporary) / "reference.json"
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--decision", str(decision_path),
                        "--output", str(reference), "--reference-only"], cwd=ROOT, check=True)
        expected = json.loads(reference.read_text(encoding="utf-8"))
    with patch("socket.socket.connect", side_effect=RuntimeError("Kiểm định notebook phải chạy offline.")):
        packaged = replay_notebook(notebook, manifest["embedded_sha256"], manifest["recipe_sha256"])
    for ref, row in zip(expected, packaged, strict=True):
        for key in ("scenario", "steps", "trace_sha256", "actions_sha256"):
            if ref[key] != row[key]:
                raise ValueError(f"Action của notebook lệch controller đã chấm: {row['scenario']}.")
    budget = runtime_budget(decision["wall_seconds_by_policy"][decision["selected_policy"]], packaged)
    return {"task": "R8.3", "status": "PASS" if budget["pass"] else "STOP_RUNTIME",
            "notebook_sha256": manifest["notebook_sha256"], "mode": "offline_action_replay",
            "validated_actions": sum(row["steps"] for row in packaged), "cases": packaged, "runtime": budget}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    report = reference_replay(args.decision.resolve()) if args.reference_only else validate(args.directory, args.decision.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not args.reference_only:
        print(f"Kiểm định notebook: {report['status']}. Báo cáo {args.output}.", flush=True)


if __name__ == "__main__":
    main()
