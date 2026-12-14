"""Tìm tham số hybrid HVAC bằng grouped validation và lưu trial ledger."""

from __future__ import annotations

import argparse
import csv
import dataclasses
import datetime as dt
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
CONFIG_PATH = ROOT / "configs/controllers/hybrid-p5-v1.yaml"
FOLDS_PATH = ROOT / "configs/validation_folds_v1.yaml"
P4_RUN = ROOT / "experiments/controllers/hybrid-p4-v1"
P4_MANIFEST = P4_RUN / "manifest.json"
P4_SCORES = ROOT / "reports/controllers/hybrid-p4-v1-scenarios.csv"
RUN_ROOT = ROOT / "experiments/tuning/hybrid-p5-v1"
WRAPPER = ROOT / "research/baselines/evaluate_hybrid.py"
SCORER = STARTER / "score_leaderboard.py"
BASELINE_RETURNS = P4_RUN / "execution/measured_baseline_returns.json"
JSONL_LOCK = threading.Lock()

sys.path.insert(0, str(STARTER))
sys.path.insert(0, str(ROOT / "research/controllers"))
from smart_buildings.baselines.hybrid_policy import (  # noqa: E402
    HybridControllerConfig,
)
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


def canonical_sha256(path: Path) -> str:
    """Hash text files identically across CRLF/LF Git checkouts."""
    digest = hashlib.sha256()
    digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def has_digest(path: Path, expected: str) -> bool:
    """Accept exact or newline-normalized digest for a Windows text checkout."""
    raw = path.read_bytes()
    return (
        hashlib.sha256(raw).hexdigest() == expected
        or hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == expected
    )


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with JSONL_LOCK:
        with path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())


def load_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Tệp cấu hình phải chứa một object YAML: {path}")
    return value


