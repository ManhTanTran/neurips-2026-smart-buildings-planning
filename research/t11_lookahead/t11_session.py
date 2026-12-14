"""Phiên Kaggle CPU cho phép đo T11."""
import math
import csv
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from research.t11_lookahead.t11 import CASES, ROOT, RUN, POINTS, bounds, choose, options, read, save
from research.checkpoints import checkpoints, digest

checkpoint, restore = checkpoints("t11")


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
                args = [sys.executable, "-B", "-u", "-m", "research.t11_lookahead.t11", *job]
                active[subprocess.Popen(args, start_new_session=True)] = job
            for proc, job in list(active.items()):
                code = proc.poll()
                if code is None:
                    continue
                del active[proc]
                if code:
                    err = ROOT / "worker_errors" / f"{proc.pid}.json"
                    detail = err.read_text(encoding="utf8") if err.exists() else f"mã thoát {code}"
                    raise RuntimeError(f"Lượt {job} thất bại: {detail}")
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


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(stream, fieldnames=fields or ["case"])
        writer.writeheader()
        writer.writerows(rows)


def export(output):
    rows, cases = [], []
    for case in CASES:
        folder = RUN/case
        for i, (_, hour) in POINTS.items():
            path = folder/f"point_{i:04}.json"
            if not path.exists():
                continue
            point = read(path)
            arms, features = point["arms"], point["features"]
            if tuple(arms) != options(hour, features["lenh_dang_chay"]) or choose(arms) != point["chosen"]:
                raise ValueError(f"Biên nhận không hợp lệ {path}.")
            base = arms["P0"]
            for name, arm in arms.items():
                effective = arm["action_sha"] != base["action_sha"]
                rows.append(dict(case=case, start_step=i, arm=name, **features,
                                 chosen=name == point["chosen"], effective=effective,
                                 effect="đối chiếu" if name == "P0" else
                                        "có tác dụng" if effective else "không tác dụng",
                                 action_sha=arm["action_sha"], occupancy_sha=arm["occupancy_sha"],
                                 **arm["labels"],
                                 **{"delta_"+k: v-base["labels"][k] for k, v in arm["labels"].items()},
                                 **{f"sau_oat_h{h:02}_k": v for h, v in enumerate(arm["sau_oat"])}))
        if (folder/"done.json").exists():
            result = read(folder/"done.json")
            cases.append(dict(case=case, steps=result["steps"],
                              **{traj+"_"+key: value for traj in ("baseline", "oracle")
                                 for key, value in result[traj].items()}))
    write_csv(output/"t11_decisions.csv", rows)
    write_csv(output/"t11_cases.csv", cases)
    return len(rows), len(cases)


def estimate(points, workers):
    observed = [read(p) for p in points]
    steps = sum((bounds(p["start"])[0]-p["start"])*len(p["arms"]) for p in observed)
    seconds = sum(p["seconds"] for p in observed)
    per_case = 2*1728 + sum((bounds(i)[0]-i)*len(options(h)) for i, (_, h) in POINTS.items())
    hours = seconds/steps * per_case * math.ceil(len(CASES)/workers) / 3600
    sessions = max(1, math.ceil(hours/8))
    print(f"Ước tính sơ bộ cho 12 ca: {hours:.2f} giờ, khoảng {sessions} phiên 8 giờ. "
          "Chưa tính cài đặt, kiểm tra và phát lại.", flush=True)
    return dict(hours=hours, sessions=sessions)


def run(output, manifest, deadline, source=None):
    last = None
    eta = None
    workers = worker_limit()

    def snapshot():
        nonlocal last, eta
        current = frozenset(RUN.rglob("*.json"))
        if current != last:
            checkpoint(RUN, output, manifest)
            last = current
            points = [p for p in current if p.name.startswith("point_")]
            if eta is None and len(points) >= 2:
                eta = estimate(points, workers)
            print(f"Đã lưu {len(points)}/240 điểm quyết định.", flush=True)

    status = "hoàn tất"
    try:
        if source:
            restore(Path(source), RUN, manifest)
        for task in ("smoke", "parity", "fork"):
            batch([(task, CASES[0])], 1, deadline, snapshot)
        jobs = [(task, c) for c in CASES if not (RUN/c/"done.json").exists()
                for task in ("baseline", "case") if task != "baseline" or not (RUN/c/"baseline.json").exists()]
        # Hai quỹ đạo của cùng ca chạy tuần tự trong các trình thông dịch riêng.
        for task in ("baseline", "case"):
            batch([job for job in jobs if job[0] == task], workers, deadline, snapshot)
        if (len(list(RUN.rglob("point_*.json"))) != len(CASES)*len(POINTS)
                or len(list(RUN.rglob("done.json"))) != len(CASES)):
            raise ValueError("Thiếu biên nhận sau khi chạy hết các ca.")
    except TimeoutError as exc:
        status = f"cần chạy tiếp: {exc}"
    except BaseException as exc:
        status = f"lỗi: {exc}"
        raise
    finally:
        snapshot()
        rows = completed = 0
        try:
            rows, completed = export(output)
        except Exception as exc:
            status = f"lỗi xuất dữ liệu: {exc}"
            raise
        finally:
            checks = {name: read(RUN/f"{name}.json") for name in ("smoke", "parity", "fork")
                      if (RUN/f"{name}.json").exists()}
            save(output/"t11_result.json", dict(status=status, rows=rows, completed_cases=completed,
                 checks=checks, seed=72001, manifest_sha256=manifest, workers=workers, estimate=eta,
                 decisions=len(list(RUN.rglob("point_*.json"))),
                 checkpoint_sha256=digest(output/"t11_checkpoint.zip")))
            print(status, f"Đã lưu {rows} dòng, {completed}/12 ca.", flush=True)


if __name__ == "__main__":
    output = Path("/kaggle/working")
    if not output.is_dir():
        raise RuntimeError("Cần notebook Kaggle CPU.")
    run(output, digest(ROOT/"t11_bundle_manifest.json"), float(os.environ["T11_DEADLINE"]),
        os.environ.get("T11_CHECKPOINT"))
