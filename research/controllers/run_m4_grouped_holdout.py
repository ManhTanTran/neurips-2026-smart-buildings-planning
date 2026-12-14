"""Chạy matched P4/P5/reference evaluation trên grouped holdout đã đóng băng."""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
CONFIG_PATH = ROOT / "configs/m4-grouped-holdout-v1.yaml"
P4_MANIFEST_PATH = ROOT / "experiments/controllers/hybrid-p4-v1/manifest.json"
P5_SELECTED_PATH = ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml"
P5_TRANSFER_PATH = ROOT / "experiments/tuning/hybrid-p5-v1/transfer/result.json"
TRAINING_SET_PATH = STARTER / "smart_buildings/training_set.yaml"
RUN_ROOT = ROOT / "experiments/controllers/hybrid-m4-grouped-holdout-v1"
BUILDINGS_ROOT = RUN_ROOT / "buildings"
SCENARIOS_ROOT = RUN_ROOT / "scenarios"
WRAPPER = ROOT / "research/baselines/evaluate_hybrid.py"
RUN_HYBRID = ROOT / "research/controllers/run_hybrid.py"
EVENT_LOCK = threading.Lock()

sys.path.insert(0, str(ROOT / "research/controllers"))
from run_hybrid import validate_episode  # noqa: E402