def load_inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    protocol = load_yaml(CONFIG_PATH)
    folds = load_yaml(FOLDS_PATH)
    p4 = json.loads(P4_MANIFEST.read_text(encoding="utf-8"))

    sidecar = FOLDS_PATH.with_suffix(".sha256")
    expected_folds_hash = sidecar.read_text(encoding="ascii").split()[0]
    actual_folds_hash = file_sha256(FOLDS_PATH)
    if actual_folds_hash != expected_folds_hash:
        raise ValueError("Hash của grouped validation folds không khớp sidecar.")
    p4_sidecar = P4_RUN / "manifest.sha256"
    expected_p4_hash = p4_sidecar.read_text(encoding="ascii").split()[0]
    if canonical_sha256(P4_MANIFEST) != expected_p4_hash:
        raise ValueError("P4 manifest không khớp hash chuẩn hóa trong sidecar.")
    if not has_digest(
        STARTER / "smart_buildings/training_set.yaml",
        p4["provenance"]["training_set_sha256"],
    ):
        raise ValueError("training_set.yaml khác provenance đã pin trong P4.")
    if not has_digest(BASELINE_RETURNS, p4["comparison"]["measured_returns_sha256"]):
        raise ValueError("Measured baseline returns khác hash trong P4 manifest.")
    for relative, expected in p4["provenance"]["source_sha256"].items():
        if not has_digest(STARTER / relative, expected):
            raise ValueError(f"Source starter-kit khác provenance P4: {relative}.")
    for relative, expected in p4["provenance"]["external_source_sha256"].items():
        if not has_digest(ROOT / relative, expected):
            raise ValueError(f"Project source khác provenance P4: {relative}.")
    for scenario, expected in p4["provenance"]["scenario_config_sha256"].items():
        building, weather = scenario.split("/", 1)
        path = (
            STARTER
            / "smart_buildings/training_scenarios"
            / building
            / weather
            / "config.gin"
        )
        if not has_digest(path, expected):
            raise ValueError(f"Scenario config khác provenance P4: {scenario}.")

    base = protocol.get("base_config")
    if not isinstance(base, dict):
        raise ValueError("base_config phải là object.")
    expected_fields = {field.name for field in dataclasses.fields(HybridControllerConfig)}
    if set(base) != expected_fields:
        raise ValueError(
            "base_config phải khai báo chính xác các field của "
            "HybridControllerConfig."
        )
    dataclasses.asdict(HybridControllerConfig(**base))
    if base != p4["policy"]["config"]:
        raise ValueError("P5 base_config khác cấu hình P4 đã benchmark.")

    keys = folds.get("scenario_keys")
    if keys != p4["dataset"]["scenario_keys"] or folds.get("scenario_count") != 30:
        raise ValueError("Fold manifest không khớp đúng 30 scenario của P4.")
    for axis, expected_count in (
        ("leave_one_building_out", 6),
        ("leave_one_weather_station_out", 5),
    ):
        group_folds = folds.get(axis)
        if not isinstance(group_folds, list) or len(group_folds) != expected_count:
            raise ValueError(f"{axis} cần có {expected_count} fold.")
        flattened = [key for fold in group_folds for key in fold["scenario_keys"]]
        if sorted(flattened) != sorted(keys) or len(flattened) != len(set(flattened)):
            raise ValueError(f"{axis} không phân hoạch đúng 30 episode.")

    search = protocol.get("search")
    if not isinstance(search, dict) or search.get("strategy") != "seeded_one_factor_random":
        raise ValueError("Chỉ hỗ trợ search seeded one-factor trong protocol v1.")
    fields = search.get("candidate_fields")
    space = search.get("parameter_space")
    if not isinstance(fields, list) or not fields or len(fields) != len(set(fields)):
        raise ValueError("candidate_fields phải là danh sách field không trùng.")
    if not isinstance(space, dict) or set(fields) - set(space):
        raise ValueError("parameter_space thiếu field được yêu cầu.")
    if set(space) - expected_fields:
        raise ValueError("parameter_space chứa tham số policy không được hỗ trợ.")
    for field in fields:
        values = space[field]
        if not isinstance(values, list) or not values:
            raise ValueError(f"Miền tìm kiếm của {field} phải là danh sách không rỗng.")
        for value in values:
            candidate = dict(base)
            candidate[field] = value
            dataclasses.asdict(HybridControllerConfig(**candidate))

    screening = search.get("screening_scenarios")
    if not isinstance(screening, list) or not screening:
        raise ValueError("screening_scenarios phải là danh sách episode đầy đủ.")
    if not set(screening).issubset(keys):
        raise ValueError("Screening scenario phải thuộc frozen public manifest.")
    transfer = protocol.get("final_transfer_check", {})
    if transfer.get("use_in_search") is not False:
        raise ValueError("Final transfer check phải được giữ ngoài quá trình chọn.")
    return protocol, folds, p4


def _value_slug(value: Any) -> str:
    return str(value).lower().replace(".", "p").replace("-", "m")


def generate_trials(protocol: dict[str, Any]) -> list[dict[str, Any]]:
    search = protocol["search"]
    base = dict(protocol["base_config"])
    fields = list(search["candidate_fields"])
    rng = random.Random(int(search["seed"]))
    rng.shuffle(fields)
    count = min(int(search["candidate_count"]), len(fields))
    trials: list[dict[str, Any]] = []
    for index, field in enumerate(fields[:count], start=1):
        alternatives = [
            value
            for value in search["parameter_space"][field]
            if value != base[field]
        ]
        if not alternatives:
            raise ValueError(f"{field}: miền tìm kiếm không đổi so với mặc định.")
        value = rng.choice(alternatives)
        config = dict(base)
        config[field] = value
        dataclasses.asdict(HybridControllerConfig(**config))
        trials.append(
            {
                "trial_id": f"trial-{index:02d}-{field}-{_value_slug(value)}",
                "changed_field": field,
                "changed_value": value,
                "config": config,
            }
        )
    return trials


