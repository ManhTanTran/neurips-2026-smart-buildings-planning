"""Chạy A/B trong các tiến trình riêng, tiếp tục từng nhánh từ checkpoint."""
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

import numpy as np

from .experiment import OUTPUT, PREFIX, ROOT, SEED, STEPS, compare, require_kaggle, summary, validate

HEADER = PREFIX + "_checkpoint.json"
MANIFEST = PREFIX + "_manifest.json"


def filename(case, arm):
    return case.replace("/", "__") + "_" + arm + ".npz"


def load_trace(data, case, arm):
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        arrays = dict(archive)
    validate(arrays, case, arm)
    return arrays


def restore(path, fingerprint, jobs):
    def read_files(read):
        header = json.loads(read(HEADER))
        if header["manifest_sha"] != fingerprint:
            raise ValueError("Checkpoint thuộc một gói T11 khác.")
        lookup = {filename(c, a): (c, a) for c, a in jobs}
        saved = {}
        for name, expected in header["files"].items():
            if name not in lookup:
                raise ValueError("Checkpoint chứa ca hoặc nhánh ngoài danh sách.")
            data = read(name)
            if sha256(data).hexdigest() != expected:
                raise ValueError(f"Sai SHA-256 của {name}.")
            load_trace(data, *lookup[name])
            saved[lookup[name]] = data
        return saved
    if path.is_dir():
        return read_files(lambda name: (path / name).read_bytes())
    with ZipFile(path) as archive:
        return read_files(archive.read)


def checkpoint(out, fingerprint, saved):
    path = out / (PREFIX + "_checkpoint.zip")
    pending = path.with_suffix(".tmp")
    hashes = {}
    with ZipFile(pending, "w") as z:
        for key, raw in saved.items():
            name = filename(*key)
            z.writestr(name, raw)
            hashes[name] = sha256(raw).hexdigest()
        z.writestr(HEADER, json.dumps(dict(manifest_sha=fingerprint, files=hashes)))
    pending.replace(path)


def report(out, fingerprint, cases, saved):
    rows, phases = [], []
    for c in cases:
        if (c, "A") in saved and (c, "B") in saved:
            arms = [load_trace(saved[c, a], c, a) for a in "AB"]
            row, parts = compare(c, *arms)
            rows.append(row)
            phases.extend(parts)
    for suffix, records in (("cases", rows), ("phases", phases)):
        if records:
            path = out / f"{PREFIX}_{suffix}.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
    result = dict(manifest_sha=fingerprint, seed=SEED, steps_per_arm=STEPS,
                  cases=cases, finished_arms=len(saved), **summary(rows, len(cases)))
    path = out / (PREFIX + "_result.json")
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    return result


def session():
    require_kaggle()
    manifest = (ROOT / MANIFEST).read_bytes()
    fingerprint = sha256(manifest).hexdigest()
    cases = json.loads(manifest)["cases"]
    jobs = [(c, a) for c in cases for a in "AB"]
    previous = os.environ.get("T11_OCC_RESUME")
    saved = restore(Path(previous), fingerprint, jobs) if previous else {}
    checkpoint(OUTPUT, fingerprint, saved)
    report(OUTPUT, fingerprint, cases, saved)
    deadline = float(os.environ["T11_OCC_DEADLINE"])
    workers = max(1, min(2, int(os.environ.get("T11_OCC_WORKERS", "2"))))
    pending = [job for job in jobs if job not in saved]
    running = {}
    print(f"Đã có {len(saved)}/{len(jobs)} lượt. Chạy tối đa {workers} tòa cùng lúc.", flush=True)
    try:
        while pending or running:
            if time.time() >= deadline:
                print("Hết ngân sách phiên. Dùng checkpoint để tiếp tục.", flush=True)
                break
            for case, arm in pending.copy():
                if len(running) >= workers:
                    break
                # Không để hai tiến trình ghi cùng thư mục metrics của một tòa.
                if any(c == case for c, _ in running.values()):
                    continue
                pending.remove((case, arm))
                output = ROOT / filename(case, arm)
                print(f"Bắt đầu {case} · {arm}", flush=True)
                cmd = [sys.executable, "-B", "-u", "-X", "utf8", "-m",
                       "research.t11_occupancy.experiment", case, arm, str(output)]
                running[subprocess.Popen(cmd, cwd=ROOT)] = case, arm
            for proc, (case, arm) in list(running.items()):
                code = proc.poll()
                if code is None:
                    continue
                del running[proc]
                if code:
                    raise RuntimeError(f"Lỗi {code} khi chấm {case} · {arm}. Xem nhật ký phía trên.")
                raw = (ROOT / filename(case, arm)).read_bytes()
                trace = load_trace(raw, case, arm)
                saved[case, arm] = raw
                checkpoint(OUTPUT, fingerprint, saved)
                report(OUTPUT, fingerprint, cases, saved)
                print(f"{len(saved)}/{len(jobs)} · {case} · {arm} · "
                      f"điểm {trace['score'].mean():.8f} · {float(trace['seconds']):.1f} giây", flush=True)
            if running:
                time.sleep(.5)
    finally:
        for proc in running:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    result = report(OUTPUT, fingerprint, cases, saved)
    print(f"Đã đối chiếu {result['pairs']}/{len(cases)} cặp.", flush=True)


if __name__ == "__main__":
    session()
