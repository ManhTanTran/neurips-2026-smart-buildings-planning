"""Orchestrate the resumable, grouped HVAC transition-data collection."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
RUN_DIR = ROOT / "experiments/model/dynamics-p6-v1"
DATA_DIR = RUN_DIR / "transitions"
EVENT_LOCK = threading.Lock()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def append_event(value: dict[str, Any]) -> None:
    path = RUN_DIR / "execution/events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    with EVENT_LOCK, path.open("a", encoding="utf-8") as stream:
        stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())


def scenario_policy_map() -> list[dict[str, str]]:
    result_path = ROOT / "experiments/tuning/hybrid-p5-v1/finalist_results.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    scenarios = result["finalists"][0]["scenario_results"]
    buildings = sorted({row["scenario"].split("/", 1)[0] for row in scenarios})
    stations = ["atlanta", "denver", "fairbanks", "phoenix", "singapore"]
    building_index = {name: index for index, name in enumerate(buildings)}
    station_index = {name: index for index, name in enumerate(stations)}
    assigned: list[dict[str, str]] = []
    for row in scenarios:
        building, weather = row["scenario"].split("/", 1)
        station = weather.rsplit("_", 1)[0]
        if station not in station_index:
            raise ValueError(f"Weather station ngoài tập đã định trước: {station}")
        parity = (building_index[building] + station_index[station]) % 2
        assigned.append(
            {
                "building": building,
                "weather": weather,
                "policy": "hybrid_p5_selected" if parity == 0 else "pid_water",
            }
        )
    assigned.sort(key=lambda row: (row["building"], row["weather"]))
    if len(assigned) != 30 or len({(x["building"], x["weather"]) for x in assigned}) != 30:
        raise ValueError("P5 finalist manifest không chứa đúng 30 scenario khác nhau.")
    if sum(x["policy"] == "hybrid_p5_selected" for x in assigned) != 15:
        raise ValueError("Policy mixture phải cân bằng 15/15.")
    return assigned


def make_manifest(steps: int) -> dict[str, Any]:
    p5_results = ROOT / "experiments/tuning/hybrid-p5-v1/finalist_results.json"
    selected = ROOT / "configs/controllers/hybrid-p5-v1-selected.yaml"
    collector = ROOT / "research/model/collect_transitions.py"
    protocol = {
        "schema_version": 1,
        "run_id": "dynamics-p6-v1",
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "status": "prepared",
        "source": "Official simulator; P5/PID controlled policy mixture",
        "starter_kit_commit": subprocess.run(
            ["git", "-C", str(STARTER), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "steps_per_scenario": steps,
        "scenario_count": 30,
        "expected_episodes": 30,
        "policy_mix": {"hybrid_p5_selected": 15, "pid_water": 15},
        "grouped_validation": {
            "leave_building_out": {
                "held_out_building": "building_train_8",
                "scenario_count": 5,
            },
            "leave_weather_station_out": {
                "held_out_station": "singapore",
                "scenario_count": 6,
            },
            "rule": "No scenario in a held-out building/station group is used for model fitting.",
        },
        "sampling": "Record every 5-minute transition; modeling script downsamples only the training rows with a deterministic stride.",
        "scenarios": scenario_policy_map(),
        "provenance_sha256": {
            "p5_finalist_results": sha256(p5_results),
            "selected_controller_config": sha256(selected),
            "collector_source": sha256(collector),
        },
        "hidden_evaluation_used": False,
    }
    return protocol


def episode_valid(item: dict[str, str], steps: int) -> bool:
    building, weather = item["building"], item["weather"]
    output = DATA_DIR / building / f"{weather}.npz"
    metadata = output.with_suffix(".json")
    if not output.is_file() or not metadata.is_file():
        return False
    try:
        details = json.loads(metadata.read_text(encoding="utf-8"))
        if details["scenario"] != f"{building}/{weather}" or details["policy"] != item["policy"]:
            return False
        if details["steps"] != steps or details["dataset_sha256"] != sha256(output):
            return False
        import numpy as np

        with np.load(output, allow_pickle=False) as data:
            return (
                data["obs"].shape[0] == steps + 1
                and data["continuous_action"].shape[0] == steps
                and data["discrete_action"].shape[0] == steps
                and data["reward"].shape[0] == steps
            )
    except (OSError, KeyError, ValueError, json.JSONDecodeError):
        return False


def run_episode(item: dict[str, str], steps: int) -> dict[str, Any]:
    building, weather, policy = item["building"], item["weather"], item["policy"]
    output = DATA_DIR / building / f"{weather}.npz"
    if episode_valid(item, steps):
        return {"scenario": f"{building}/{weather}", "status": "skipped_valid"}

    attempt = f"{dt.datetime.now().strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
    log_path = RUN_DIR / "execution/logs" / f"{building}__{weather}__{attempt}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(ROOT / "research/model/collect_transitions.py"),
        "--building",
        building,
        "--weather",
        weather,
        "--policy",
        policy,
        "--steps",
        str(steps),
        "--output",
        str(output.resolve()),
    ]
    started = time.perf_counter()
    append_event(
        {
            "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "event": "started",
            "scenario": f"{building}/{weather}",
            "policy": policy,
            "attempt": attempt,
            "log": str(log_path.relative_to(ROOT)),
        }
    )
    environment = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "MPLBACKEND": "Agg",
    }
    with log_path.open("w", encoding="utf-8") as stream:
        stream.write("COMMAND: " + subprocess.list2cmdline(command) + "\n")
        completed = subprocess.run(
            command,
            cwd=STARTER,
            env=environment,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
        )
    elapsed = time.perf_counter() - started
    status = "completed" if completed.returncode == 0 and episode_valid(item, steps) else "failed"
    result = {
        "scenario": f"{building}/{weather}",
        "policy": policy,
        "status": status,
        "return_code": completed.returncode,
        "wall_seconds": round(elapsed, 3),
        "log": str(log_path.relative_to(ROOT)),
    }
    append_event(
        {
            "time_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "event": status,
            **result,
        }
    )
    if status != "completed":
        raise RuntimeError(f"Collector thất bại {building}/{weather}; xem {log_path}")
    print(
        f"Hoàn tất {building}/{weather} ({policy}) sau {elapsed / 60:.1f} phút.",
        flush=True,
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy bộ thu thập transition resumable.")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--steps", type=int, default=8640)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.workers < 1:
        raise ValueError("--workers phải ít nhất là 1.")
    if args.smoke:
        raise ValueError("Smoke chạy bằng collect_transitions.py; không tạo manifest full.")

    RUN_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = RUN_DIR / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("steps_per_scenario") != args.steps:
            raise RuntimeError("Manifest đã freeze với horizon khác.")
    else:
        manifest = make_manifest(args.steps)
        atomic_json(manifest_path, manifest)
        (RUN_DIR / "manifest.sha256").write_text(
            sha256(manifest_path) + "  manifest.json\n", encoding="ascii"
        )

    todo = [item for item in manifest["scenarios"] if not episode_valid(item, args.steps)]
    status_path = RUN_DIR / "execution/status.json"
    atomic_json(
        status_path,
        {
            "status": "running",
            "started_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "expected_episodes": len(manifest["scenarios"]),
            "completed_before_resume": len(manifest["scenarios"]) - len(todo),
            "remaining_at_start": len(todo),
            "workers": args.workers,
        },
    )
    print(
        f"Bắt đầu thu transition P6: {len(todo)}/{len(manifest['scenarios'])} episode còn lại, "
        f"{args.workers} workers.",
        flush=True,
    )
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_episode, item, args.steps): item for item in todo}
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
            valid_count = sum(episode_valid(item, args.steps) for item in manifest["scenarios"])
            atomic_json(
                status_path,
                {
                    "status": "running",
                    "updated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "expected_episodes": len(manifest["scenarios"]),
                    "completed_episodes": valid_count,
                    "remaining_episodes": len(manifest["scenarios"]) - valid_count,
                    "workers": args.workers,
                },
            )

    errors = [item for item in manifest["scenarios"] if not episode_valid(item, args.steps)]
    if errors:
        raise RuntimeError(f"Thiếu hoặc sai {len(errors)} episode: {errors[:3]}")
    manifest["status"] = "complete"
    manifest["completed_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    manifest["completed_episode_count"] = len(manifest["scenarios"])
    atomic_json(manifest_path, manifest)
    (RUN_DIR / "manifest.sha256").write_text(
        sha256(manifest_path) + "  manifest.json\n", encoding="ascii"
    )
    atomic_json(
        status_path,
        {
            "status": "complete",
            "completed_at_utc": manifest["completed_at_utc"],
            "expected_episodes": len(manifest["scenarios"]),
            "completed_episodes": len(manifest["scenarios"]),
            "failed_episodes": 0,
            "newly_completed": len(results),
            "workers": args.workers,
        },
    )
    print("Đã thu và xác thực đủ 30 episode transition.", flush=True)


if __name__ == "__main__":
    main()