def source_snapshot() -> dict[str, str]:
    sources = [
        CONFIG_PATH,
        FOLDS_PATH,
        P4_MANIFEST,
        P4_RUN / "manifest.sha256",
        P4_SCORES,
        ROOT / "research/controllers/prepare_validation_folds.py",
        ROOT / "research/controllers/tune_controller.py",
        WRAPPER,
        STARTER / "smart_buildings/baselines/hybrid_policy.py",
        STARTER / "smart_buildings/baselines/policy_features.py",
        STARTER / "smart_buildings/evaluate.py",
        STARTER / "smart_buildings/training_set.yaml",
        STARTER / "score_leaderboard.py",
        BASELINE_RETURNS,
    ]
    return {str(path.relative_to(ROOT)): canonical_sha256(path) for path in sources}


def p4_default_score() -> float:
    scores = list(load_p4_scenario_scores().values())
    if len(scores) != 30:
        raise ValueError("P4 scenario table phải có đủ 30 điểm.")
    score = sum(scores) / len(scores)
    if not math.isclose(score, 0.04653, rel_tol=0.0, abs_tol=5e-6):
        raise ValueError(f"P4 score từ scenario table khác báo cáo: {score:.8f}.")
    return score


def prepare_experiment() -> dict[str, Any]:
    protocol, folds, p4 = load_inputs()
    if sys.version_info[:3] != (3, 12, 13):
        raise RuntimeError("Chạy tuning bằng Python 3.12.13 theo lockfile.")
    trials = generate_trials(protocol)
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    plan = {
        "schema_version": 1,
        "run_id": protocol["run_id"],
        "strategy": protocol["search"]["strategy"],
        "seed": protocol["search"]["seed"],
        "candidate_count": len(trials),
        "screening_scenarios": protocol["search"]["screening_scenarios"],
        "screening_steps": protocol["search"]["screening_steps"],
        "finalist_scope": folds["scenario_keys"],
        "finalist_steps": protocol["search"]["finalist_steps"],
        "max_finalists": protocol["search"]["max_finalists"],
        "baseline_config": protocol["base_config"],
        "baseline_score": p4_default_score(),
        "trials": trials,
    }
    atomic_json(RUN_ROOT / "search_plan.json", plan)
    manifest = {
        "schema_version": 1,
        "run_id": protocol["run_id"],
        "created_at_utc": utc_now(),
        "status": "prepared",
        "python_version": sys.version.split()[0],
        "uv_version": "0.11.0",
        "starter_kit_commit": p4["provenance"]["starter_kit_commit"],
        "split_id": folds["split_id"],
        "folds_sha256": file_sha256(FOLDS_PATH),
        "config_sha256": canonical_sha256(CONFIG_PATH),
        "source_sha256": source_snapshot(),
        "search_strategy": protocol["search"]["strategy"],
        "seed": protocol["search"]["seed"],
        "scenario_count": len(folds["scenario_keys"]),
        "steps_per_episode": protocol["search"]["finalist_steps"],
        "metric": protocol["selection"]["metric"],
        "baseline_score": p4_default_score(),
        "trials": [
            {
                "trial_id": trial["trial_id"],
                "changed_field": trial["changed_field"],
                "changed_value": trial["changed_value"],
                "config": trial["config"],
            }
            for trial in trials
        ],
    }
    manifest_path = RUN_ROOT / "manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing.get("source_sha256") != manifest["source_sha256"]:
            old_sources = existing.get("source_sha256", {})
            new_sources = manifest["source_sha256"]
            changed = {
                key
                for key in set(old_sources) | set(new_sources)
                if old_sources.get(key) != new_sources.get(key)
            }
            runner_key = str(
                (ROOT / "research/controllers/tune_controller.py").relative_to(ROOT)
            )
            if changed != {runner_key}:
                raise RuntimeError(
                    "Fold, config hoặc source điều khiển đã đổi sau khi chạy trial; "
                    "hãy tạo run_id mới."
                )
            revisions = existing.setdefault("source_revisions", [])
            revisions.append(
                {
                    "recorded_at_utc": utc_now(),
                    "file": runner_key,
                    "previous_sha256": old_sources[runner_key],
                    "new_sha256": new_sources[runner_key],
                    "reason": (
                        "Cập nhật orchestration P5; policy, simulator và protocol "
                        "thí nghiệm không đổi."
                    ),
                }
            )
            existing["source_sha256"] = new_sources
            existing["updated_at_utc"] = utc_now()
            atomic_json(manifest_path, existing)
            return existing
        return existing
    atomic_json(manifest_path, manifest)
    return manifest


