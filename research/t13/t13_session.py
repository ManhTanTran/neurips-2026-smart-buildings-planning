"""Điều phối K1 trên Kaggle và kết xuất các đêm đã đối chiếu."""
import csv
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import numpy as np

from research.t13.t13 import CASES, ROOT, RUN, STARTS, save, verify_night, reference
from research.checkpoints import checkpoints, digest

checkpoint, restore = checkpoints("t13")


def worker_limit():
    lines = Path("/proc/meminfo").read_text().splitlines()
    available = int(next(line.split()[1] for line in lines if line.startswith("MemAvailable:"))) * 1024
    for limit, usage in (("memory.max", "memory.current"),
                         ("memory/memory.limit_in_bytes", "memory/memory.usage_in_bytes")):
        base = Path("/sys/fs/cgroup")
        if (base/limit).is_file() and (base/usage).is_file():
            value = (base/limit).read_text().strip()
            if value.isdigit():
                available = min(available, int(value) - int((base/usage).read_text()))
    count = min(len(os.sched_getaffinity(0)), available // 3_000_000_000)
    if count < 1:
        raise RuntimeError("RAM trống dưới 3 GB.")
    return count


def batch(jobs, workers, deadline, snapshot):
    jobs = list(reversed(jobs))
    active = {}
    try:
        while active or jobs:
            if time.time() >= deadline:
                raise TimeoutError("Đã đến giới hạn 8 giờ.")
            while jobs and len(active) < workers:
                job = jobs.pop()
                print("Đang chạy", *job, flush=True)
                args = [sys.executable, "-B", "-u", "-m", "research.t13.t13", *job]
                active[subprocess.Popen(args, start_new_session=True)] = job
            for proc, job in list(active.items()):
                code = proc.poll()
                if code is None:
                    continue
                if code:
                    err = ROOT / "worker_errors" / f"{proc.pid}.json"
                    detail = err.read_text(encoding="utf8") if err.exists() else f"mã thoát {code}"
                    raise RuntimeError(f"Lượt {job} thất bại: {detail}")
                del active[proc]
            snapshot()
            time.sleep(0.5)
    finally:
        for proc in active:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for proc in active:
            proc.wait()


def export(output):
    rows, rooms = [], []
    for case in CASES:
        for start in STARTS:
            path = RUN/case/f"night_{start}.json"
            if not path.exists():
                continue
            night = json.loads(path.read_text(encoding="utf8"))
            arms = night["arms"]
            verify_night(case, start, arms)
            for key, arm in sorted(arms.items()):
                branch = "N"+key
                rows.append(dict(case=case, start_step=start, branch=branch,
                                 occupancy_sha=arm["occupancy_sha"], action_sha=arm["action_sha"],
                                 fallbacks=arm["fallbacks"], **arm["labels"]))
                for j, zone in enumerate(night["zones"]):
                    rooms.append((case, start, branch, zone, arm["forecast_kwh"][j],
                                  arms["0"]["actual_kwh"][j], arm["actual_kwh"][j],
                                  arm["stored_kwh"][j], arm["min_k"][j], arm["selected"][j]))
    dtype = [("case","U64"), ("start_step","i4"), ("branch","U2"), ("zone","U64"),
             ("forecast_kwh","f8"), ("truth_n0_kwh","f8"), ("actual_kwh","f8"),
             ("stored_kwh","f8"), ("min_before_06_k","f8"), ("selected_steps","i4")]
    np.savez_compressed(output/"t13_rooms.npz", rooms=np.array(rooms, dtype=dtype))
    with (output/"t13_nights.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        if rows:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return len(rows)


def main():
    output = Path("/kaggle/working")
    if not output.is_dir():
        raise RuntimeError("Cần notebook Kaggle CPU.")
    manifest = digest(ROOT / "t13_bundle_manifest.json")
    deadline = float(os.environ["T13_DEADLINE"])
    source = os.environ.get("T13_CHECKPOINT")
    last = None

    def snapshot():
        nonlocal last
        current = frozenset(RUN.rglob("*.json"))
        if current != last:
            checkpoint(RUN, output, manifest)
            last = current

    status = "hoàn tất"
    try:
        if source:
            restore(Path(source), RUN, manifest)
        workers = worker_limit()
        for task in ("smoke", "parity", "fork"):
            batch([(task, CASES[0])], 1, deadline, snapshot)
        jobs = [("case", c) for c in CASES if not (RUN/c/"v6.json").exists()]
        batch(jobs, workers, deadline, snapshot)
        jobs = [("control", c) for c in CASES if not (RUN/c/"done.json").exists()]
        batch(jobs, workers, deadline, snapshot)
        if len(list(RUN.rglob("night_*.json"))) != len(CASES)*len(STARTS):
            raise ValueError("Thiếu biên nhận đêm sau khi chạy hết các ca.")
    except TimeoutError as exc:
        status = f"cần chạy tiếp: {exc}"
    except BaseException as exc:
        status = f"lỗi: {exc}"
        raise
    finally:
        snapshot()
        rows = export(output)
        checks = {name: json.loads((RUN/f"{name}.json").read_text(encoding="utf8"))
                  for name in ("smoke", "parity", "fork_check") if (RUN/f"{name}.json").exists()}
        controls = {c:json.loads((RUN/c/"done.json").read_text()) for c in CASES if (RUN/c/"done.json").exists()}
        save(output/"t13_k1_result.json", dict(status=status, rows=rows, completed_cases=len(list(RUN.rglob("done.json"))),
             checks=checks, closed_loop=controls, t9=reference() if status == "hoàn tất" else None, seed=72001, manifest_sha256=manifest, checkpoint_sha256=digest(output/"t13_k1_checkpoint.zip")))
        print(status, f"Đã lưu {rows}/288 dòng.", flush=True)


if __name__ == "__main__":
    main()



