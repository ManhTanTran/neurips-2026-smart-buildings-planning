"""Build a compact, integrity-checked result manifest for the submission."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "reports/submission/final_results.json"


def read_json(relative_path: str) -> dict[str, Any]:
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    policy = read_json("kaggle_submission/policy_source_manifest.json")
    notebook_check = read_json("reports/submission/notebook_validation.json")
    p6_manifest = read_json("experiments/model/dynamics-p6-v1/manifest.json")
    p6_status = read_json("experiments/model/dynamics-p6-v1/execution/status.json")
    p6_metrics = read_json("experiments/model/dynamics-p6-v1/validation_metrics.json")
    kaggle_result = read_json("reports/submission/kaggle_result.json")

    notebook_path = ROOT / "kaggle_submission" / str(policy["notebook"])
    notebook_hash = sha256(notebook_path)
    p6_manifest_hash = sha256(ROOT / "experiments/model/dynamics-p6-v1/manifest.json")
    if notebook_hash != policy["notebook_sha256"]:
        raise ValueError("Notebook SHA-256 không khớp policy manifest.")
    if notebook_hash != notebook_check["notebook_sha256"] or not notebook_check["all_passed"]:
        raise ValueError("Notebook validation chưa pass hoặc đang tham chiếu bản notebook khác.")
    if kaggle_result.get("matches_locked_p5_policy_sources") is not True:
        raise ValueError("Notebook do người dùng nộp chưa được xác nhận khớp source P5.")
    for name, source in policy["embedded_sources"].items():
        if kaggle_result["embedded_policy_source_sha256"].get(name) != source["sha256"]:
            raise ValueError(f"Notebook Kaggle có source policy khác P5 ở {name}.")
    if p6_status.get("status") != "complete" or p6_status.get("completed_episodes") != 30:
        raise ValueError("P6 chưa có đủ 30 episode đã xác thực.")
    if p6_manifest.get("completed_episode_count") != 30 or p6_metrics.get("acceptance_gate_pass") is not False:
        raise ValueError("P6 manifest/gate không khớp trạng thái hoàn tất dự kiến.")

    transition_metadata: list[dict[str, Any]] = []
    for scenario in p6_manifest["scenarios"]:
        building, weather = scenario["building"], scenario["weather"]
        sidecar = ROOT / "experiments/model/dynamics-p6-v1/transitions" / building / f"{weather}.json"
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
        data_path = sidecar.with_suffix(".npz")
        if meta.get("scenario") != f"{building}/{weather}" or meta.get("policy") != scenario["policy"]:
            raise ValueError(f"Transition provenance không khớp ở {building}/{weather}.")
        if meta.get("dataset_sha256") != sha256(data_path):
            raise ValueError(f"Transition checksum không khớp ở {building}/{weather}.")
        transition_metadata.append(meta)
    if len(transition_metadata) != p6_status["completed_episodes"]:
        raise ValueError("Số transition sidecar không khớp số episode hoàn tất.")

    zone_counts = [int(meta["zone_count"]) for meta in transition_metadata]
    ahu_counts = [int(meta["ahu_count"]) for meta in transition_metadata]
    continuous_lengths = [int(meta["continuous_action_shape"][1]) for meta in transition_metadata]
    discrete_lengths = [int(meta["discrete_action_shape"][1]) for meta in transition_metadata]
    buildings = sorted({str(meta["building"]) for meta in transition_metadata})
    weather_stations = sorted({str(meta["weather"]).rsplit("_", 1)[0] for meta in transition_metadata})
    zone_transition_targets = sum(
        int(meta["steps"]) * int(meta["zone_count"]) for meta in transition_metadata
    )

    results = {
        "schema_version": 1,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "project_status": "phases_1_to_8_implemented; user Kaggle submission succeeded",
        "phase_decisions": {
            "phase_6": "complete; held-out dynamics gate FAIL",
            "phase_7": "complete; STOP MPC and retain P5",
            "phase_8": "complete; local validation passed and user-reported Kaggle submission succeeded",
        },
        "selected_controller": {
            "run_id": policy["policy_run_id"],
            "trial_id": policy["selected_trial_id"],
            "score": policy["selected_score"],
            "metric": "mean(abs(total_reward / 8640)); lower is better",
            "public_scenarios": 30,
            "steps_per_scenario": 8640,
            "total_steps": 259200,
            "sum_of_per_scenario_evaluator_seconds": 21920.36,
            "p4_default_score": 0.0465341389,
            "pid_water_score": 0.05787,
            "selected_config_sha256": policy["selected_config_sha256"],
            "embedded_policy_sources": policy["embedded_sources"],
        },
        "m4_grouped_holdout": {
            "status": "PASS",
            "leave_building_out": {
                "scenario_pairs": 6,
                "p4_default": 0.05663933,
                "p5_selected": 0.05326507,
                "pid_water": 0.06986153,
            },
            "leave_weather_station_out": {
                "scenario_pairs": 12,
                "p4_default": 0.05655744,
                "p5_selected": 0.04844235,
                "pid_water": 0.06329480,
            },
            "report": "reports/controllers/hybrid-m4-grouped-holdout-v1.md",
        },
        "phase_6_dynamics": {
            "run_id": p6_metrics["run_id"],
            "collection_status": p6_status["status"],
            "completed_episodes": p6_status["completed_episodes"],
            "failed_episodes": p6_status["failed_episodes"],
            "steps_per_episode": p6_manifest["steps_per_scenario"],
            "total_transition_steps": p6_manifest["steps_per_scenario"] * p6_status["completed_episodes"],
            "total_zone_transition_targets": zone_transition_targets,
            "policy_mix": p6_manifest["policy_mix"],
            "coverage": {
                "building_groups": buildings,
                "weather_stations": weather_stations,
                "zone_count_min_max": [min(zone_counts), max(zone_counts)],
                "ahu_count_min_max": [min(ahu_counts), max(ahu_counts)],
                "continuous_action_length_min_max": [min(continuous_lengths), max(continuous_lengths)],
                "discrete_action_length_min_max": [min(discrete_lengths), max(discrete_lengths)],
                "transition_file_checksums_validated": len(transition_metadata),
            },
            "acceptance_gate_pass": p6_metrics["acceptance_gate_pass"],
            "p7_mpc_decision": p6_metrics["p7_mpc_decision"],
            "training_wall_seconds": p6_metrics["training_wall_seconds"],
            "fold_metrics": p6_metrics["fold_metrics"],
            "dataset_manifest_sha256": p6_metrics["dataset_manifest_sha256"],
            "protocol_sha256": p6_metrics["protocol_sha256"],
            "trainer_sha256": p6_metrics["trainer_sha256"],
            "collection_manifest_sha256": p6_manifest_hash,
            "report": "reports/model/dynamics_validation.md",
        },
        "submission_notebook": {
            "path": "kaggle_submission/" + str(policy["notebook"]),
            "sha256": notebook_hash,
            "local_validation_passed": notebook_check["all_passed"],
            "compiled_code_cells": notebook_check["code_cells_compiled"],
            "scenarios_checked": notebook_check["scenario_count"],
            "kaggle_uploaded": True,
            "kaggle_submission_attempted": True,
            "submitted_by_user": True,
            "kaggle_submission": {
                "title": kaggle_result["submission_title"],
                "status": kaggle_result["submission_status"],
                "score_shown": kaggle_result["score_shown"],
                "notebook_file_sha256": kaggle_result["submitted_notebook_sha256"],
                "matches_locked_p5_policy_sources": kaggle_result["matches_locked_p5_policy_sources"],
                "evidence_source": kaggle_result["evidence_source"],
            },
        },
        "limitations": [
            "P6 free-rollout replays observed future actions and exogenous context; it is not a closed-loop policy evaluation.",
            "The Kaggle score is recorded from the user's successful-submission screenshot; Kaggle API logs and per-scenario hidden-evaluation results were not available for independent verification.",
            "Local P5 evaluator time is a sum of per-scenario measurements and does not guarantee Kaggle runtime on different hardware.",
        ],
        "reports": {
            "submission": "reports/submission/final.md",
            "interface": "reports/submission/interface.md",
            "generalization": "reports/generalization.md",
        },
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Đã tạo final results manifest: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