def append_event(event: dict[str, Any]) -> None:
    append_jsonl(RUN_ROOT / "execution/events.jsonl", {"time": utc_now(), **event})


def update_run_status(status: str) -> None:
    path = RUN_ROOT / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["status"] = status
    manifest["updated_at_utc"] = utc_now()
    atomic_json(path, manifest)


def scenario_score(scenario_key: str, total_reward: float, steps: int) -> float:
    if not math.isfinite(total_reward) or steps <= 0:
        raise ValueError("Reward phải hữu hạn và horizon phải dương.")
    return abs(total_reward / steps)


def run_scenario(
    trial: dict[str, Any], scenario_key: str, steps: int, *, stage: str
) -> dict[str, Any]:
    building, weather = scenario_key.split("/", 1)
    trial_root = RUN_ROOT / "runs" / trial["trial_id"] / stage
    scenario_dir = trial_root / scenario_key.replace("/", "__")
    status_path = scenario_dir / "status.json"
    config_hash = hashlib.sha256(
        json.dumps(trial["config"], sort_keys=True).encode("utf-8")
    ).hexdigest()
    if status_path.is_file():
        existing = json.loads(status_path.read_text(encoding="utf-8"))
        if (
            existing.get("status") == "validated"
            and existing.get("config_sha256") == config_hash
            and existing.get("steps") == steps
        ):
            print(f"Đã có kết quả hợp lệ, bỏ qua: {trial['trial_id']} / {scenario_key}", flush=True)
            return existing

    # Nếu evaluator đã kết thúc nhưng orchestrator gặp lỗi sau đó, phục hồi
    # summary hợp lệ từ attempt trước thay vì chạy lại episode tốn thời gian.
    attempts_root = scenario_dir / "attempts"
    if attempts_root.is_dir():
        building, weather = scenario_key.split("/", 1)
        for previous_attempt in sorted(attempts_root.iterdir(), reverse=True):
            episode_dir = previous_attempt / "results" / building / weather / "hybrid"
            summary, errors = validate_episode(episode_dir, "hybrid", steps)
            if summary is None or errors:
                continue
            log_path = previous_attempt / "evaluator.log"
            wall_seconds = _elapsed_from_log(log_path)
            recovered = {
                "status": "validated",
                "trial_id": trial["trial_id"],
                "scenario": scenario_key,
                "steps": steps,
                "total_reward": float(summary["total_reward"]),
                "score": scenario_score(
                    scenario_key, float(summary["total_reward"]), steps
                ),
                "config_sha256": config_hash,
                "wall_seconds": wall_seconds,
                "output_dir": str(episode_dir.relative_to(ROOT)),
                "log": str(log_path.relative_to(ROOT)),
                "recovered_after_orchestrator_error": True,
            }
            atomic_json(status_path, recovered)
            append_event({"event": "scenario_recovered", **recovered})
            print(
                f"Đã khôi phục episode đã hoàn tất: {scenario_key}; "
                f"score={recovered['score']:.5f}.",
                flush=True,
            )
            return recovered

    attempt_id = dt.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    attempt_dir = scenario_dir / "attempts" / attempt_id
    results_dir = attempt_dir / "results"
    log_path = attempt_dir / "evaluator.log"
    results_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(WRAPPER),
        "--policies",
        "hybrid",
        "--scenarios-dir",
        str(STARTER / "smart_buildings/training_scenarios"),
        "--results-dir",
        str(results_dir.resolve()),
        "--buildings",
        building,
        "--weathers",
        weather,
        "--steps",
        str(steps),
    ]
    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "SMART_BUILDINGS_HYBRID_CONFIG": json.dumps(
            trial["config"], ensure_ascii=False, sort_keys=True
        ),
    }
    print(f"Đang chạy {trial['trial_id']} trên {scenario_key} ({steps} bước).", flush=True)
    append_event(
        {
            "event": "scenario_started",
            "stage": stage,
            "trial_id": trial["trial_id"],
            "scenario": scenario_key,
            "steps": steps,
            "command": subprocess.list2cmdline(command),
        }
    )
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

    episode_dir = results_dir / building / weather / "hybrid"
    summary, errors = validate_episode(episode_dir, "hybrid", steps)
    if process.returncode != 0 or summary is None or errors:
        failed = {
            "status": "failed",
            "trial_id": trial["trial_id"],
            "scenario": scenario_key,
            "steps": steps,
            "config_sha256": config_hash,
            "exit_code": process.returncode,
            "wall_seconds": wall_seconds,
            "errors": errors,
            "log": str(log_path.relative_to(ROOT)),
        }
        atomic_json(status_path, failed)
        append_event({"event": "scenario_failed", **failed})
        raise RuntimeError(
            f"Episode lỗi: {trial['trial_id']} / {scenario_key}; "
            f"xem {log_path}."
        )

    result = {
        "status": "validated",
        "trial_id": trial["trial_id"],
        "scenario": scenario_key,
        "steps": steps,
        "total_reward": float(summary["total_reward"]),
        "score": scenario_score(
            scenario_key, float(summary["total_reward"]), steps
        ),
        "config_sha256": config_hash,
        "wall_seconds": wall_seconds,
        "output_dir": str(episode_dir.relative_to(ROOT)),
        "log": str(log_path.relative_to(ROOT)),
    }
    atomic_json(status_path, result)
    append_event({"event": "scenario_validated", **result})
    print(
        f"Hoàn tất {scenario_key}: score={result['score']:.5f}, "
        f"thời gian={wall_seconds / 60:.1f} phút.",
        flush=True,
    )
    return result


