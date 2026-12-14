"""Điều phối các lượt T8 độc lập trong notebook CPU Kaggle."""

import os
from pathlib import Path
import subprocess
import sys
import time

from research.energy import breakdown
from research.t8.t8 import CONFIRM, ROOT, RUN, SCREEN, SEED, V6Policy, config_for, rollout, trace_path
from research.checkpoints import checkpoints, digest, write_atomic, write_json
from research.t8.t8_report import assess, markdown

checkpoint, restore = checkpoints("t8")


def worker_limit():
    info = Path("/proc/meminfo").read_text().splitlines()
    available = int(next(row.split()[1] for row in info if row.startswith("MemAvailable:"))) * 1024
    for limit, usage in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                         ("/sys/fs/cgroup/memory/memory.limit_in_bytes",
                          "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
        if Path(limit).is_file() and Path(usage).is_file():
            raw = Path(limit).read_text().strip()
            if raw.isdigit():
                available = min(available, int(raw) - int(Path(usage).read_text()))
    return max(1, min(len(os.sched_getaffinity(0)), available // 2_500_000_000))


def batch(jobs, workers, deadline, save):
    pending = iter(jobs)
    active = {}
    try:
        while True:
            if time.time() >= deadline:
                raise TimeoutError("Đã đến giới hạn phiên 8 giờ.")
            while len(active) < workers:
                job = next(pending, None)
                if job is None:
                    break
                command = [sys.executable, "-B", "-u", "-m", __spec__.name, *job]
                active[subprocess.Popen(command)] = job
            if not active:
                return
            for proc, job in list(active.items()):
                code = proc.poll()
                if code is not None:
                    del active[proc]
                    if code:
                        raise RuntimeError(f"Lượt {job} dừng với mã {code}.")
                    save()
            time.sleep(0.25)
    finally:
        for proc in active:
            if proc.poll() is None:
                proc.kill()
        for proc in active:
            proc.wait()


def session():
    output = Path("/kaggle/working")
    manifest_sha = digest(ROOT / "t8_bundle_manifest.json")
    deadline = float(os.environ["T8_DEADLINE"])
    source = os.environ.get("T8_CHECKPOINT")
    if source:
        restore(Path(source), RUN, manifest_sha)
    RUN.mkdir(parents=True, exist_ok=True)
    workers = worker_limit()
    print(f"Dùng tối đa {workers} tiến trình CPU.", flush=True)

    def save():
        checkpoint(RUN, output, manifest_sha)

    def run_jobs(stage, arms, cases):
        jobs = [(stage, arm, case) for case in cases for arm in arms
                if not trace_path(stage, arm, case).exists()]
        batch(jobs, workers, deadline, save)

    status = "hoàn tất"
    try:
        batch([("smoke",)], 1, deadline, lambda: None)
        run_jobs("parity", ("A",), CONFIRM[:1])
        run_jobs("screen", ("A",), SCREEN)
        if assess()["opportunities"]:
            run_jobs("screen", ("B", "C"), SCREEN)
            decision = assess()
            if decision["frozen"]:
                save()
                run_jobs("confirm", ("A", decision["chosen"]), CONFIRM)
    except TimeoutError:
        status = "hết thời gian, cần chạy tiếp từ checkpoint"
    except BaseException:
        status = "lỗi khi chạy, xem nhật ký notebook"
        raise
    finally:
        save()
        result = assess()
        result.update(session=status, input_manifest_sha256=manifest_sha,
                      checkpoint_sha256=digest(output / "t8_checkpoint.zip"))
        summary = markdown(result) + f"\nTrạng thái phiên: {status}.\n"
        write_json(output / "t8_result.json", result)
        write_atomic(output / "t8_summary.md", summary)
        write_json(output / "reports/tracks/t8.json", result)
        write_atomic(output / "reports/tracks/t8.md", summary)
        print(result["status"], status, flush=True)


if __name__ == "__main__":
    if not Path("/kaggle/working").is_dir():
        raise RuntimeError("Chỉ chạy phép đo T8 trong notebook Kaggle.")
    if sys.argv[1:] == ["smoke"]:
        breakdown.run(config_for(SCREEN[0]), 4, SEED, V6Policy)
        print("Đã chạy thử 4 bước.", flush=True)
    elif len(sys.argv) == 4:
        rollout(*sys.argv[1:])
    else:
        session()

