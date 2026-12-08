"""Validate the packaged notebook policy against local simulator interfaces."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
import types
import zlib
from pathlib import Path
from typing import Any

import numpy as np

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
NOTEBOOK_PATH = ROOT / "kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb"
REPORT_PATH = ROOT / "reports/submission/notebook_validation.json"
SCENARIO_ROOT = STARTER / "smart_buildings/training_scenarios"
BUILDING_RE = re.compile(r"building_train_\d+$")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def source_text(cell: dict[str, Any]) -> str:
    return "".join(cell.get("source", []))


def embedded_sources_from_cell(cell_source: str) -> dict[str, str]:
    tree = ast.parse(cell_source)
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "EMBEDDED_SOURCES"
            for target in statement.targets
        ):
            packed = ast.literal_eval(statement.value)
            return {
                filename: zlib.decompress(__import__("base64").b64decode(encoded)).decode(
                    "utf-8"
                )
                for filename, encoded in packed.items()
            }
    raise ValueError("Notebook không chứa EMBEDDED_SOURCES.")


def select_scenarios() -> list[tuple[str, str]]:
    buildings = sorted(
        path.name
        for path in SCENARIO_ROOT.iterdir()
        if path.is_dir() and BUILDING_RE.fullmatch(path.name)
    )
    if not buildings:
        raise FileNotFoundError(f"Không có building scenario trong {SCENARIO_ROOT}")
    selected: list[tuple[str, str]] = []
    for building in buildings:
        candidates = sorted(path.name for path in (SCENARIO_ROOT / building).iterdir() if path.is_dir())
        weather = next((name for name in candidates if name.startswith("atlanta_")), candidates[0])
        selected.append((building, weather))
    for extreme in ("fairbanks_1", "phoenix_5"):
        candidate = (buildings[0], extreme)
        if (SCENARIO_ROOT / candidate[0] / candidate[1] / "config.gin").is_file():
            selected.append(candidate)
    return list(dict.fromkeys(selected))


def install_inference_server_stub() -> None:
    class Policy:
        def __init__(self, building_meta_data: Any, action_spec: Any):
            self.building_meta_data = building_meta_data
            self.action_spec = action_spec

    server = types.ModuleType("kaggle_evaluation.smart_buildings_inference_server")
    server.Policy = Policy
    kaggle_evaluation = types.ModuleType("kaggle_evaluation")
    kaggle_evaluation.smart_buildings_inference_server = server
    sys.modules["kaggle_evaluation"] = kaggle_evaluation
    sys.modules["kaggle_evaluation.smart_buildings_inference_server"] = server


def main() -> None:
    notebook = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    cell_sources = [source_text(cell) for cell in code_cells]
    for index, source in enumerate(cell_sources, start=1):
        compile(source, f"notebook-cell-{index}", "exec")

    embedded = embedded_sources_from_cell(cell_sources[0])
    if set(embedded) != {"policy_features.py", "hybrid_policy.py"}:
        raise ValueError(f"Source nhúng không đúng: {sorted(embedded)}")
    source_hashes = {name: sha256_bytes(text.encode("utf-8")) for name, text in embedded.items()}
    install_inference_server_stub()

    results: list[dict[str, Any]] = []
    old_cwd = Path.cwd()
    os.chdir(STARTER)
    try:
        with tempfile.TemporaryDirectory(prefix="smart-buildings-policy-") as temp_name:
            temp_root = Path(temp_name).resolve().as_posix()
            starter_root = STARTER.resolve().as_posix()
            starter_package = (STARTER / "smart_buildings").resolve().as_posix()
            starter_baselines = (
                STARTER / "smart_buildings/baselines"
            ).resolve().as_posix()
            setup_source = cell_sources[0]
            setup_source = setup_source.replace(
                'Path("/kaggle/working")', f"Path({temp_root!r})"
            )
            setup_source = setup_source.replace(
                'Path("/kaggle/input/competitions/neurips-2026-smart-buildings")',
                f"Path({starter_root!r})",
            )
            setup_source = setup_source.replace(
                "'/kaggle/input/competitions/neurips-2026-smart-buildings/smart_buildings/baselines'",
                repr(starter_baselines),
            ).replace(
                "'/kaggle/input/competitions/neurips-2026-smart-buildings/smart_buildings'",
                repr(starter_package),
            )
            exec(compile(setup_source, "notebook-setup-cell-local", "exec"), {})
            if str(STARTER) not in sys.path:
                sys.path.insert(1, str(STARTER))
            namespace: dict[str, Any] = {}
            exec(compile(cell_sources[1], "notebook-policy-cell", "exec"), namespace)

            from smart_buildings import evaluate
            from smart_buildings.smart_control.utils.scenario_generator import SimulationTracker

            for building, weather in select_scenarios():
                scenario_dir = SCENARIO_ROOT / building / weather
                env = evaluate.load_hybrid_environment(scenario_dir / "config.gin")
                env.metrics_path = None
                env._occupancy_normalization_constant = 125.0
                metadata = evaluate.create_building_meta_data(env, scenario_dir)
                action_spec = env.action_spec()
                policy = namespace["CompetitionPolicy"](metadata, action_spec)
                tracker = SimulationTracker(env, vmin=280, vmax=310, capture_snapshots=False)
                tracker.reset()
                action = policy.get_action(np.asarray(tracker.last_obs, dtype=np.float32))
                validated = evaluate.validate_action(action, action_spec)
                results.append(
                    {
                        "scenario": f"{building}/{weather}",
                        "zone_count": len(metadata["zone_temp_indices"]),
                        "ahu_count": len(metadata["ahu_zone_assignments"]),
                        "continuous_shape": list(validated["continuous_action"].shape),
                        "discrete_shape": list(validated["discrete_action"].shape),
                        "continuous_min": float(np.min(validated["continuous_action"])),
                        "continuous_max": float(np.max(validated["continuous_action"])),
                        "discrete_min": int(np.min(validated["discrete_action"])),
                        "discrete_max": int(np.max(validated["discrete_action"])),
                        "first_action_valid": True,
                    }
                )
                print(
                    f"Đạt {building}/{weather}: {results[-1]['zone_count']} zone, "
                    f"{results[-1]['ahu_count']} AHU; action đúng shape và bounds.",
                    flush=True,
                )
                del tracker, env, policy
    finally:
        os.chdir(old_cwd)

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": 1,
        "validated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "notebook": str(NOTEBOOK_PATH.relative_to(ROOT)),
        "notebook_sha256": sha256_bytes(NOTEBOOK_PATH.read_bytes()),
        "code_cells_compiled": len(code_cells),
        "inference_server": "local Policy stub for constructor contract; action_spec and official simulator used",
        "embedded_source_sha256": source_hashes,
        "scenario_count": len(results),
        "results": results,
        "all_passed": len(results) > 0 and all(row["first_action_valid"] for row in results),
        "limitations": [
            "Kaggle inference server package and its hidden evaluation scenarios are not present locally; the notebook's public server call is validated by source/contract inspection, while policy construction and actions are exercised with the official local simulator.",
            "This is one-step interface validation per scenario, not a full rollout; full 8,640-step validation is the locked P5 official local scorer run reported separately.",
        ],
    }
    REPORT_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if not report["all_passed"]:
        raise RuntimeError("Notebook policy validation failed.")
    print(f"Hoàn tất kiểm tra notebook, {len(results)} scenario; lưu {REPORT_PATH.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