def _elapsed_from_log(path: Path) -> float:
    if not path.is_file():
        return 0.0
    start = None
    end = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("BẮT ĐẦU UTC: "):
            start = line.removeprefix("BẮT ĐẦU UTC: ").strip()
        elif line.startswith("KẾT THÚC UTC: "):
            end = line.removeprefix("KẾT THÚC UTC: ").strip()
    if start is None or end is None:
        return 0.0
    return max(
        0.0,
        (
            dt.datetime.fromisoformat(end) - dt.datetime.fromisoformat(start)
        ).total_seconds(),
    )


def load_p4_scenario_scores() -> dict[str, float]:
    with P4_SCORES.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        return {row["scenario"]: float(row["score"]) for row in rows}


def trial_summary(trial: dict[str, Any], results: list[dict[str, Any]], stage: str) -> dict[str, Any]:
    scores = [row["score"] for row in results]
    p4_scores = load_p4_scenario_scores()
    baseline_scores = [p4_scores[row["scenario"]] for row in results]
    return {
        "trial_id": trial["trial_id"],
        "stage": stage,
        "changed_field": trial["changed_field"],
        "changed_value": trial["changed_value"],
        "config": trial["config"],
        "scenario_count": len(results),
        "steps_per_scenario": results[0]["steps"] if results else 0,
        "score": sum(scores) / len(scores) if scores else None,
        "p4_score_same_scenarios": sum(baseline_scores) / len(baseline_scores)
        if baseline_scores
        else None,
        "delta_vs_p4": (sum(scores) - sum(baseline_scores)) / len(scores)
        if baseline_scores
        else None,
        "wall_seconds": round(sum(row["wall_seconds"] for row in results), 3),
        "scenario_results": results,
        "completed_at_utc": utc_now(),
    }


def write_trial_csv() -> None:
    plan_path = RUN_ROOT / "search_plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    records: list[dict[str, Any]] = []
    for trial in plan["trials"]:
        for stage in ("screen", "finalist"):
            summary_path = RUN_ROOT / "runs" / trial["trial_id"] / f"{stage}_summary.json"
            if summary_path.is_file():
                records.append(json.loads(summary_path.read_text(encoding="utf-8")))
    fields = [
        "trial_id",
        "stage",
        "changed_field",
        "changed_value",
        "scenario_count",
        "steps_per_scenario",
        "score",
        "p4_score_same_scenarios",
        "delta_vs_p4",
        "wall_seconds",
    ]
    path = RUN_ROOT / "trials.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record.get(field) for field in fields})


