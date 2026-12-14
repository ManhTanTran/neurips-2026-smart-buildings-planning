"""Điều phối K1 theo giới hạn RAM/CPU và lưu biên nhận từng ca."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from .search import evaluate, search
from .storage import atomic_json, checkpoint, digest, restore


class SessionEnd(Exception):
    pass


def resources():
    import psutil
    cpu = len(os.sched_getaffinity(0))
    ram = psutil.virtual_memory().available
    cg = Path("/sys/fs/cgroup")
    limit = cg / "memory.max"
    if limit.is_file() and limit.read_text().strip() != "max":
        ram = min(ram, int(limit.read_text()) - int((cg / "memory.current").read_text()))
    quota = cg / "cpu.max"
    if quota.is_file():
        count, period = quota.read_text().split()
        if count != "max":
            cpu = min(cpu, max(1, int(count) // int(period)))
    slots = max(1, min(cpu, ram // (3 * 1024**3)))
    print(f"Có {cpu} CPU, RAM khả dụng {ram / 1024**3:.2f} GiB, dùng {slots} tiến trình.", flush=True)
    return slots


def batch(jobs, folder, slots, deadline, module="research.t10.worker"):
    paths = [folder / (digest(json.dumps(j, sort_keys=True).encode()) + ".json") for j in jobs]
    pending = [(j, p) for j, p in zip(jobs, paths) if not p.exists()]
    running = {}
    try:
        while pending or running:
            if time.time() >= deadline:
                raise SessionEnd()
            while pending and len(running) < slots:
                job, path = pending.pop(0)
                proc = subprocess.Popen([sys.executable, "-u", "-m", module, str(path)],
                                        stdin=subprocess.PIPE, text=True, encoding="utf-8")
                running[proc] = job
                proc.stdin.write(json.dumps(job))
                proc.stdin.close()
            for proc, job in list(running.items()):
                code = proc.poll()
                if code is None:
                    continue
                if code:
                    raise RuntimeError(f"Tiến trình con lỗi {code}: {job['label']}, {job['case']}.")
                del running[proc]
            if running:
                time.sleep(.1)
    finally:
        for proc in running:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    rows = [json.loads(path.read_bytes()) for path in paths]
    for job, row in zip(jobs, rows):
        if any(row[k] != v for k, v in job.items()):
            raise ValueError(f"Biên nhận khác yêu cầu: {job['case']}")
    return rows


def run(group, output, deadline, previous):
    manifest = json.loads(Path("t10_manifest.json").read_bytes())
    fingerprint = digest(Path("t10_manifest.json").read_bytes())
    identity = [group, fingerprint]
    folder = Path("receipts") / group
    folder.mkdir(parents=True, exist_ok=True)
    archive = output / f"t10_{group}_checkpoint.zip"
    result_path = output / f"t10_{group}_result.json"
    cases = sorted(manifest["groups"][group], key=manifest["rooms"].get, reverse=True)
    report = dict(group=group, input_sha256=fingerprint, cases=cases, history=[], best=None,
                  status="in_progress")


    def jobs(label, params, policy, steps, subset):
        return [dict(label=label, params=params, policy=policy, steps=steps, case=case, seed=73001,
                     group=group, code_sha256=manifest["code_sha256"], input_sha256=fingerprint,
                     params_sha256=digest(json.dumps(params, sort_keys=True).encode())) for case in subset]

    def save():
        checkpoint(folder, archive, identity)
        report["checkpoint_sha256"] = digest(archive.read_bytes())
        report["completed_receipts"] = sum(1 for _ in folder.glob("*.json"))
        atomic_json(result_path, report)

    try:
        if previous:
            restore(folder, previous, identity)
        slots = resources()
        import tempfile
        check = "building_1007/denver_3" if group == "warm" else "building_1014/fairbanks_1"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            def probe(label, policy, steps, subset, width):
                return batch(jobs(label, {}, policy, steps, subset), path, width, deadline)[0]
            probe("smoke", "v6", 4, [check], 1)
            base = probe("parity", "v6", 576, [check], 1)
            solo = probe("solo", "v24", 576, [check], 1)
            if slots < 2:
                raise ValueError("Thiếu CPU/RAM cho kiểm tra bắt buộc hai ca đồng thời.")
            parallel = probe("parallel", "v24", 576, [check, next(c for c in cases if c != check)], 2)
            for field in ("initial_sha", "occupancy_sha", "action_sha", "score"):
                if not base[field] == solo[field] == parallel[field]:
                    raise ValueError(f"Kiểm tra 576 bước lệch {field} ở {check}.")
            report["preflight"] = dict(case=check, action_sha=solo["action_sha"], score=solo["score"])
            print("Đạt kiểm tra 4 bước, khớp v6 và khớp chạy song song qua 576 bước.", flush=True)
        reference = []

        def score(label, params):
            rows = batch(jobs(label, params, "v6" if label == "v6" else "v24", 2016, cases),
                         folder, slots, deadline)
            if label == "v6":
                reference.extend(rows)
                loads = [0.] * min(slots, len(cases))
                for row in rows:
                    loads[loads.index(min(loads))] += row["seconds"]
                seconds = max(loads)
                left = max(0., deadline - time.time())
                report["estimate"] = dict(seconds_per_candidate=seconds, remaining_this_session=int(left / seconds),
                                          hours_full_plan=84 * seconds / 3600,
                                          sessions_full_plan=math.ceil(84 * seconds / (8 * 3600 - 300)))
                e = report["estimate"]
                print(f"Ước tính {seconds:.0f} giây/ứng viên, còn kịp {e['remaining_this_session']} ứng viên. "
                      f"Kế hoạch tối đa {e['hours_full_plan']:.1f} giờ, khoảng {e['sessions_full_plan']} phiên.",
                      flush=True)
            row = dict(label=label, params=params, **evaluate(rows, reference))
            report["history"].append(row)
            if label == "v6" or row["qualified"] and row["score"] < report["best"]["score"]:
                report["best"] = row
            save()
            print(f"{label}: điểm {row['score']:.8f}, mục tiêu {row['objective']:.8f}.", flush=True)
            return row["objective"]

        report["reason"] = search(group, manifest["anchors"], score)
        report["status"] = "complete"
    except SessionEnd:
        report["status"] = "paused"
        report["reason"] = "Hết ngân sách phiên. Gắn checkpoint của nhóm để tiếp tục."
    except Exception as err:
        report.update(status="error", reason=str(err))
        raise
    finally:
        save()
        print(f"Trạng thái {report['status']}. Đã lưu {archive.name} và {result_path.name}.", flush=True)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), float(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None)