def configure_utf8_console() -> None:
    """Giữ print tiếng Việt đọc được trên console Windows mặc định."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def append_event(payload: dict[str, Any]) -> None:
    path = RUN_ROOT / "execution/events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"time": utc_now(), **payload}, ensure_ascii=False) + "\n"
    with EVENT_LOCK, path.open("a", encoding="utf-8") as stream:
        stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())


def load_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    protocol = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    p4 = json.loads(P4_MANIFEST_PATH.read_text(encoding="utf-8"))
    p5 = yaml.safe_load(P5_SELECTED_PATH.read_text(encoding="utf-8"))
    if not isinstance(protocol, dict) or protocol.get("schema_version") != 1:
        raise ValueError("M4 config phải là YAML schema_version=1.")
    if protocol.get("run_id") != "hybrid-m4-grouped-holdout-v1":
        raise ValueError("run_id trong config M4 không đúng.")
    expected_hashes = protocol["provenance"]
    for key, path in (
        ("training_set_sha256", TRAINING_SET_PATH),
        ("p4_manifest_sha256", P4_MANIFEST_PATH),
        ("p5_selected_config_sha256", P5_SELECTED_PATH),
    ):
        if sha256_file(path) != expected_hashes[key]:
            raise RuntimeError(f"Hash đầu vào không khớp config đã freeze: {path}.")
    starter_commit = subprocess.check_output(
        ["git", "-C", str(STARTER), "rev-parse", "HEAD"], text=True
    ).strip()
    if starter_commit != expected_hashes["starter_kit_commit"]:
        raise RuntimeError(f"Starter kit commit đã đổi: {starter_commit}.")
    for relative, expected in p4["provenance"]["source_sha256"].items():
        source = STARTER / relative
        if not source.is_file() or sha256_file(source) != expected:
            raise RuntimeError(f"P4 source không khớp frozen manifest: {relative}.")

    training = yaml.safe_load(TRAINING_SET_PATH.read_text(encoding="utf-8"))
    public_pairs = {
        f"{row['building']}/{row['weather']}" for row in training["scenarios"]
    }
    public_buildings = sorted({row.split("/", 1)[0] for row in public_pairs})
    public_stations = {row.split("/", 1)[1].rsplit("_", 1)[0] for row in public_pairs}
    weather_used = {row.split("/", 1)[1] for row in public_pairs}

    building_cfg = protocol["cohorts"]["leave_building_group_out"]
    weather_cfg = protocol["cohorts"]["leave_weather_station_group_out"]
    selected_buildings = [f"building_{seed:04d}" for seed in building_cfg["building_seeds"]]
    building_pairs = [
        f"{building}/{weather}"
        for building in selected_buildings
        for weather in building_cfg["weather_strips"]
    ]
    weather_pairs = [
        f"{building}/{weather}"
        for building in weather_cfg["buildings"]
        for weather in weather_cfg["weather_strips"]
    ]
    expected_pairs = building_cfg["expected_pairs"] + weather_cfg["expected_pairs"]
    all_pairs = building_pairs + weather_pairs
    prior = protocol["prior_exposure"]["excluded_scenario"]
    transfer = json.loads(P5_TRANSFER_PATH.read_text(encoding="utf-8"))

    if len(all_pairs) != expected_pairs or len(set(all_pairs)) != len(all_pairs):
        raise ValueError("Cohort M4 có số lượng sai hoặc scenario bị trùng.")
    if set(all_pairs) & public_pairs or prior in all_pairs:
        raise ValueError("Holdout M4 chứa cặp public hoặc transfer đã xem trước.")
    if set(building_cfg["weather_strips"]) & weather_used:
        raise ValueError("Building holdout phải dùng weather strips chưa có trong train.")
    if set(weather_cfg["buildings"]) != set(public_buildings):
        raise ValueError("Weather cohort phải phủ đủ sáu building public đã freeze.")
    if any(name.rsplit("_", 1)[0] in public_stations for name in weather_cfg["weather_strips"]):
        raise ValueError("Weather holdout phải dùng station chưa có trong training_set.")
    if transfer.get("scenario") != prior or transfer.get("used_for_tuning") is not False:
        raise ValueError("Prior transfer phải khớp config và không tham gia tuning.")
    if p4["policy"]["key"] != "hybrid" or p5["selected_trial_id"] != "trial-01-reheat_mode-binary":
        raise ValueError("P4/P5 identity không khớp run đã đóng băng.")
    if p5["selection"]["grouped_folds_role"] != "diagnostics_after_selection; not an untouched holdout":
        raise ValueError("P5 split caveat phải được giữ rõ.")

    return protocol, p4, p5


def scenario_inventory(protocol: dict[str, Any]) -> list[dict[str, str]]:
    building = protocol["cohorts"]["leave_building_group_out"]
    weather = protocol["cohorts"]["leave_weather_station_group_out"]
    pairs = [
        {"cohort": "leave_building_group_out", "scenario": f"building_{seed:04d}/{strip}"}
        for seed in building["building_seeds"]
        for strip in building["weather_strips"]
    ]
    pairs += [
        {"cohort": "leave_weather_station_group_out", "scenario": f"{b}/{w}"}
        for b in weather["buildings"]
        for w in weather["weather_strips"]
    ]
    return pairs


def input_source_paths(protocol: dict[str, Any]) -> list[Path]:
    relative = [
        "research/controllers/run_m4_grouped_holdout.py",
        "research/controllers/run_hybrid.py",
        "research/baselines/evaluate_hybrid.py",
        "starter-kit/smart_buildings/evaluate.py",
        "starter-kit/smart_buildings/run_floor_generator.py",
        "starter-kit/smart_buildings/run_scenario_generator.py",
        "starter-kit/smart_buildings/smart_control/utils/scenario_generator.py",
        "starter-kit/smart_buildings/baselines/hybrid_policy.py",
        "starter-kit/smart_buildings/baselines/pid.py",
        "starter-kit/smart_buildings/baselines/pid_plus.py",
        "starter-kit/smart_buildings/training_set.yaml",
        "starter-kit/smart_buildings/weather/csv/fairbanks.csv",
        "starter-kit/smart_buildings/weather/csv/phoenix.csv",
        "starter-kit/smart_buildings/weather/csv/minneapolis.csv",
        "configs/m4-grouped-holdout-v1.yaml",
        "configs/controllers/hybrid-p5-v1-selected.yaml",
        "experiments/controllers/hybrid-p4-v1/manifest.json",
    ]
    weather_files = {
        f"starter-kit/smart_buildings/weather/{weather}.yaml"
        for cohort in protocol["cohorts"].values()
        for weather in cohort["weather_strips"]
    }
    return [ROOT / path for path in sorted(set(relative) | weather_files)]


def run_logged(command: list[str], cwd: Path, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1"}
    with log_path.open("w", encoding="utf-8", newline="\n") as log:
        log.write("LỆNH: " + subprocess.list2cmdline(command) + "\n")
        log.write("BẮT ĐẦU UTC: " + utc_now() + "\n\n")
        log.flush()
        process = subprocess.run(
            command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, check=False
        )
        log.write(f"\nMÃ THOÁT: {process.returncode}\nKẾT THÚC UTC: {utc_now()}\n")
    if process.returncode:
        raise RuntimeError(f"Lệnh không thành công; xem log {log_path}.")


def normalize_generated_paths(config_path: Path) -> int:
    contents = config_path.read_text(encoding="utf-8")
    count = contents.count("\\")
    if count:
        config_path.write_text(contents.replace("\\", "/"), encoding="utf-8", newline="\n")
    return count


def prepare() -> dict[str, Any]:
    protocol, p4, p5 = load_inputs()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    BUILDINGS_ROOT.mkdir(parents=True, exist_ok=True)
    SCENARIOS_ROOT.mkdir(parents=True, exist_ok=True)
    seeds = protocol["cohorts"]["leave_building_group_out"]["building_seeds"]
    building_paths = [BUILDINGS_ROOT / f"building_{seed:04d}.yaml" for seed in seeds]
    if not all(path.is_file() for path in building_paths):
        command = [
            sys.executable,
            "-m",
            "smart_buildings.run_floor_generator",
            "--seeds",
            *[str(seed) for seed in seeds],
            "--no-pdf",
            "--output-dir",
            str(BUILDINGS_ROOT.resolve()),
        ]
        run_logged(command, STARTER, RUN_ROOT / "execution/buildings_generation.log")
    missing_buildings = [str(path) for path in building_paths if not path.is_file()]
    if missing_buildings:
        raise RuntimeError(
            "Generator không tạo đủ building YAML; xem log và thay seed trước rollout: "
            + ", ".join(missing_buildings)
        )

    building_cohort = protocol["cohorts"]["leave_building_group_out"]
    weather_cohort = protocol["cohorts"]["leave_weather_station_group_out"]
    generation_calls = [
        (
            [str(path.resolve()) for path in building_paths],
            list(building_cohort["weather_strips"]),
            "building_holdout_generation.log",
        ),
        (
            list(weather_cohort["buildings"]),
            list(weather_cohort["weather_strips"]),
            "weather_holdout_generation.log",
        ),
    ]
    for buildings, weathers, logfile in generation_calls:
        command = [
            sys.executable,
            "-m",
            "smart_buildings.run_scenario_generator",
            "--buildings",
            *buildings,
            "--weathers",
            *weathers,
            "--output-dir",
            str(SCENARIOS_ROOT.resolve()),
        ]
        run_logged(command, STARTER, RUN_ROOT / "execution" / logfile)

    inventory = scenario_inventory(protocol)
    normalized_count = 0
    scenario_hashes: dict[str, str] = {}
    for row in inventory:
        building, weather = row["scenario"].split("/", 1)
        scenario_dir = SCENARIOS_ROOT / building / weather
        for required in ("config.gin", "floor_plan.npy", "zone_map.npy"):
            if not (scenario_dir / required).is_file():
                raise RuntimeError(f"Scenario M4 thiếu {required}: {scenario_dir}.")
        normalized_count += normalize_generated_paths(scenario_dir / "config.gin")
        scenario_hashes[row["scenario"]] = sha256_file(scenario_dir / "config.gin")

    source_hashes = {
        str(path.relative_to(ROOT)): sha256_file(path) for path in input_source_paths(protocol)
    }
    building_hashes = {
        path.name: sha256_file(path) for path in building_paths
    }
    p4_config = p4["policy"]["config"]
    p5_config = p5["controller"]
    payload = {
        "schema_version": 1,
        "run_id": protocol["run_id"],
        "status": "prepared",
        "prepared_at_utc": utc_now(),
        "protocol_sha256": sha256_file(CONFIG_PATH),
        "starter_kit_commit": protocol["provenance"]["starter_kit_commit"],
        "starter_kit_working_tree_porcelain": subprocess.check_output(
            ["git", "-C", str(STARTER), "status", "--porcelain"], text=True
        ).strip(),
        "p4_config": p4_config,
        "p5_selected_trial_id": p5["selected_trial_id"],
        "p5_config": p5_config,
        "policies": protocol["policies"],
        "scenario_inventory": inventory,
        "scenario_config_sha256": scenario_hashes,
        "generated_building_sha256": building_hashes,
        "source_sha256": source_hashes,
        "generated_gin_path_replacements": normalized_count,
        "steps_per_episode": protocol["simulation"]["steps_per_episode"],
    }
    atomic_json(RUN_ROOT / "manifest.json", payload)
    append_event({"event": "holdout_prepared", "scenario_count": len(inventory)})
    print(f"Đã chuẩn bị {len(inventory)} cặp holdout; đường dẫn Gin đã chuẩn hóa {normalized_count} lần.")
    return payload


def validate_frozen_inputs(manifest: dict[str, Any]) -> None:
    protocol, _, _ = load_inputs()
    if sha256_file(CONFIG_PATH) != manifest["protocol_sha256"]:
        raise RuntimeError("Protocol đã đổi sau khi prepare; không chạy holdout.")
    for relative, expected in manifest["source_sha256"].items():
        path = ROOT / relative
        if not path.is_file() or sha256_file(path) != expected:
            raise RuntimeError(f"Source đã đổi sau khi freeze: {relative}.")
    for scenario, expected in manifest["scenario_config_sha256"].items():
        building, weather = scenario.split("/", 1)
        path = SCENARIOS_ROOT / building / weather / "config.gin"
        if not path.is_file() or sha256_file(path) != expected:
            raise RuntimeError(f"Scenario config đã đổi sau khi freeze: {scenario}.")
    if len(manifest["scenario_inventory"]) != sum(
        row["expected_pairs"] for row in protocol["cohorts"].values()
    ):
        raise RuntimeError("Scenario inventory trong manifest không đủ.")


def policy_config_hash(policy: dict[str, Any], config: dict[str, Any] | None, sources: dict[str, str]) -> str:
    payload = {"policy": policy["policy_id"], "config": config, "sources": sources}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def execute_episode(
    manifest: dict[str, Any], policy: dict[str, Any], scenario: str, config: dict[str, Any] | None
) -> dict[str, Any]:
    building, weather = scenario.split("/", 1)
    policy_id = policy["policy_id"]
    key = (policy_id, scenario.replace("/", "__"))
    run_dir = RUN_ROOT / "runs" / key[0] / key[1]
    status_path = run_dir / "status.json"
    steps = int(manifest["steps_per_episode"])
    config_hash = policy_config_hash(policy, config, manifest["source_sha256"])
    if status_path.is_file():
        existing = json.loads(status_path.read_text(encoding="utf-8"))
        if existing.get("status") == "validated" and existing.get("config_sha256") == config_hash:
            return existing

    attempts_root = run_dir / "attempts"
    expected_policy_name = policy["policy_key"]
    if attempts_root.is_dir():
        for attempt in sorted(attempts_root.iterdir(), reverse=True):
            output = attempt / "results" / building / weather / expected_policy_name
            summary, errors = validate_episode(output, expected_policy_name, steps)
            if summary is not None and not errors:
                recovered = {
                    "status": "validated",
                    "policy_id": policy_id,
                    "scenario": scenario,
                    "cohort": next(
                        row["cohort"]
                        for row in manifest["scenario_inventory"]
                        if row["scenario"] == scenario
                    ),
                    "steps": steps,
                    "total_reward": float(summary["total_reward"]),
                    "score": abs(float(summary["total_reward"]) / steps),
                    "config_sha256": config_hash,
                    "output_dir": str(output.relative_to(ROOT)),
                    "recovered": True,
                }
                atomic_json(status_path, recovered)
                return recovered

    attempt = attempts_root / (dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
    results_dir = attempt / "results"
    log_path = attempt / "evaluator.log"
    results_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(WRAPPER),
        "--policies",
        policy["policy_key"],
        "--scenarios-dir",
        str(SCENARIOS_ROOT.resolve()),
        "--results-dir",
        str(results_dir.resolve()),
        "--buildings",
        building,
        "--weathers",
        weather,
        "--steps",
        str(steps),
    ]
    env = {**os.environ, "PYTHONUTF8": "1"}
    env.pop("SMART_BUILDINGS_HYBRID_CONFIG", None)
    if config is not None:
        env["SMART_BUILDINGS_HYBRID_CONFIG"] = json.dumps(
            config, ensure_ascii=False, sort_keys=True
        )
    print(f"Bắt đầu {policy_id} / {scenario} ({steps} bước).", flush=True)
    append_event({
        "event": "episode_started",
        "policy_id": policy_id,
        "scenario": scenario,
        "command": subprocess.list2cmdline(command),
    })
    started = time.perf_counter()
    with log_path.open("w", encoding="utf-8", newline="\n") as log:
        log.write("LỆNH: " + subprocess.list2cmdline(command) + "\n")
        log.write("BẮT ĐẦU UTC: " + utc_now() + "\n\n")
        log.flush()
        process = subprocess.run(
            command,
            cwd=STARTER,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
        wall_seconds = round(time.perf_counter() - started, 3)
        log.write(f"\nMÃ THOÁT: {process.returncode}\nKẾT THÚC UTC: {utc_now()}\n")

    output = results_dir / building / weather / expected_policy_name
    summary, errors = validate_episode(output, expected_policy_name, steps)
    status = {
        "status": "validated" if process.returncode == 0 and summary is not None and not errors else "failed",
        "policy_id": policy_id,
        "scenario": scenario,
        "cohort": next(
            row["cohort"]
            for row in manifest["scenario_inventory"]
            if row["scenario"] == scenario
        ),
        "steps": steps,
        "config_sha256": config_hash,
        "exit_code": process.returncode,
        "wall_seconds": wall_seconds,
        "errors": errors,
        "log": str(log_path.relative_to(ROOT)),
    }
    if summary is not None:
        status["total_reward"] = float(summary["total_reward"])
        if math.isfinite(status["total_reward"]):
            status["score"] = abs(status["total_reward"] / steps)
        status["output_dir"] = str(output.relative_to(ROOT))
    atomic_json(status_path, status)
    append_event({"event": "episode_" + status["status"], **status})
    if status["status"] != "validated":
        print(f"Episode lỗi {policy_id} / {scenario}; xem {log_path}.", flush=True)
    else:
        print(
            f"Hoàn tất {policy_id} / {scenario}: score={status['score']:.5f}, "
            f"{wall_seconds / 60:.1f} phút.",
            flush=True,
        )
    return status


def summarize(manifest: dict[str, Any], statuses: list[dict[str, Any]]) -> dict[str, Any]:
    protocol, _, _ = load_inputs()
    expected_count = len(manifest["scenario_inventory"]) * len(manifest["policies"])
    if len(statuses) != expected_count or any(row["status"] != "validated" for row in statuses):
        raise RuntimeError("Không thể tổng hợp: thiếu episode hoặc có status lỗi.")
    result_by_key = {(row["policy_id"], row["scenario"]): row for row in statuses}
    cohort_results: dict[str, Any] = {}
    for cohort_name in protocol["cohorts"]:
        scenario_keys = [
            row["scenario"] for row in manifest["scenario_inventory"] if row["cohort"] == cohort_name
        ]
        policy_scores = {}
        for policy in manifest["policies"]:
            policy_id = policy["policy_id"]
            values = [result_by_key[(policy_id, scenario)]["score"] for scenario in scenario_keys]
            policy_scores[policy_id] = sum(values) / len(values)
        cohort_results[cohort_name] = {
            "scenario_count": len(scenario_keys),
            "scores": policy_scores,
            "per_building": {
                policy["policy_id"]: {
                    building: sum(
                        result_by_key[(policy["policy_id"], scenario)]["score"]
                        for scenario in scenario_keys
                        if scenario.split("/", 1)[0] == building
                    )
                    / sum(scenario.split("/", 1)[0] == building for scenario in scenario_keys)
                    for building in sorted({scenario.split("/", 1)[0] for scenario in scenario_keys})
                }
                for policy in manifest["policies"]
            },
            "per_weather_strip": {
                policy["policy_id"]: {
                    weather: sum(
                        result_by_key[(policy["policy_id"], scenario)]["score"]
                        for scenario in scenario_keys
                        if scenario.split("/", 1)[1] == weather
                    )
                    / sum(scenario.split("/", 1)[1] == weather for scenario in scenario_keys)
                    for weather in sorted({scenario.split("/", 1)[1] for scenario in scenario_keys})
                }
                for policy in manifest["policies"]
            },
        }
    p4_id = "hybrid_p4_default"
    p5_id = "hybrid_p5_selected"
    reference_id = "pid_water"
    gate_checks = {
        cohort: cohort_results[cohort]["scores"][p4_id] < cohort_results[cohort]["scores"][reference_id]
        for cohort in cohort_results
    }
    p5_checks = {
        cohort: cohort_results[cohort]["scores"][p5_id] <= cohort_results[cohort]["scores"][p4_id]
        for cohort in cohort_results
    }
    p4_relative_improvement = {
        cohort: 100.0
        * (
            cohort_results[cohort]["scores"][reference_id]
            - cohort_results[cohort]["scores"][p4_id]
        )
        / cohort_results[cohort]["scores"][reference_id]
        for cohort in cohort_results
    }
    p5_relative_improvement = {
        cohort: 100.0
        * (
            cohort_results[cohort]["scores"][p4_id]
            - cohort_results[cohort]["scores"][p5_id]
        )
        / cohort_results[cohort]["scores"][p4_id]
        for cohort in cohort_results
    }
    worst = {}
    for policy in manifest["policies"]:
        rows = [row for row in statuses if row["policy_id"] == policy["policy_id"]]
        worst[policy["policy_id"]] = [
            {"scenario": row["scenario"], "score": row["score"]}
            for row in sorted(rows, key=lambda item: item["score"], reverse=True)[:5]
        ]
    return {
        "run_id": manifest["run_id"],
        "completed_at_utc": utc_now(),
        "metric": protocol["simulation"]["metric"],
        "lower_is_better": True,
        "steps_per_episode": manifest["steps_per_episode"],
        "episode_count": expected_count,
        "validated_episode_count": len(statuses),
        "cohorts": cohort_results,
        "m4_gate": {
            "acceptance_rule": protocol["acceptance"]["primary_gate"],
            "checks_p4_beats_pid_water": gate_checks,
            "p4_relative_improvement_percent": p4_relative_improvement,
            "passed": all(gate_checks.values()),
        },
        "p5_vs_p4_secondary": {
            "checks_p5_no_worse_than_p4": p5_checks,
            "p5_relative_improvement_vs_p4_percent": p5_relative_improvement,
            "improves_both_cohorts": all(p5_checks.values()),
        },
        "worst_scenarios": worst,
        "prior_transfer_excluded": protocol["prior_exposure"]["excluded_scenario"],
    }


def write_per_scenario_csv(statuses: list[dict[str, Any]]) -> None:
    path = RUN_ROOT / "per_scenario.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        fields = ["policy_id", "cohort", "scenario", "steps", "total_reward", "score", "wall_seconds"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in sorted(statuses, key=lambda item: (item["cohort"], item["scenario"], item["policy_id"])):
            writer.writerow({field: row.get(field) for field in fields})


def run(workers: int) -> dict[str, Any]:
    manifest_path = RUN_ROOT / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("Chạy --stage prepare trước để freeze và tạo scenario.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_frozen_inputs(manifest)
    if workers < 1:
        raise ValueError("Số worker phải dương.")
    manifest["status"] = "running"
    manifest["run_started_at_utc"] = manifest.get("run_started_at_utc", utc_now())
    manifest["workers"] = workers
    atomic_json(manifest_path, manifest)

    protocol, p4, p5 = load_inputs()
    configs = {
        "hybrid_p4_default": p4["policy"]["config"],
        "hybrid_p5_selected": p5["controller"],
        "pid_water": None,
    }
    jobs = [
        (policy, item["scenario"], configs[policy["policy_id"]])
        for item in manifest["scenario_inventory"]
        for policy in manifest["policies"]
    ]
    statuses: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(execute_episode, manifest, policy, scenario, config)
            for policy, scenario, config in jobs
        ]
        for future in concurrent.futures.as_completed(futures):
            try:
                statuses.append(future.result())
            except Exception as exc:  # preserve other completed jobs; resume retries failures
                statuses.append({"status": "failed", "error": repr(exc)})
                append_event({"event": "worker_exception", "error": repr(exc)})

    all_statuses = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in (RUN_ROOT / "runs").rglob("status.json")
    ]
    expected = len(manifest["scenario_inventory"]) * len(manifest["policies"])
    if len(all_statuses) != expected or any(row.get("status") != "validated" for row in all_statuses):
        manifest["status"] = "episodes_failed"
        manifest["updated_at_utc"] = utc_now()
        atomic_json(manifest_path, manifest)
        print(f"Holdout chưa hoàn tất: {len(all_statuses)}/{expected} status; có episode cần resume.")
        return {"status": "episodes_failed", "validated": sum(r.get("status") == "validated" for r in all_statuses), "expected": expected}

    results = summarize(manifest, all_statuses)
    atomic_json(RUN_ROOT / "results.json", results)
    write_per_scenario_csv(all_statuses)
    manifest["status"] = "complete"
    manifest["completed_at_utc"] = utc_now()
    manifest["results_sha256"] = sha256_file(RUN_ROOT / "results.json")
    atomic_json(manifest_path, manifest)
    append_event({"event": "holdout_completed", "m4_gate_passed": results["m4_gate"]["passed"]})
    return results


def main() -> int:
    configure_utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("prepare", "run"))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.stage == "prepare":
        prepare()
        return 0
    result = run(args.workers)
    if result.get("status") == "episodes_failed":
        return 1
    for cohort, data in result["cohorts"].items():
        print(f"{cohort}: " + ", ".join(f"{p}={s:.5f}" for p, s in data["scores"].items()))
    print("M4 gate:", "PASS" if result["m4_gate"]["passed"] else "FAIL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
