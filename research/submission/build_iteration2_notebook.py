"""Đóng gói controller D5 đã khóa thành notebook tự chứa."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from build_notebook import ROOT, code_cell, markdown_cell, sha256
from build_pid_water_comparator import LICENSE_FILES, PIN, STARTER, packed_literal

CONTROLLERS = ROOT / "research/controllers"
RL = ROOT / "research/rl"
DEFAULT_OUTPUT = ROOT / "kaggle_submission/iteration2_final"
NOTEBOOK_NAME = "neurips_2026_smart_buildings_iteration2.ipynb"
CONTROLLER_MODULES = (
    "iteration2_policy_factory", "structural_policy_recipe", "reference_zone_pi", "zone_pi_offhours",
    "adaptive_damper_hybrid", "adaptive_damper_pid", "bounded_trend_hybrid", "bounded_trend_pid",
    "mixed_demand_hybrid", "mixed_demand_pid", "offhours_setback_hybrid", "offhours_setback_pid",
    "schedule_precondition_hybrid", "schedule_precondition_pid", "tail_aware_ahu",
    "zone_demand_hybrid", "zone_demand_pid", "reset_hvac_actions", "reset_hvac_pid",
)


def source_bundle(definition):
    sources = {f"{name}.py": CONTROLLERS / f"{name}.py" for name in CONTROLLER_MODULES}
    sources.update({
        f"smart_buildings/baselines/{name}": STARTER / "smart_buildings/baselines" / name
        for name in ("pid.py", "pid_plus.py", "hybrid_policy.py", "policy_features.py")
    })
    if definition["family"] == "residual":
        sources.update({name: RL / name for name in ("residual_env.py", "residual_policy.py")})
        checkpoint = Path(definition["weights"])
        if sha256(checkpoint) != definition["weight_sha256"]:
            raise ValueError("Checkpoint residual không khớp bản được chấm ở D5.")
        sources["checkpoint.npz"] = checkpoint
    return sources


def make_notebook(definition, sources):
    recipe = dict(definition)
    if recipe["family"] == "residual":
        recipe["weights"] = "checkpoint.npz"
    encoded_recipe = json.dumps(recipe, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    recipe_hash = hashlib.sha256(encoded_recipe.encode("utf-8")).hexdigest()
    checksums = {name: sha256(path) for name, path in {**sources, **LICENSE_FILES}.items()}
    setup = f'''from pathlib import Path
import base64
import hashlib
import json
import sys
import zlib

WORK_ROOT = Path("/kaggle/working/iteration2_final")
DATA_ROOT = Path("/kaggle/input/competitions/neurips-2026-smart-buildings")
EMBEDDED = {packed_literal({**sources, **LICENSE_FILES})}
CHECKSUMS = {checksums!r}
RECIPE_JSON = {encoded_recipe!r}
RECIPE_SHA256 = {recipe_hash!r}
for name, encoded in EMBEDDED.items():
    payload = zlib.decompress(base64.b64decode(encoded))
    if hashlib.sha256(payload).hexdigest() != CHECKSUMS[name]:
        raise ValueError(f"Tệp nhúng không khớp SHA-256: {{name}}")
    target = WORK_ROOT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
if hashlib.sha256(RECIPE_JSON.encode("utf-8")).hexdigest() != RECIPE_SHA256:
    raise ValueError("Recipe nhúng không khớp SHA-256.")
RECIPE = json.loads(RECIPE_JSON)
if RECIPE["family"] == "residual":
    RECIPE["weights"] = str(WORK_ROOT / RECIPE["weights"])
for package in ("smart_buildings", "smart_buildings/baselines"):
    root = WORK_ROOT / package
    (root / "__init__.py").write_text(
        f"__path__.append({{str(DATA_ROOT / package)!r}})\\n", encoding="utf-8"
    )
sys.path.insert(0, str(WORK_ROOT))
sys.path.append(str(DATA_ROOT))
'''
    policy = '''from kaggle_evaluation import smart_buildings_inference_server
from iteration2_policy_factory import checked_action, policy_type

Controller = policy_type("iteration2_selected", RECIPE)


class CompetitionPolicy(smart_buildings_inference_server.Policy):
    def __init__(self, building_meta_data, action_spec):
        super().__init__(building_meta_data, action_spec)
        self._controller = Controller(building_meta_data, action_spec)
        self._action_spec = action_spec

    def get_action(self, observation):
        return checked_action(self._controller.get_action(observation), self._action_spec)
'''
    serve = '''smart_buildings_inference_server.SmartBuildingsInferenceServer(
    CompetitionPolicy
).run(competition_data_folder=DATA_ROOT.as_posix() + "/")
'''
    notebook = {
        "cells": [markdown_cell(
            "# Smart Buildings 2026 — Research Iteration 2\n\n"
            "Controller đã chọn sau kiểm định D5. Mã nguồn, recipe, LICENSE và NOTICE được nhúng. "
            "Notebook chạy với dữ liệu cuộc thi và không tải tệp từ Internet."
        ), code_cell(setup), code_cell(policy), code_cell(serve)],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python", "version": "3.12"}},
        "nbformat": 4, "nbformat_minor": 4,
    }
    return notebook, recipe_hash, checksums


def selected_sources(decision_path):
    sys.path.insert(0, str(CONTROLLERS))
    from evaluate_iteration2 import FULL_STEPS, check_runtime, read_json
    from evaluate_structural_iteration2 import scenario_inventory
    from run_iteration2_final import gate_d5
    from summarize_iteration2_baselines import load_run

    check_runtime()
    decision = read_json(decision_path)
    folder = Path(decision["evidence"]["run_directory"])
    manifest_path, results_path = folder / "manifest.json", folder / "results.json"
    lock_path = folder.parent / "finalist_lock.json"
    if (decision["task"] != "R8.2" or sha256(manifest_path) != decision["evidence"]["manifest_sha256"]
            or sha256(results_path) != decision["evidence"]["results_sha256"]
            or sha256(lock_path) != decision["locked_selection_sha256"]):
        raise ValueError("Quyết định D5 không khớp artifact đã khóa.")
    lock = read_json(lock_path)
    pairs, _, _ = scenario_inventory("D5", "scored", None)
    manifest, episodes = load_run(folder, pairs, set(lock["policies"]))
    if (manifest["task"] != "R8.2" or manifest["group"] != "D5" or manifest["policies"] != lock["policies"]
            or len(episodes) != decision["episode_count"]
            or manifest["study"]["provenance"]["finalist_lock_sha256"] != sha256(lock_path)):
        raise ValueError("Thiếu lượt chấm D5 hoặc recipe không khớp manifest.")
    import yaml
    from evaluate_iteration2 import SPLIT
    protocol = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))["protocol"]
    scores = {name: {pair: abs(episodes[name, pair]["total_reward"] / FULL_STEPS) for pair in pairs}
              for name in lock["policies"]}
    gate = gate_d5(scores, protocol)
    if any(gate[key] != decision[key] for key in gate):
        raise ValueError("Kết luận D5 không tái lập được từ điểm theo cặp.")
    definition = decision["selected_definition"]
    if definition != manifest["policies"][gate["selected_policy"]]:
        raise ValueError("Recipe notebook khác recipe đã chấm.")
    sources = source_bundle(definition)
    expected = {Path(name).resolve(): value for name, value in manifest["source_sha256"].items()}
    for name, path in sources.items():
        if sha256(path) != expected.get(path.resolve()):
            raise ValueError(f"Source notebook khác source đã chấm: {name}.")
    return decision, definition, sources


def build(decision_path, output):
    decision, definition, sources = selected_sources(decision_path)
    notebook, recipe_hash, checksums = make_notebook(definition, sources)
    output.mkdir(parents=True, exist_ok=True)
    path = output / NOTEBOOK_NAME
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": 1, "task": "R8.3", "starter_kit_commit": PIN,
        "notebook": path.name, "notebook_sha256": sha256(path), "decision_sha256": sha256(decision_path),
        "scored_manifest_sha256": decision["evidence"]["manifest_sha256"], "recipe_sha256": recipe_hash,
        "embedded_sha256": checksums,
    }
    (output / "source_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Đã đóng gói notebook R8.3: {path}")
    return path


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build(args.decision, args.output)