def run_screen() -> list[dict[str, Any]]:
    prepare_experiment()
    update_run_status("screen_running")
    plan = json.loads((RUN_ROOT / "search_plan.json").read_text(encoding="utf-8"))
    summaries: list[dict[str, Any]] = []
    for trial in plan["trials"]:
        results = [
            run_scenario(
                trial,
                scenario_key,
                int(plan["screening_steps"]),
                stage="screen",
            )
            for scenario_key in plan["screening_scenarios"]
        ]
        summary = trial_summary(trial, results, "screen")
        summary_path = RUN_ROOT / "runs" / trial["trial_id"] / "screen_summary.json"
        atomic_json(summary_path, summary)
        append_jsonl(RUN_ROOT / "trials.jsonl", summary)
        summaries.append(summary)
        write_trial_csv()
        print(
            f"Trial {trial['trial_id']}: screen score={summary['score']:.5f}; "
            f"P4 cùng cặp={summary['p4_score_same_scenarios']:.5f}.",
            flush=True,
        )
    summaries.sort(key=lambda item: item["score"])
    atomic_json(RUN_ROOT / "screen_results.json", {"ranked_trials": summaries})
    update_run_status("screen_completed")
    append_event({
        "event": "screen_completed",
        "trial_count": len(summaries),
        "best_trial_id": summaries[0]["trial_id"] if summaries else None,
    })
    write_trial_csv()
    return summaries


