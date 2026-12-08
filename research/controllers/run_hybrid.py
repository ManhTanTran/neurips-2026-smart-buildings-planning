"""Run the frozen hybrid controller on exact scenario pairs, resumably."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
DEFAULT_RUN_DIR = ROOT / "experiments/controllers/hybrid-p4-v1"
DEFAULT_MANIFEST = DEFAULT_RUN_DIR / "manifest.json"
EVENT_LOCK = threading.Lock()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def append_event(path: Path, event: dict[str, Any]) -> None:
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with EVENT_LOCK, path.open("a", encoding="utf-8") as stream:
        stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())


def git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(STARTER), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    sidecar = path.with_name("manifest.sha256")
    if not sidecar.is_file():
        raise RuntimeError(f"Missing frozen manifest digest: {sidecar}")
    expected_digest = sidecar.read_text(encoding="utf-8").split()[0]
    actual_digest = sha256(path)
    if expected_digest != actual_digest:
        raise RuntimeError(
            f"manifest SHA-256 mismatch: expected {expected_digest}, got {actual_digest}"
        )
    return manifest


def verify_inputs(manifest: dict[str, Any], run_dir: Path) -> dict[str, Any]:
    provenance = manifest["provenance"]
    head = git_output("rev-parse", "HEAD")
    branch = git_output("branch", "--show-current")
    status = git_output("status", "--porcelain")
    errors: list[str] = []
    if head != provenance["starter_kit_commit"]:
        errors.append(f"starter-kit HEAD changed: {head}")
    if branch != provenance["starter_kit_branch"]:
        errors.append(f"starter-kit branch changed: {branch}")
    if status != provenance["starter_kit_working_tree_porcelain"]:
        errors.append("starter-kit working-tree status changed after manifest freeze")

    for relative, expected in provenance["source_sha256"].items():
        source = STARTER / relative
        if not source.is_file() or sha256(source) != expected:
            errors.append(f"starter-kit source hash mismatch: {relative}")
    for relative, expected in provenance["external_source_sha256"].items():
        source = ROOT / relative
        if not source.is_file() or sha256(source) != expected:
            errors.append(f"external source hash mismatch: {relative}")
    for scenario, expected in provenance["scenario_config_sha256"].items():
        building, weather = scenario.split("/", 1)
        source = (
            STARTER
            / "smart_buildings/training_scenarios"
            / building
            / weather
            / "config.gin"
        )
        if not source.is_file() or sha256(source) != expected:
            errors.append(f"scenario config hash mismatch: {scenario}")

    baseline_returns = ROOT / manifest["comparison"]["measured_returns_file"]
    if (
        not baseline_returns.is_file()
        or sha256(baseline_returns) != manifest["comparison"]["measured_returns_sha256"]
    ):
        errors.append("measured P2 baseline-return file changed")
    if errors:
        raise RuntimeError("Frozen P4 inputs failed validation:\n- " + "\n- ".join(errors))
    return {
        "head": head,
        "branch": branch,
        "working_tree_porcelain": status,
        "source_hashes_passed": True,
    }


def read_csv_rows(path: Path) -> tuple[list[str] | None, list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def validate_episode(
    episode_dir: Path,
    expected_policy: str,
    expected_steps: int,
) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    summary_path = episode_dir / "summary.json"
    if not summary_path.is_file():
        return None, [f"missing summary: {summary_path}"]
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"invalid summary JSON {summary_path}: {exc}"]
    if not isinstance(summary, dict):
        return None, [f"summary must be an object: {summary_path}"]
    if summary.get("policy") != expected_policy:
        errors.append(f"policy mismatch at {summary_path}")
    if summary.get("total_steps") != expected_steps:
        errors.append(
            f"wrong total_steps at {summary_path}: {summary.get('total_steps')!r}"
        )
    if not isinstance(summary.get("total_reward"), (int, float)) or isinstance(
        summary.get("total_reward"), bool
    ):
        errors.append(f"summary total_reward must be numeric: {summary_path}")
    for key, value in summary.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if not math.isfinite(float(value)):
                errors.append(f"non-finite summary field {key} at {summary_path}")

    csv_data: dict[str, tuple[list[str] | None, list[dict[str, str]]]] = {}
    for name in ("timeseries.csv", "reward_components.csv", "ahu_log.csv"):
        path = episode_dir / name
        if not path.is_file():
            errors.append(f"missing output file: {path}")
            continue
        try:
            headers, rows = read_csv_rows(path)
        except (OSError, csv.Error, UnicodeError) as exc:
            errors.append(f"cannot read CSV {path}: {exc}")
            continue
        if len(rows) != expected_steps:
            errors.append(f"{path} has {len(rows)} rows, expected {expected_steps}")
        csv_data[name] = (headers, rows)

    if "timeseries.csv" in csv_data:
        headers, rows = csv_data["timeseries.csv"]
        if not headers or "reward" not in headers:
            errors.append(f"timeseries.csv missing reward column: {episode_dir}")
        else:
            rewards: list[float] = []
            for row_number, row in enumerate(rows, start=1):
                try:
                    reward = float(row["reward"])
                except (KeyError, TypeError, ValueError):
                    errors.append(f"invalid reward at row {row_number}: {episode_dir}")
                    break
                if not math.isfinite(reward):
                    errors.append(f"non-finite reward at row {row_number}: {episode_dir}")
                    break
                rewards.append(reward)
            if len(rewards) == expected_steps and isinstance(
                summary.get("total_reward"), (int, float)
            ):
                if not math.isclose(
                    math.fsum(rewards),
                    float(summary["total_reward"]),
                    rel_tol=1e-9,
                    abs_tol=1e-5,
                ):
                    errors.append(f"timeseries reward sum mismatch: {episode_dir}")

    if "reward_components.csv" in csv_data:
        headers, rows = csv_data["reward_components.csv"]
        if not headers:
            errors.append(f"reward_components.csv has no header: {episode_dir}")
        for row_number, row in enumerate(rows, start=1):
            for field, value in row.items():
                if field == "timestamp" or value in (None, ""):
                    continue
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    errors.append(
                        f"non-numeric component {field} row {row_number}: {episode_dir}"
                    )
                    break
                if not math.isfinite(number):
                    errors.append(
                        f"non-finite component {field} row {row_number}: {episode_dir}"
                    )
                    break
    return summary, errors


def validate_tree(run_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    expected_steps = int(manifest["simulation"]["steps_per_scenario"])
    expected = {
        (key.split("/", 1)[0], key.split("/", 1)[1], manifest["policy"]["key"])
        for key in manifest["dataset"]["scenario_keys"]
    }
    errors: list[str] = []
    actual: set[tuple[str, str, str]] = set()
    duplicates: list[str] = []
    output_bytes = 0
    summary_paths = sorted(run_dir.glob("building_*/*/*/summary.json"))
    for summary_path in summary_paths:
        key = (
            summary_path.parents[2].name,
            summary_path.parents[1].name,
            summary_path.parent.name,
        )
        if key in actual:
            duplicates.append(str(summary_path))
        actual.add(key)
        output_bytes += sum(
            file_path.stat().st_size
            for file_path in summary_path.parent.iterdir()
            if file_path.is_file()
        )
        if key not in expected:
            errors.append(f"unexpected episode summary: {summary_path}")
            continue
        _, episode_errors = validate_episode(
            summary_path.parent,
            expected_policy=manifest["policy"]["key"],
            expected_steps=expected_steps,
        )
        errors.extend(episode_errors)
    missing = sorted(expected - actual)
    if missing:
        errors.append(f"missing {len(missing)} expected episodes: {missing}")
    if duplicates:
        errors.append(f"duplicate episode paths: {duplicates}")

    return {
        "run_id": manifest["run_id"],
        "manifest_sha256": sha256(run_dir / "manifest.json"),
        "expected_steps_per_episode": expected_steps,
        "expected_episode_count": len(expected),
        "actual_summary_count": len(summary_paths),
        "completed_episode_count": len(expected & actual),
        "missing_episode_count": len(missing),
        "output_bytes": output_bytes,
        "passed": not errors,
        "errors": errors,
    }


def acquire_lock(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(20):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                old_pid = int(json.loads(path.read_text(encoding="utf-8"))["pid"])
                os.kill(old_pid, 0)
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                path.unlink(missing_ok=True)
                continue
            raise RuntimeError(f"hybrid runner already active (PID {old_pid})")
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid(), "started_at": utc_now()}, stream)
        return
    raise RuntimeError(f"could not acquire runner lock {path}")


def move_preserving(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite preserved data: {destination}")
    shutil.move(str(source), str(destination))


def run_episode(
    scenario_key: str,
    run_dir: Path,
    manifest: dict[str, Any],
    events_path: Path,
) -> dict[str, Any]:
    building, weather = scenario_key.split("/", 1)
    policy = manifest["policy"]["key"]
    expected_steps = int(manifest["simulation"]["steps_per_scenario"])
    final_episode = run_dir / building / weather / policy
    if final_episode.exists():
        _, existing_errors = validate_episode(final_episode, policy, expected_steps)
        if not existing_errors:
            event = {
                "time": utc_now(),
                "event": "skipped_valid_existing_episode",
                "scenario": scenario_key,
            }
            append_event(events_path, event)
            return {"scenario": scenario_key, "status": "skipped_valid", "wall_seconds": 0}

    attempt = f"{dt.datetime.now().strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
    stage = run_dir / "_staging" / scenario_key.replace("/", "__") / attempt
    stage_results = stage / "results"
    log_path = (
        run_dir
        / "execution/logs"
        / f"{scenario_key.replace('/', '__')}__{attempt}.log"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    wrapper = ROOT / "research/baselines/evaluate_hybrid.py"
    command = [
        sys.executable,
        str(wrapper),
        "--policies",
        policy,
        "--scenarios-dir",
        "smart_buildings/training_scenarios",
        "--results-dir",
        str(stage_results.resolve()),
        "--buildings",
        building,
        "--weathers",
        weather,
        "--steps",
        str(expected_steps),
    ]
    base_event = {
        "time": utc_now(),
        "scenario": scenario_key,
        "attempt": attempt,
        "stage_dir": str(stage),
        "log": str(log_path),
    }
    append_event(events_path, {**base_event, "event": "started"})
    started = time.perf_counter()
    with log_path.open("w", encoding="utf-8") as log:
        log.write("COMMAND: " + subprocess.list2cmdline(command) + "\n")
        log.write(f"STARTED_UTC: {utc_now()}\n\n")
        log.flush()
        result = subprocess.run(
            command,
            cwd=STARTER,
            env={
                **os.environ,
                "SMART_BUILDINGS_HYBRID_CONFIG": json.dumps(
                    manifest["policy"]["config"],
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            },
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
        wall_seconds = time.perf_counter() - started
        log.write(f"\nEXIT_CODE: {result.returncode}\nFINISHED_UTC: {utc_now()}\n")

    staged_episode = stage_results / building / weather / policy
    _, stage_errors = validate_episode(staged_episode, policy, expected_steps)
    if result.returncode != 0 or stage_errors:
        append_event(
            events_path,
            {
                **base_event,
                "time": utc_now(),
                "event": "failed",
                "exit_code": result.returncode,
                "wall_seconds": round(wall_seconds, 3),
                "errors": stage_errors,
            },
        )
        return {
            "scenario": scenario_key,
            "status": "failed",
            "exit_code": result.returncode,
            "wall_seconds": round(wall_seconds, 3),
            "stage_dir": str(stage),
            "log": str(log_path),
            "errors": stage_errors,
        }

    final_pair = run_dir / building / weather
    if final_pair.exists():
        quarantine = (
            run_dir
            / "execution/quarantine"
            / scenario_key.replace("/", "__")
            / attempt
        )
        move_preserving(final_pair, quarantine)
    move_preserving(stage_results / building / weather, final_pair)
    append_event(
        events_path,
        {
            **base_event,
            "time": utc_now(),
            "event": "completed_and_promoted",
            "exit_code": result.returncode,
            "wall_seconds": round(wall_seconds, 3),
            "steps": expected_steps,
        },
    )
    return {
        "scenario": scenario_key,
        "status": "completed",
        "wall_seconds": round(wall_seconds, 3),
        "log": str(log_path),
    }


def run_official_scorer(run_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    scorer = STARTER / "score_leaderboard.py"
    command = [
        sys.executable,
        str(scorer),
        str(run_dir),
        "--policy",
        manifest["policy"]["key"],
        "--expect",
        str(manifest["dataset"]["scenario_count"]),
        "--baselines",
        str(ROOT / manifest["comparison"]["measured_returns_file"]),
    ]
    result = subprocess.run(
        command,
        cwd=STARTER,
        capture_output=True,
        text=True,
        check=False,
    )
    scorer_output = result.stdout + result.stderr
    (run_dir / "execution/scorer_output.txt").write_text(
        scorer_output,
        encoding="utf-8",
    )
    match = re.search(r"LEADERBOARD SCORE = ([0-9.]+) over (\d+) scenarios", scorer_output)
    if result.returncode != 0 or match is None:
        raise RuntimeError(f"official scorer failed:\n{scorer_output}")
    return {
        "command": subprocess.list2cmdline(command),
        "score": float(match.group(1)),
        "scenario_count": int(match.group(2)),
        "stdout_path": str((run_dir / "execution/scorer_output.txt").relative_to(ROOT)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--workers", type=int)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.workers is not None and not 1 <= args.workers <= 4:
        parser.error("--workers must be between 1 and 4")

    manifest_path = args.manifest.resolve()
    run_dir = args.run_dir.resolve()
    manifest = load_manifest(manifest_path)
    if manifest_path.parent != run_dir:
        parser.error("manifest must be located in the selected run directory")
    source_integrity = verify_inputs(manifest, run_dir)
    report = validate_tree(run_dir, manifest)
    if args.validate_only:
        validation_payload = {
            "validated_at_utc": utc_now(),
            "source_integrity": source_integrity,
            "validation": report,
        }
        atomic_json(run_dir / "execution/validation.json", validation_payload)
        print(json.dumps(validation_payload, indent=2))
        return 0 if report["passed"] else 1

    workers = args.workers or int(manifest["execution_plan"]["workers"])
    scenario_keys = list(manifest["dataset"]["scenario_keys"])
    expected_steps = int(manifest["simulation"]["steps_per_scenario"])
    if args.plan_only:
        print(
            json.dumps(
                {
                    "run_id": manifest["run_id"],
                    "manifest_sha256": sha256(manifest_path),
                    "scenario_keys": scenario_keys,
                    "scenario_count": len(scenario_keys),
                    "policy": manifest["policy"]["key"],
                    "steps_per_episode": expected_steps,
                    "expected_episode_count": len(scenario_keys),
                    "workers": workers,
                    "source_integrity": source_integrity,
                    "existing_validation": report,
                    "evaluated": False,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    lock = run_dir / "execution/.runner.lock"
    acquire_lock(lock)
    started_at = utc_now()
    events_path = run_dir / "execution/events.jsonl"
    results: list[dict[str, Any]] = []
    infrastructure_error: str | None = None
    scorer_result: dict[str, Any] | None = None
    source_integrity_after: dict[str, Any] | None = None
    status_path = run_dir / "execution/status.json"

    try:
        atomic_json(
            status_path,
            {
                "run_id": manifest["run_id"],
                "started_at_utc": started_at,
                "status": "running",
                "workers": workers,
                "source_integrity_before_run": source_integrity,
                "validation": report,
            },
        )
        append_event(
            events_path,
            {
                "time": utc_now(),
                "event": "run_started_or_resumed",
                "run_id": manifest["run_id"],
                "scenario_count": len(scenario_keys),
                "steps_per_episode": expected_steps,
                "workers": workers,
                "manifest_sha256": sha256(manifest_path),
                "source_integrity": source_integrity,
            },
        )
        futures = []
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for scenario_key in scenario_keys:
                futures.append(
                    executor.submit(run_episode, scenario_key, run_dir, manifest, events_path)
                )
            for future in as_completed(futures):
                try:
                    result = future.result()
                except Exception as exc:
                    result = {"status": "runner_error", "error": repr(exc)}
                results.append(result)
                print(json.dumps(result, ensure_ascii=False), flush=True)
                report = validate_tree(run_dir, manifest)
                atomic_json(
                    status_path,
                    {
                        "run_id": manifest["run_id"],
                        "started_at_utc": started_at,
                        "status": "running",
                        "workers": workers,
                        "scenario_results": results,
                        "source_integrity_before_run": source_integrity,
                        "validation": report,
                    },
                )
        report = validate_tree(run_dir, manifest)
        source_integrity_after = verify_inputs(manifest, run_dir)
        if report["passed"] and manifest["comparison"]["score_enabled"]:
            scorer_result = run_official_scorer(run_dir, manifest)
            append_event(
                events_path,
                {"time": utc_now(), "event": "official_scoring_completed", **scorer_result},
            )
    except Exception as exc:
        infrastructure_error = repr(exc)
    finally:
        report = validate_tree(run_dir, manifest)
        final_status = {
            "run_id": manifest["run_id"],
            "started_at_utc": started_at,
            "finished_at_utc": utc_now(),
            "status": (
                "completed"
                if report["passed"]
                and infrastructure_error is None
                and (not manifest["comparison"]["score_enabled"] or scorer_result is not None)
                else "incomplete"
            ),
            "workers": workers,
            "source_integrity_before_run": source_integrity,
            "source_integrity_after_run": source_integrity_after,
            "infrastructure_error": infrastructure_error,
            "scenario_results": results,
            "scorer": scorer_result,
            "validation": report,
        }
        atomic_json(status_path, final_status)
        atomic_json(
            run_dir / "execution/validation.json",
            {
                "validated_at_utc": utc_now(),
                "source_integrity_before_run": source_integrity,
                "source_integrity_after_run": source_integrity_after,
                "validation": report,
            },
        )
        lock.unlink(missing_ok=True)

    print(json.dumps(final_status, indent=2, ensure_ascii=False), flush=True)
    return 0 if final_status["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
