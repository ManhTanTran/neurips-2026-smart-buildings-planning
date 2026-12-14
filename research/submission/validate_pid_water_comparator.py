"""Phát lại action từ notebook PID Water trên trace lịch sử, không gọi Kaggle."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from build_pid_water_comparator import DEFAULT_OUTPUT, LICENSE_FILES, POLICY_FILES, ROOT, STARTER, sha256
from validate_notebook import install_inference_server_stub, source_text

CASES = ("building_train_8/atlanta_1", "building_train_2/fairbanks_2")
TRACE_ROOT = ROOT / "experiments/model/dynamics-p6-v1/transitions"


def action_space(width, low, high, dtype):
    return SimpleNamespace(shape=(width,), low=np.full(width, low, dtype=dtype), high=np.full(width, high, dtype=dtype))


def replay_case(policy_class, scenario):
    path = TRACE_ROOT / (scenario + ".npz")
    recorded = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    if recorded["policy"] != "pid_water" or recorded["steps"] != 8640 or sha256(path) != recorded["dataset_sha256"]:
        raise ValueError(f"Trace PID Water thiếu hoặc bị đổi: {scenario}")
    source = (STARTER / "smart_buildings/training_scenarios" / scenario / "config.gin").read_text(encoding="utf-8")
    schedule = {}
    for name in (
        "time_zone", "morning_start_hour", "evening_start_hour", "heating_setpoint_day",
        "cooling_setpoint_day", "heating_setpoint_night", "cooling_setpoint_night",
    ):
        schedule[name] = json.loads(re.search(fr"^{name}\s*=\s*(.+)$", source, re.MULTILINE)[1])
    csize, dsize = recorded["continuous_action_shape"][1], recorded["discrete_action_shape"][1]
    metadata = {
        **recorded["action_indices"], **schedule,
        "comfort_temp_window": (schedule["heating_setpoint_day"], schedule["cooling_setpoint_day"]),
        "eco_temp_window": (schedule["heating_setpoint_night"], schedule["cooling_setpoint_night"]),
        "n_continuous_action": csize, "n_discrete_action": dsize,
        "observation_field_names": recorded["feature_names"],
        "observation_normalization_metadata": recorded["normalization"],
        "ahu_zone_assignments": recorded["ahu_zone_assignments"],
    }
    spec = {
        "continuous_action": action_space(csize, -1, 1, np.float32),
        "discrete_action": action_space(dsize, 0, 1, np.int32),
    }
    policy = policy_class(metadata, spec)
    maximum = 0.0
    start = time.perf_counter()
    with np.load(path, allow_pickle=False) as data:
        obs = data["obs"]
        continuous, discrete = data["continuous_action"], data["discrete_action"]
    for step in range(recorded["steps"]):
        action = policy.get_action(obs[step])
        if not np.array_equal(action["discrete_action"], discrete[step]):
            raise ValueError(f"Action rời rạc đổi tại {scenario}/{step}.")
        maximum = max(maximum, float(np.max(np.abs(action["continuous_action"] - continuous[step]))))
        if maximum > 1e-7:
            raise ValueError(f"Action liên tục đổi tại {scenario}/{step}: {maximum}.")
    return {
        "scenario": scenario, "steps": recorded["steps"], "zones": recorded["zone_count"],
        "ahus": recorded["ahu_count"], "max_continuous_delta": maximum,
        "trace_sha256": recorded["dataset_sha256"], "wall_seconds": time.perf_counter() - start,
    }


def validate(directory):
    manifest = json.loads((directory / "pid_water_source_manifest.json").read_text(encoding="utf-8"))
    notebook_path = directory / manifest["notebook"]
    if sha256(notebook_path) != manifest["notebook_sha256"]:
        raise ValueError("Notebook không khớp manifest.")
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    cells = [source_text(c) for c in notebook["cells"] if c["cell_type"] == "code"]
    for i, cell in enumerate(cells):
        compile(cell, f"pid-water-cell-{i}", "exec")
    install_inference_server_stub()
    stub = sys.modules["kaggle_evaluation.smart_buildings_inference_server"]
    calls = []

    class Server:
        def __init__(self, policy):
            self.policy = policy

        def run(self, *, competition_data_folder):
            calls.append((self.policy, competition_data_folder))

    stub.SmartBuildingsInferenceServer = Server
    with tempfile.TemporaryDirectory(prefix="pid-water-") as folder:
        local = Path(folder).resolve()
        ns = {}
        setup = cells[0].replace('Path("/kaggle/working/iteration2_pid_water")', f"Path({local.as_posix()!r})")
        exec(compile(setup, "pid-water-offline-setup", "exec"), ns)
        for name, path in POLICY_FILES.items():
            if sha256(local / "smart_buildings/baselines" / name) != manifest["embedded_sources"][name] or (
                sha256(path) != manifest["embedded_sources"][name]
            ):
                raise ValueError(f"Source nhúng PID Water không đúng: {name}")
        for name, path in LICENSE_FILES.items():
            if sha256(local / name) != manifest["embedded_licenses"][name] or (
                sha256(path) != manifest["embedded_licenses"][name]
            ):
                raise ValueError(f"License hoặc NOTICE không khớp: {name}")
        exec(cells[1], ns)
        if not Path(sys.modules["smart_buildings.baselines.pid_plus"].__file__).is_relative_to(local):
            raise ValueError("Đã import nhầm module từ môi trường thay vì từ notebook.")
        exec(cells[2], ns)
        if calls != [(ns["CompetitionPolicy"], "/kaggle/input/competitions/neurips-2026-smart-buildings/")]:
            raise ValueError("Notebook truyền sai class hoặc đường dẫn cho inference server.")
        rows = []
        for case in CASES:
            row = replay_case(ns["CompetitionPolicy"], case)
            rows.append(row)
            print(f"{case}: {row['steps']} action khớp trace PID Water.", flush=True)
    return {"status": "PASS", "notebook_sha256": sha256(notebook_path), "cases": rows,
            "validated_actions": sum(r["steps"] for r in rows), "mode": "offline_action_replay"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = validate(args.directory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
