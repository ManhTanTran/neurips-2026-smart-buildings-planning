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

from research.t9.t9 import CASES, FIELDS, ROOT, RUN, STARTS, save
from research.checkpoints import checkpoints, digest

checkpoint, restore = checkpoints("t9")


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
    return max(1, min(len(os.sched_getaffinity(0)), available // 3_000_000_000))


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
                args = [sys.executable, "-B", "-u", "-m", "research.t9.t9", *job]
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
    rows, traces, keys = [], [], []
    for case in CASES:
        for start in STARTS:
            path = RUN / case / f"night_{start}.json"
            if not path.exists():
                continue
            night = json.loads(path.read_text(encoding="utf8"))
            arms = night["arms"]
            if set(arms) != set("012345") or len({a["occupancy_sha"] for a in arms.values()}) != 1:
                raise ValueError(f"Biên nhận không đủ sáu mức cùng occupancy_sha: {path}.")
            for level in range(6):
                arm = arms[str(level)]
                baseline = arms["0"]["labels"]
                trace = np.asarray(arm["trace"])
                future = {f"sau_oat_h{h:02}_k": value for h, value in enumerate(trace[:, -1])}
                rows.append(dict(case=case, start_step=start, level=level, **night["features"],
                                 occupancy_sha=arm["occupancy_sha"], **arm["labels"],
                                 **{"delta_"+k: v-baseline[k] for k, v in arm["labels"].items()}, **future))
                keys.append((case, str(start), str(level)))
                traces.append(trace)
    with (output / "t9_nights.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        if rows:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    complete = [c for c in CASES if (RUN/c/"done.json").exists()]
    baseline = [json.loads((RUN/c/"done.json").read_text())["hourly"] for c in complete]
    np.savez_compressed(output / "t9_k1_traces.npz", keys=np.asarray(keys).reshape(-1, 3),
                        fields=FIELDS, baseline_cases=complete, baseline_hourly=np.asarray(baseline).reshape(-1, 216, len(FIELDS)),
                        hourly=np.asarray(traces).reshape(-1, 35, len(FIELDS)))
    return len(rows)


def main():
    output = Path("/kaggle/working")
    if not output.is_dir():
        raise RuntimeError("Cần notebook Kaggle CPU.")
    manifest = digest(ROOT / "t9_bundle_manifest.json")
    deadline = float(os.environ["T9_DEADLINE"])
    source = os.environ.get("T9_CHECKPOINT")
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
        for task in ("smoke", "parity", "fork"):
            batch([(task, CASES[0])], 1, deadline, snapshot)
        jobs = [("case", c) for c in CASES if not (RUN/c/"done.json").exists()]
        batch(jobs, worker_limit(), deadline, snapshot)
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
        save(output/"t9_k1_result.json", dict(status=status, rows=rows, completed_cases=len(list(RUN.rglob("done.json"))),
             checks=checks, seed=72001, manifest_sha256=manifest, checkpoint_sha256=digest(output/"t9_k1_checkpoint.zip")))
        print(status, f"Đã lưu {rows}/432 dòng.", flush=True)


if __name__ == "__main__":
    main()
