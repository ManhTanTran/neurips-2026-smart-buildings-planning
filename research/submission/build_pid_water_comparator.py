"""Đóng gói PID Water đã ghim thành notebook đối chứng Kaggle."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import subprocess
import zlib

from build_notebook import ROOT, code_cell, markdown_cell, sha256

STARTER = ROOT / "starter-kit"
PIN = "1fb75606d12e016463fbc63de704967c5b2bf9d5"
DEFAULT_OUTPUT = ROOT / "kaggle_submission/iteration2_pid_water"
POLICY_FILES = {
    name: STARTER / "smart_buildings/baselines" / name for name in ("pid.py", "pid_plus.py")
}
LICENSE_FILES = {name: STARTER / name for name in ("LICENSE", "NOTICE")}


def packed_literal(table):
    return repr({
        name: base64.b64encode(zlib.compress(path.read_bytes(), level=9)).decode("ascii")
        for name, path in table.items()
    })


def make_notebook():
    setup = f'''from pathlib import Path
import base64
import sys
import zlib

WORK_ROOT = Path("/kaggle/working/iteration2_pid_water")
DATA_ROOT = Path("/kaggle/input/competitions/neurips-2026-smart-buildings")
PACKAGE_ROOT = WORK_ROOT / "smart_buildings"
BASELINES = PACKAGE_ROOT / "baselines"
BASELINES.mkdir(parents=True, exist_ok=True)
for directory, official in (
    (PACKAGE_ROOT, DATA_ROOT / "smart_buildings"),
    (BASELINES, DATA_ROOT / "smart_buildings" / "baselines"),
):
    (directory / "__init__.py").write_text(
        f"__path__.append({{str(official)!r}})\\n", encoding="utf-8"
    )
EMBEDDED_SOURCES = {packed_literal(POLICY_FILES)}
EMBEDDED_LICENSES = {packed_literal(LICENSE_FILES)}
for directory, bundle in ((BASELINES, EMBEDDED_SOURCES), (WORK_ROOT, EMBEDDED_LICENSES)):
    for name, payload in bundle.items():
        (directory / name).write_bytes(zlib.decompress(base64.b64decode(payload)))
sys.path.insert(0, str(WORK_ROOT))
sys.path.append(str(DATA_ROOT))
'''
    policy = '''import numpy as np
from kaggle_evaluation import smart_buildings_inference_server
from smart_buildings.baselines.pid_plus import PIDWaterResetPolicy


class CompetitionPolicy(smart_buildings_inference_server.Policy):
    """Interface của cuộc thi, dùng PID Water chính thức."""

    def __init__(self, building_meta_data, action_spec):
        super().__init__(building_meta_data, action_spec)
        self._controller = PIDWaterResetPolicy(building_meta_data, action_spec)
        self._spec = action_spec

    def get_action(self, obs):
        action = self._controller.get_action(obs)
        if set(action) != {"continuous_action", "discrete_action"}:
            raise ValueError("PID Water trả sai nhóm action.")
        for key, values in action.items():
            array = np.asarray(values)
            spec = self._spec[key]
            if array.shape != tuple(spec.shape) or not np.isfinite(array).all():
                raise ValueError(f"Action sai shape hoặc chứa NaN/Inf: {key}")
            if np.any(array < spec.low) or np.any(array > spec.high):
                raise ValueError(f"Action vượt bounds: {key}")
        return action
'''
    server = '''smart_buildings_inference_server.SmartBuildingsInferenceServer(
    CompetitionPolicy
).run(competition_data_folder=DATA_ROOT.as_posix() + "/")
'''
    return {
        "cells": [
            markdown_cell(
                "# Smart Buildings 2026 — PID Water đối chứng\n\n"
                "Dùng PID Water từ starter kit chính thức tại commit " + PIN + ". "
                "Source PID, Apache-2.0 LICENSE và NOTICE được nhúng. "
                "Notebook dùng dataset cuộc thi và chạy khi tắt Internet."
            ), code_cell(setup), code_cell(policy), code_cell(server),
        ],
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4, "nbformat_minor": 4,
    }


def build(output):
    head = subprocess.check_output(["git", "-C", str(STARTER), "rev-parse", "HEAD"], text=True).strip()
    if head != PIN or subprocess.run(["git", "-C", str(STARTER), "diff", "--quiet", "HEAD"]).returncode != 0:
        raise RuntimeError("Starter kit không còn đúng source đã ghim.")
    output.mkdir(parents=True, exist_ok=True)
    notebook = output / "neurips_2026_smart_buildings_pid_water.ipynb"
    notebook.write_text(json.dumps(make_notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": 1, "policy_id": "pid_water", "starter_kit_commit": PIN,
        "notebook": notebook.name, "notebook_sha256": sha256(notebook),
        "embedded_sources": {key: sha256(path) for key, path in POLICY_FILES.items()},
        "embedded_licenses": {key: sha256(path) for key, path in LICENSE_FILES.items()},
    }
    (output / "pid_water_source_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Đã đóng gói PID Water: {notebook}")
    return notebook


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    build(parser.parse_args().output)
