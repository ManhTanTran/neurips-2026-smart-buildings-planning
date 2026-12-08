"""Run the frozen P2.2 reference policies, resumably by exact scenario pair."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from validate_reference import (
    DEFAULT_MANIFEST,
    DEFAULT_RUN_DIR,
    FROZEN_MANIFEST_SHA256,
    sha256,
    validate_tree,
)


ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
EVENT_LOCK = threading.Lock()


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def append_event(path: Path, event: dict[str, Any]) -> None:
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with EVENT_LOCK:
        with path.open("a", encoding="utf-8") as stream:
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


def verify_frozen_inputs(manifest: dict[str, Any]) -> dict[str, Any]:
    expected_commit = manifest["provenance"]["starter_kit_commit"]
    actual_commit = git_output("rev-parse", "HEAD")
    if actual_commit != expected_commit:
        raise RuntimeError(f"starter-kit HEAD {actual_commit} != frozen {expected_commit}")
    status = git_output("status", "--porcelain")
    if status:
        raise RuntimeError(f"starter-kit working tree is dirty:\n{status}")

    hashes: dict[str, str] = {}
    for relative, expected_hash in manifest["provenance"]["source_sha256"].items():
        path = STARTER / relative
        if not path.is_file():
            raise RuntimeError(f"Missing frozen file: {path}")
        actual_hash = sha256(path)
        if actual_hash != expected_hash:
            raise RuntimeError(f"Frozen source hash mismatch: {relative}")
        hashes[relative] = actual_hash

    scenarios_dir = STARTER / "smart_buildings" / "training_scenarios"
    if not scenarios_dir.is_dir():
        raise RuntimeError(f"Training scenarios directory is missing: {scenarios_dir}")
    return {
        "head": actual_commit,
        "working_tree_clean": True,
        "source_sha256": hashes,
    }


def pair_status(
    root: Path,
    building: str,
    weather: str,
    policies: list[str],
    steps: int,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    scenario_dir = root / building / weather
    for policy in policies:
        validate_episode(
            scenario_dir / policy,
            policy,
            steps,
            errors,
        )
    return not errors, errors


def validate_episode(
    episode_dir: Path, policy: str, steps: int, errors: list[str]
) -> None:
    from validate_reference import validate_episode as check_episode

    check_episode(episode_dir, policy, steps, errors)


def acquire_lock(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(20):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                old = json.loads(path.read_text(encoding="utf-8"))
                old_pid = int(old["pid"])
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                if attempt < 19:
                    time.sleep(0.1)
                    continue
                path.unlink(missing_ok=True)
                continue
            try:
                os.kill(old_pid, 0)
            except OSError:
                path.unlink(missing_ok=True)
                continue
            raise RuntimeError(f"Another baseline runner appears active (PID {old_pid})")
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"pid": os.getpid(), "started_at": utc_now()}, stream)
        return
    raise RuntimeError(f"Could not acquire runner lock: {path}")


def move_preserving(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite preserved data: {destination}")
    shutil.move(str(source), str(destination))


def estimate_runtime_from_pilot(
    run_dir: Path, workers: int, expected_episode_count: int
) -> dict[str, Any] | None:
    pilot_report = (
        run_dir.with_name(run_dir.name + "-pilot") / "execution" / "pilot_execution.json"
    )
    if not pilot_report.is_file():
        return None
    try:
        data = json.loads(pilot_report.read_text(encoding="utf-8"))
        episodes = list(data["episodes"].values())
        runtimes = [float(item["wall_seconds"]) for item in episodes]
        if not data.get("all_success") or not runtimes:
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    mean_episode_seconds = sum(runtimes) / len(runtimes)
    serial_seconds = mean_episode_seconds * expected_episode_count
    return {
        "source": str(pilot_report),
        "pilot_episode_count": len(runtimes),
        "pilot_mean_wall_seconds_per_episode": round(mean_episode_seconds, 2),
        "expected_episode_count": expected_episode_count,
        "estimated_serial_seconds": round(serial_seconds, 2),
        "workers": workers,
        "ideal_parallel_seconds": round(serial_seconds / workers, 2),
        "assumption": "ideal worker scaling; excludes queue, plotting variance, and interruption overhead",
    }


def run_pair(
    building: str,
    weather: str,
    policies: list[str],
    steps: int,
    run_dir: Path,
    manifest: dict[str, Any],
    uv: str,
    events_path: Path,
) -> dict[str, Any]:
    scenario_key = f"{building}/{weather}"
    final_pair = run_dir / building / weather
    valid, existing_errors = pair_status(
        run_dir, building, weather, policies, steps
    )
    if valid:
        event = {
            "time": utc_now(),
            "event": "skipped_valid_existing_pair",
            "scenario": scenario_key,
            "policies": policies,
        }
        append_event(events_path, event)
        return {"scenario": scenario_key, "status": "skipped_valid", "wall_seconds": 0}

    attempt = f"{dt.datetime.now().strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
    stage = run_dir / "_staging" / scenario_key.replace("/", "__") / attempt
    stage_results = stage / "results"
    log_path = run_dir / "execution" / "logs" / f"{scenario_key.replace('/', '__')}__{attempt}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    event_base = {
        "time": utc_now(),
        "scenario": scenario_key,
        "policies": policies,
        "attempt": attempt,
        "stage_dir": str(stage),
        "log": str(log_path),
    }
    append_event(events_path, {**event_base, "event": "started"})

    command = [
        uv,
        "run",
        "--project",
        ".",
        "--python",
        str(manifest["environment"]["python_version"]),
        "--frozen",
        "--no-sync",
        "python",
        "-m",
        "smart_buildings.evaluate",
        "--policies",
        *policies,
        "--scenarios-dir",
        "smart_buildings/training_scenarios",
        "--results-dir",
        str(stage_results),
        "--buildings",
        building,
        "--weathers",
        weather,
        "--steps",
        str(steps),
    ]
    environment = os.environ.copy()
    environment["UV_PROJECT_ENVIRONMENT"] = str(
        Path(tempfile.gettempdir()) / "smart-buildings-baseline-ref-v1-env"
    )
    started = dt.datetime.now(dt.timezone.utc)
    try:
        with log_path.open("w", encoding="utf-8") as log:
            log.write("COMMAND: " + subprocess.list2cmdline(command) + "\n")
            log.write(f"STARTED_UTC: {started.isoformat()}\n\n")
            log.flush()
            result = subprocess.run(
                command,
                cwd=STARTER,
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
            finished = dt.datetime.now(dt.timezone.utc)
            wall_seconds = (finished - started).total_seconds()
            log.write(f"\nEXIT_CODE: {result.returncode}\nFINISHED_UTC: {finished.isoformat()}\n")
    except Exception as exc:
        failure = {
            **event_base,
            "time": utc_now(),
            "event": "runner_exception",
            "error": repr(exc),
        }
        append_event(events_path, failure)
        return {
            "scenario": scenario_key,
            "status": "runner_error",
            "error": repr(exc),
            "stage_dir": str(stage),
            "log": str(log_path),
        }

    staged_valid, staged_errors = pair_status(
        stage_results, building, weather, policies, steps
    )
    if result.returncode != 0 or not staged_valid:
        failure = {
            **event_base,
            "time": utc_now(),
            "event": "failed",
            "exit_code": result.returncode,
            "wall_seconds": wall_seconds,
            "existing_pair_errors": existing_errors,
            "staged_pair_errors": staged_errors,
        }
        append_event(events_path, failure)
        return {
            "scenario": scenario_key,
            "status": "failed",
            "exit_code": result.returncode,
            "wall_seconds": wall_seconds,
            "stage_dir": str(stage),
            "log": str(log_path),
            "errors": staged_errors or existing_errors,
        }

    if final_pair.exists():
        quarantine = (
            run_dir
            / "execution"
            / "quarantine"
            / scenario_key.replace("/", "__")
            / f"prior-{attempt}"
        )
        move_preserving(final_pair, quarantine)
    staged_pair = stage_results / building / weather
    final_pair.parent.mkdir(parents=True, exist_ok=True)
    move_preserving(staged_pair, final_pair)
    event = {
        **event_base,
        "time": utc_now(),
        "event": "completed_and_promoted",
        "exit_code": result.returncode,
        "wall_seconds": wall_seconds,
        "steps_per_episode": steps,
        "episode_count": len(policies),
    }
    append_event(events_path, event)
    return {
        "scenario": scenario_key,
        "status": "completed",
        "wall_seconds": wall_seconds,
        "log": str(log_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--uv", default="uv")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--plan-only",
        action="store_true",
        help="Verify frozen inputs and print exact pair/policy count without evaluating.",
    )
    args = parser.parse_args()
    if not 1 <= args.workers <= 4:
        parser.error("--workers must be between 1 and 4")

    manifest_path = args.manifest.resolve()
    run_dir = args.run_dir.resolve()
    actual_manifest_sha = sha256(manifest_path)
    if actual_manifest_sha != FROZEN_MANIFEST_SHA256:
        raise RuntimeError(
            "Refusing to run because the frozen manifest SHA-256 changed: "
            f"{actual_manifest_sha}"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if run_dir != (ROOT / manifest["outputs"]["results_dir"]).resolve():
        parser.error("P2.2 runner only writes to the results_dir frozen in the manifest")
    expected_steps = int(manifest["simulation"]["steps_per_scenario"])
    policies = list(manifest["policies"]["run_together"])
    scenario_keys = list(manifest["dataset"]["scenario_keys"])
    if args.plan_only:
        source_integrity = verify_frozen_inputs(manifest)
        print(
            json.dumps(
                {
                    "run_id": manifest["run_id"],
                    "manifest_sha256": sha256(manifest_path),
                    "scenario_keys": scenario_keys,
                    "scenario_count": len(scenario_keys),
                    "policies": policies,
                    "policy_count": len(policies),
                    "steps_per_episode": expected_steps,
                    "expected_episode_count": len(scenario_keys) * len(policies),
                    "workers": args.workers,
                    "source_integrity": source_integrity,
                    "evaluated": False,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    lock_path = run_dir / "execution" / ".runner.lock"
    acquire_lock(lock_path)
    started_at = utc_now()
    results: list[dict[str, Any]] = []
    infrastructure_error: str | None = None
    events_path = run_dir / "execution" / "events.jsonl"
    runtime_estimate = estimate_runtime_from_pilot(
        run_dir, args.workers, len(scenario_keys) * len(policies)
    )

    try:
        source_integrity = verify_frozen_inputs(manifest)
        initial_validation = validate_tree(run_dir, manifest_path)
        atomic_json(
            run_dir / "execution" / "status.json",
            {
                "run_id": manifest["run_id"],
                "started_at_utc": started_at,
                "status": "running",
                "workers": args.workers,
                "pilot_runtime_estimate": runtime_estimate,
                "expected_episode_count": len(scenario_keys) * len(policies),
                "completed_episode_count": initial_validation[
                    "completed_episode_count"
                ],
                "validation": initial_validation,
                "source_integrity_before_run": source_integrity,
            },
        )
        append_event(
            events_path,
            {
                "time": utc_now(),
                "event": "run_started_or_resumed",
                "run_id": manifest["run_id"],
                "workers": args.workers,
                "scenario_count": len(scenario_keys),
                "policy_count": len(policies),
                "steps_per_episode": expected_steps,
                "manifest_sha256": sha256(manifest_path),
                "source_integrity": source_integrity,
                "pilot_runtime_estimate": runtime_estimate,
            },
        )
        futures = []
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            for key in scenario_keys:
                building, weather = key.split("/", 1)
                futures.append(
                    executor.submit(
                        run_pair,
                        building,
                        weather,
                        policies,
                        expected_steps,
                        run_dir,
                        manifest,
                        args.uv,
                        events_path,
                    )
                )
            for future in as_completed(futures):
                try:
                    result = future.result()
                except Exception as exc:  # preserve other scenario work and report the failure
                    result = {"status": "runner_error", "error": repr(exc)}
                results.append(result)
                print(json.dumps(result, ensure_ascii=False), flush=True)
                current_validation = validate_tree(run_dir, manifest_path)
                atomic_json(
                    run_dir / "execution" / "status.json",
                    {
                        "run_id": manifest["run_id"],
                        "started_at_utc": started_at,
                        "status": "running",
                        "workers": args.workers,
                        "pilot_runtime_estimate": runtime_estimate,
                        "expected_episode_count": len(scenario_keys) * len(policies),
                        "scenario_group_results": results,
                        "validation": current_validation,
                        "source_integrity_before_run": source_integrity,
                    },
                )
    except Exception as exc:
        infrastructure_error = repr(exc)
    finally:
        finished_at = utc_now()
        report = validate_tree(run_dir, manifest_path)
        status = {
            "run_id": manifest["run_id"],
            "started_at_utc": started_at,
            "finished_at_utc": finished_at,
            "status": (
                "completed"
                if report["passed"] and infrastructure_error is None
                else "incomplete"
            ),
            "workers": args.workers,
            "pilot_runtime_estimate": runtime_estimate,
            "source_integrity_before_run": locals().get("source_integrity"),
            "infrastructure_error": infrastructure_error,
            "scenario_group_results": results,
            "validation": report,
        }
        atomic_json(run_dir / "execution" / "status.json", status)
        lock_path.unlink(missing_ok=True)

    print(json.dumps(status, indent=2, ensure_ascii=False))
    return 0 if status["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
