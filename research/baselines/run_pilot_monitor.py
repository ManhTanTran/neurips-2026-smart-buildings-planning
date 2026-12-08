"""Run and resource-monitor two manifest-selected full-horizon pilot episodes."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from ctypes import (
    POINTER,
    Structure,
    byref,
    c_long,
    c_size_t,
    c_uint32,
    c_uint64,
    c_wchar,
    c_void_p,
    sizeof,
    windll,
)
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
RUN_DIR = ROOT / "experiments" / "baselines" / "baseline-reference-30x8640-v1-pilot"
MANIFEST = ROOT / "experiments" / "baselines" / "baseline-reference-30x8640-v1" / "manifest.json"
ENV_DIR = Path(tempfile.gettempdir()) / "smart-buildings-baseline-ref-v1-env"
PYTHON = ENV_DIR / "Scripts" / "python.exe"
SAMPLE_SECONDS = 10


class FILETIME(Structure):
    _fields_ = [("low", c_uint32), ("high", c_uint32)]


class PROCESS_MEMORY_COUNTERS(Structure):
    _fields_ = [
        ("cb", c_uint32),
        ("PageFaultCount", c_uint32),
        ("PeakWorkingSetSize", c_size_t),
        ("WorkingSetSize", c_size_t),
        ("QuotaPeakPagedPoolUsage", c_size_t),
        ("QuotaPagedPoolUsage", c_size_t),
        ("QuotaPeakNonPagedPoolUsage", c_size_t),
        ("QuotaNonPagedPoolUsage", c_size_t),
        ("PagefileUsage", c_size_t),
        ("PeakPagefileUsage", c_size_t),
    ]


class MEMORYSTATUSEX(Structure):
    _fields_ = [
        ("dwLength", c_uint32),
        ("dwMemoryLoad", c_uint32),
        ("ullTotalPhys", c_uint64),
        ("ullAvailPhys", c_uint64),
        ("ullTotalPageFile", c_uint64),
        ("ullAvailPageFile", c_uint64),
        ("ullTotalVirtual", c_uint64),
        ("ullAvailVirtual", c_uint64),
        ("ullAvailExtendedVirtual", c_uint64),
    ]


class PROCESSENTRY32W(Structure):
    _fields_ = [
        ("dwSize", c_uint32),
        ("cntUsage", c_uint32),
        ("th32ProcessID", c_uint32),
        ("th32DefaultHeapID", c_void_p),
        ("th32ModuleID", c_uint32),
        ("cntThreads", c_uint32),
        ("th32ParentProcessID", c_uint32),
        ("pcPriClassBase", c_long),
        ("dwFlags", c_uint32),
        ("szExeFile", c_wchar * 260),
    ]


kernel32 = windll.kernel32
psapi = windll.psapi
kernel32.OpenProcess.argtypes = [c_uint32, c_uint32, c_uint32]
kernel32.OpenProcess.restype = c_void_p
kernel32.CloseHandle.argtypes = [c_void_p]
kernel32.CloseHandle.restype = c_uint32
kernel32.GetProcessTimes.argtypes = [
    c_void_p,
    POINTER(FILETIME),
    POINTER(FILETIME),
    POINTER(FILETIME),
    POINTER(FILETIME),
]
kernel32.GetProcessTimes.restype = c_uint32
psapi.GetProcessMemoryInfo.argtypes = [c_void_p, POINTER(PROCESS_MEMORY_COUNTERS), c_uint32]
psapi.GetProcessMemoryInfo.restype = c_uint32
kernel32.GlobalMemoryStatusEx.argtypes = [POINTER(MEMORYSTATUSEX)]
kernel32.GlobalMemoryStatusEx.restype = c_uint32
kernel32.CreateToolhelp32Snapshot.argtypes = [c_uint32, c_uint32]
kernel32.CreateToolhelp32Snapshot.restype = c_void_p
kernel32.Process32FirstW.argtypes = [c_void_p, POINTER(PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = c_uint32
kernel32.Process32NextW.argtypes = [c_void_p, POINTER(PROCESSENTRY32W)]
kernel32.Process32NextW.restype = c_uint32


def filetime_seconds(value: FILETIME) -> float:
    ticks = (value.high << 32) | value.low
    return ticks / 10_000_000


def open_process_handle(pid: int) -> c_void_p | None:
    # PROCESS_QUERY_INFORMATION | PROCESS_VM_READ
    handle = kernel32.OpenProcess(0x0400 | 0x0010, 0, pid)
    return handle or None


def process_snapshot(handle: c_void_p | None) -> dict[str, float | None]:
    if handle is None:
        return {"cpu_seconds": None, "working_set_bytes": None, "peak_working_set_bytes": None}
    creation, exit_time, kernel_time, user_time = FILETIME(), FILETIME(), FILETIME(), FILETIME()
    cpu_seconds: float | None = None
    if kernel32.GetProcessTimes(
        handle, byref(creation), byref(exit_time), byref(kernel_time), byref(user_time)
    ):
        cpu_seconds = filetime_seconds(kernel_time) + filetime_seconds(user_time)
    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = sizeof(counters)
    working_set = peak_working_set = None
    if psapi.GetProcessMemoryInfo(handle, byref(counters), counters.cb):
        working_set = float(counters.WorkingSetSize)
        peak_working_set = float(counters.PeakWorkingSetSize)
    return {
        "cpu_seconds": cpu_seconds,
        "working_set_bytes": working_set,
        "peak_working_set_bytes": peak_working_set,
    }


def process_tree_pids(root_pid: int) -> set[int]:
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if not snapshot or snapshot == c_void_p(-1).value:
        return {root_pid}
    parents: dict[int, int] = {}
    entry = PROCESSENTRY32W()
    entry.dwSize = sizeof(entry)
    try:
        if kernel32.Process32FirstW(snapshot, byref(entry)):
            while True:
                parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                if not kernel32.Process32NextW(snapshot, byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)
    descendants = {root_pid}
    changed = True
    while changed:
        changed = False
        for pid, parent_pid in parents.items():
            if parent_pid in descendants and pid not in descendants:
                descendants.add(pid)
                changed = True
    return descendants


def tree_snapshot(root_pid: int, handles: dict[int, c_void_p]) -> dict[str, float | None]:
    for pid in process_tree_pids(root_pid):
        if pid not in handles:
            handle = open_process_handle(pid)
            if handle is not None:
                handles[pid] = handle
    snapshots = [process_snapshot(handle) for handle in handles.values()]
    cpu_values = [item["cpu_seconds"] for item in snapshots if item["cpu_seconds"] is not None]
    working_values = [
        item["working_set_bytes"]
        for item in snapshots
        if item["working_set_bytes"] is not None
    ]
    peak_values = [
        item["peak_working_set_bytes"]
        for item in snapshots
        if item["peak_working_set_bytes"] is not None
    ]
    return {
        "cpu_seconds": sum(float(value) for value in cpu_values) if cpu_values else None,
        "working_set_bytes": sum(float(value) for value in working_values) if working_values else None,
        "peak_working_set_bytes": sum(float(value) for value in peak_values) if peak_values else None,
    }


def system_memory() -> tuple[int | None, int | None]:
    status = MEMORYSTATUSEX()
    status.dwLength = sizeof(status)
    if not kernel32.GlobalMemoryStatusEx(byref(status)):
        return None, None
    return int(status.ullAvailPhys), int(status.ullTotalPhys)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def file_bytes(directory: Path) -> int:
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def main() -> int:
    if os.name != "nt":
        raise SystemExit("This monitor uses Windows process resource APIs.")
    if not PYTHON.is_file():
        raise SystemExit(f"Synced environment Python not found: {PYTHON}")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    scenario_keys = manifest["dataset"]["scenario_keys"]
    policies = {"cold": "bang_bang", "hot": "transfer"}
    pairs = {
        "cold": "building_train_1/fairbanks_1",
        "hot": "building_train_1/phoenix_5",
    }
    if any(pair not in scenario_keys for pair in pairs.values()):
        raise SystemExit("Pilot scenario is not present in the frozen manifest")

    execution_dir = RUN_DIR / "execution"
    logs_dir = execution_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    sample_path = execution_dir / "resource_samples.csv"
    results: dict[str, dict[str, Any]] = {}
    handles: dict[str, dict[int, c_void_p]] = {}
    processes: dict[str, subprocess.Popen[bytes]] = {}
    start_times: dict[str, float] = {}
    start_utc: dict[str, str] = {}
    peak_working_set: dict[str, int] = {key: 0 for key in pairs}
    last_snapshot: dict[str, dict[str, float | None]] = {}
    command_info: dict[str, list[str]] = {}
    env = os.environ.copy()
    env["UV_PROJECT_ENVIRONMENT"] = str(ENV_DIR)
    steps = int(manifest["simulation"]["steps_per_scenario"])
    overall_started_at = utc_now()

    for label, scenario in pairs.items():
        building, weather = scenario.split("/", 1)
        policy = policies[label]
        command = [
            str(PYTHON),
            "-m",
            "smart_buildings.evaluate",
            "--policies",
            policy,
            "--scenarios-dir",
            "smart_buildings/training_scenarios",
            "--results-dir",
            str(RUN_DIR),
            "--buildings",
            building,
            "--weathers",
            weather,
            "--steps",
            str(steps),
        ]
        command_info[label] = command
        log_path = logs_dir / f"{label}-{policy}-{building}-{weather}.log"
        log = log_path.open("wb")
        process = subprocess.Popen(
            command,
            cwd=STARTER,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        processes[label] = process
        start_times[label] = time.monotonic()
        start_utc[label] = utc_now()
        handles[label] = {}
        results[label] = {
            "scenario": scenario,
            "policy": policy,
            "pid": process.pid,
            "command": command,
            "log": str(log_path),
            "started_at_utc": start_utc[label],
        }
        # Keep the file handle associated with the process until it exits.
        setattr(process, "_p2_log_handle", log)

    started = time.monotonic()
    samples: list[dict[str, Any]] = []
    finish_times: dict[str, float] = {}
    while True:
        now = time.monotonic()
        for label, process in processes.items():
            if process.poll() is not None and label not in finish_times:
                finish_times[label] = now
        if len(finish_times) == len(processes):
            break
        free_memory, total_memory = system_memory()
        sample: dict[str, Any] = {
            "time_utc": utc_now(),
            "elapsed_seconds": round(now - started, 1),
            "free_physical_bytes": free_memory,
            "total_physical_bytes": total_memory,
        }
        for label, process in processes.items():
            snapshot = tree_snapshot(process.pid, handles[label])
            last_snapshot[label] = snapshot
            if snapshot["peak_working_set_bytes"] is not None:
                peak_working_set[label] = max(
                    peak_working_set[label], int(snapshot["peak_working_set_bytes"])
                )
            sample[f"{label}_pid"] = process.pid
            sample[f"{label}_cpu_seconds"] = snapshot["cpu_seconds"]
            sample[f"{label}_working_set_bytes"] = snapshot["working_set_bytes"]
            sample[f"{label}_peak_working_set_bytes"] = snapshot[
                "peak_working_set_bytes"
            ]
        samples.append(sample)
        with sample_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(samples[0]))
            writer.writeheader()
            writer.writerows(samples)
        time.sleep(SAMPLE_SECONDS)

    finished = max(finish_times.values(), default=time.monotonic())
    finish_utc = utc_now()
    for label, process in processes.items():
        final_snapshot = tree_snapshot(process.pid, handles[label])
        snapshot = final_snapshot if final_snapshot["cpu_seconds"] is not None else last_snapshot.get(label, {})
        cpu_seconds = snapshot.get("cpu_seconds")
        wall_seconds = finish_times.get(label, finished) - start_times[label]
        if snapshot.get("peak_working_set_bytes") is not None:
            peak_working_set[label] = max(
                peak_working_set[label], int(snapshot["peak_working_set_bytes"])
            )
        results[label].update(
            {
                "finished_at_utc": finish_utc,
                "exit_code": process.returncode,
                "wall_seconds": round(wall_seconds, 2),
                "cpu_seconds": round(float(cpu_seconds), 2) if cpu_seconds is not None else None,
                "cpu_utilization_one_core_percent": (
                    round(100 * float(cpu_seconds) / wall_seconds, 2)
                    if cpu_seconds is not None and wall_seconds > 0
                    else None
                ),
                "peak_working_set_mb": round(peak_working_set[label] / (1024**2), 2),
                "output_bytes": file_bytes(RUN_DIR / results[label]["scenario"].split("/", 1)[0] / results[label]["scenario"].split("/", 1)[1] / results[label]["policy"]),
                "steps": steps if process.returncode == 0 else None,
            }
        )
        for handle in handles[label].values():
            kernel32.CloseHandle(handle)
        getattr(process, "_p2_log_handle").close()

    total_wall = finished - started
    total_cpu = sum(float(item.get("cpu_seconds") or 0) for item in results.values())
    logical_cpus = os.cpu_count() or 1
    aggregate_free = [
        int(sample["free_physical_bytes"])
        for sample in samples
        if sample["free_physical_bytes"] is not None
    ]
    report = {
        "run_id": manifest["run_id"],
        "kind": "full_horizon_pilot_not_official_benchmark",
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "started_at_utc": overall_started_at,
        "finished_at_utc": finish_utc,
        "makespan_seconds": round(total_wall, 2),
        "logical_cpu_count": logical_cpus,
        "aggregate_cpu_utilization_all_logical_percent": (
            round(100 * total_cpu / (total_wall * logical_cpus), 2) if total_wall > 0 else None
        ),
        "minimum_free_physical_memory_mb": (
            round(min(aggregate_free) / (1024**2), 2) if aggregate_free else None
        ),
        "sample_interval_seconds": SAMPLE_SECONDS,
        "episodes": results,
        "all_success": all(item["exit_code"] == 0 for item in results.values()),
        "official_scorer_run": False,
        "hidden_test_data_used": False,
        "resource_samples_csv": str(sample_path),
    }
    report_path = execution_dir / "pilot_execution.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["all_success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