def run_official_score(results_dir: Path, expected: int) -> dict[str, Any]:
    command = [
        sys.executable,
        str(SCORER),
        str(results_dir.resolve()),
        "--policy",
        "hybrid",
        "--expect",
        str(expected),
        "--baselines",
        str(BASELINE_RETURNS.resolve()),
    ]
    result = subprocess.run(
        command,
        cwd=STARTER,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    output_path = results_dir.parent / "official_scorer_output.txt"
    output_path.write_text(result.stdout + result.stderr, encoding="utf-8", newline="\n")
    if result.returncode != 0:
        raise RuntimeError(f"Official scorer bị lỗi; xem {output_path}.")
    import re

    match = re.search(r"LEADERBOARD SCORE = ([0-9.]+) over (\d+) scenarios", result.stdout)
    if match is None or int(match.group(2)) != expected:
        raise RuntimeError(f"Official scorer không xác nhận đủ {expected} scenario.")
    return {
        "score": float(match.group(1)),
        "scenario_count": int(match.group(2)),
        "command": subprocess.list2cmdline(command),
        "output": str(output_path.relative_to(ROOT)),
    }


def _run_one_finalist(
    rank: int,
    finalist_count: int,
    trial: dict[str, Any],
    all_keys: list[str],
    steps: int,
    workers: int,
) -> dict[str, Any]:
    results = [
        run_scenario(trial, key, steps, stage="finalist") for key in all_keys
    ]
    summary = trial_summary(trial, results, "finalist")
    # Result leaves are stored per episode. Build one score tree for the official scorer.
    scorer_tree = RUN_ROOT / "runs" / trial["trial_id"] / "finalist-score-tree"
    for row in results:
        episode_source = ROOT / row["output_dir"]
        building, weather = row["scenario"].split("/", 1)
        target = scorer_tree / building / weather / "hybrid"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            import shutil

            shutil.copytree(episode_source, target)
    scorer = run_official_score(scorer_tree, len(all_keys))
    summary["official_scorer"] = scorer
    summary["score"] = scorer["score"]
    summary["building_scores"] = _group_scores(results, "building")
    summary["weather_scores"] = _group_scores(results, "weather_station")
    summary["execution_workers"] = workers
    summary_path = RUN_ROOT / "runs" / trial["trial_id"] / "finalist_summary.json"
    atomic_json(summary_path, summary)
    append_jsonl(RUN_ROOT / "trials.jsonl", summary)
    print(
        f"Finalist {rank}/{finalist_count} {trial['trial_id']}: "
        f"score={summary['score']:.5f}; P4={p4_default_score():.5f}.",
        flush=True,
    )
    return summary


def run_finalists(workers: int = 2) -> dict[str, Any]:
    update_run_status("finalists_running")
    protocol, folds, _ = load_inputs()
    plan = json.loads((RUN_ROOT / "search_plan.json").read_text(encoding="utf-8"))
    screen = json.loads((RUN_ROOT / "screen_results.json").read_text(encoding="utf-8"))
    finalists = screen["ranked_trials"][: int(plan["max_finalists"])]
    if workers < 1:
        raise ValueError("Số worker phải là số nguyên dương.")
    workers = min(workers, len(finalists))
    all_keys = folds["scenario_keys"]
    trial_by_id = {row["trial_id"]: row for row in plan["trials"]}
    completed: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                _run_one_finalist,
                rank,
                len(finalists),
                trial_by_id[screened["trial_id"]],
                all_keys,
                int(plan["finalist_steps"]),
                workers,
            ): rank
            for rank, screened in enumerate(finalists, start=1)
        }
        for future in as_completed(futures):
            completed[futures[future]] = future.result()
    all_results = [completed[rank] for rank in sorted(completed)]
    write_trial_csv()

    best = min(all_results, key=lambda item: item["score"])
    default_score = p4_default_score()
    improved = best["score"] < default_score
    selection = {
        "selected_at_utc": utc_now(),
        "selected_trial_id": best["trial_id"] if improved else "p4-default",
        "selected_config": best["config"] if improved else protocol["base_config"],
        "selected_score": best["score"] if improved else default_score,
        "p4_default_score": default_score,
        "candidate_improved_primary_metric": improved,
        "finalist_scores": [
            {"trial_id": row["trial_id"], "score": row["score"]}
            for row in all_results
        ],
        "selection_rule": "Chọn score official nhỏ nhất; giữ P4 default nếu mọi finalist không cải thiện.",
        "final_transfer_check_used_for_selection": False,
    }
    atomic_json(RUN_ROOT / "selection.json", selection)
    atomic_json(RUN_ROOT / "finalist_results.json", {"finalists": all_results})
    update_run_status("finalists_completed")
    append_event({"event": "finalists_completed", **selection})
    write_trial_csv()
    return {"selection": selection, "finalists": all_results}


def _group_scores(results: list[dict[str, Any]], dimension: str) -> dict[str, float]:
    groups: dict[str, list[float]] = {}
    for row in results:
        building, weather = row["scenario"].split("/", 1)
        group = building if dimension == "building" else weather.rsplit("_", 1)[0]
        groups.setdefault(group, []).append(row["score"])
    return {key: sum(values) / len(values) for key, values in sorted(groups.items())}


def normalize_generated_scenario_paths(scenario_dir: Path) -> int:
    """Write generated Gin paths with portable separators, including on Windows."""
    config_path = scenario_dir / "config.gin"
    contents = config_path.read_text(encoding="utf-8")
    replacement_count = contents.count("\\")
    if replacement_count:
        config_path.write_text(
            contents.replace("\\", "/"),
            encoding="utf-8",
            newline="\n",
        )
    return replacement_count


def run_transfer_check() -> dict[str, Any]:
    protocol, _, p4 = load_inputs()
    selection_path = RUN_ROOT / "selection.json"
    if not selection_path.is_file():
        raise RuntimeError("Cần khóa lựa chọn P5 trước khi chạy final transfer check.")
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    transfer = protocol["final_transfer_check"]
    seed = int(transfer["building_seed"])
    weather = str(transfer["weather"])
    building = f"building_{seed:04d}"
    scenario_key = f"{building}/{weather}"
    run_dir = RUN_ROOT / "transfer"
    run_dir.mkdir(parents=True, exist_ok=True)
    building_yaml = STARTER / "smart_buildings/buildings" / f"{building}.yaml"
    scenario_dir = STARTER / "smart_buildings/training_scenarios" / building / weather
    generation_log = run_dir / "generation.log"
    if not building_yaml.is_file():
        command = [
            sys.executable,
            "-m",
            "smart_buildings.run_floor_generator",
            "--seeds",
            str(seed),
            "--no-pdf",
        ]
        with generation_log.open("w", encoding="utf-8", newline="\n") as log:
            process = subprocess.run(
                command,
                cwd=STARTER,
                env={**os.environ, "PYTHONUTF8": "1"},
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if process.returncode != 0 or not building_yaml.is_file():
            raise RuntimeError(
                f"Không sinh được building seed {seed}; xem {generation_log}."
            )
    if not scenario_dir.is_dir():
        command = [
            sys.executable,
            "-m",
            "smart_buildings.run_scenario_generator",
            "--buildings",
            building,
            "--weathers",
            weather,
        ]
        with generation_log.open("a", encoding="utf-8", newline="\n") as log:
            process = subprocess.run(
                command,
                cwd=STARTER,
                env={**os.environ, "PYTHONUTF8": "1"},
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if process.returncode != 0 or not scenario_dir.is_dir():
            raise RuntimeError(
                f"Không sinh được scenario {scenario_key}; xem {generation_log}."
            )

    normalized_path_count = normalize_generated_scenario_paths(scenario_dir)
    trial = {
        "trial_id": selection["selected_trial_id"],
        "changed_field": "selected_config",
        "changed_value": selection["selected_trial_id"],
        "config": selection["selected_config"],
    }
    result = run_scenario(
        trial,
        scenario_key,
        int(transfer["steps"]),
        stage="transfer",
    )
    report = {
        "run_id": "hybrid-p5-v1-transfer",
        "completed_at_utc": utc_now(),
        "scenario": scenario_key,
        "building_seed": seed,
        "weather": weather,
        "weather_not_in_training_manifest": weather
        not in {key.split("/", 1)[1] for key in p4["dataset"]["scenario_keys"]},
        "steps": result["steps"],
        "score": result["score"],
        "total_reward": result["total_reward"],
        "selected_trial_id": selection["selected_trial_id"],
        "selected_config": selection["selected_config"],
        "selection_locked_before_transfer": True,
        "used_for_tuning": False,
        "generated_gin_paths_normalized": normalized_path_count,
        "wall_seconds": result["wall_seconds"],
        "generation_log": str(generation_log.relative_to(ROOT)),
        "episode_output": result["output_dir"],
    }
    atomic_json(run_dir / "result.json", report)
    update_run_status("complete")
    append_event({"event": "transfer_check_completed", **report})
    return report


def main() -> int:
    configure_utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        required=True,
        choices=("prepare", "screen", "finalists", "transfer"),
        help="Mốc P5 cần chạy; mỗi mốc lưu checkpoint để có thể resume.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=2,
        help="Số finalist chạy đồng thời ở stage finalists (mặc định: 2).",
    )
    args = parser.parse_args()
    if args.stage == "prepare":
        manifest = prepare_experiment()
        plan = json.loads((RUN_ROOT / "search_plan.json").read_text(encoding="utf-8"))
        print(
            f"Đã chuẩn bị {plan['candidate_count']} trial có seed {plan['seed']}; "
            f"Python {manifest['python_version']}; split {manifest['split_id']}."
        )
    elif args.stage == "screen":
        rows = run_screen()
        print(f"Đã hoàn tất screening {len(rows)} trial trên horizon đầy đủ.")
    elif args.stage == "finalists":
        result = run_finalists(workers=args.workers)
        print(
            "Đã khóa cấu hình: "
            f"{result['selection']['selected_trial_id']} "
            f"(score {result['selection']['selected_score']:.5f})."
        )
    else:
        result = run_transfer_check()
        print(
            f"Transfer check hoàn tất: {result['scenario']} score={result['score']:.5f}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
