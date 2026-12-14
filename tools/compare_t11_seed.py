"""Đối chiếu biên nhận v6, T11 1,5 K và 2 K từ Kaggle. Không chạy mô phỏng."""
import argparse
from contextlib import contextmanager
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from research.t11_occupancy import experiment as e, session as s
from tools.build_t11_seed import LEVELS, MANIFEST, SEED, prepare, unpack
from tools.compare_t11_depths import export_comparison, save_csv, verify

LABELS = {0.: "v6", 1.5: "T11 1,5 K", 2.: "T11 2 K"}


@contextmanager
def validation_seed():
    # Bộ đọc biên nhận gốc kiểm tra theo hằng SEED. Khôi phục sau khi đối chiếu.
    original = e.SEED
    e.SEED = SEED
    try:
        yield
    finally:
        e.SEED = original


def read_run(root, tag):
    folder, depth = root / tag, LEVELS[tag]
    book = folder / f"t11_{SEED}_{tag}.ipynb"
    files, info = unpack(json.loads(book.read_text(encoding="utf8")))
    if files != prepare(depth)[1]:
        raise ValueError(f"Gói nhúng của {tag} khác thí nghiệm đã khóa.")
    cases, arm = info["cases"], info["arm"]
    fingerprint = sha256(files[MANIFEST]).hexdigest()
    checkpoint = folder / f"{e.PREFIX}_checkpoint.zip"
    jobs = [(c, arm) for c in cases]
    saved = s.restore(checkpoint, fingerprint, jobs)
    if set(saved) != set(jobs):
        raise ValueError(f"Thiếu biên nhận ở {tag}.")
    group = [s.load_trace(saved[job], *job) for job in jobs]
    result = json.loads((folder / f"{e.PREFIX}_result.json").read_text(encoding="utf8"))
    verify(result, dict(manifest_sha=fingerprint, seed=SEED, steps_per_arm=e.STEPS,
                        label=info["label"], arm=arm, extra_k=depth, cases=cases, complete=True,
                        finished=len(cases), score=float(np.mean([r["score"] for r in group]))), tag)
    with (folder / f"{e.PREFIX}_cases.csv").open(encoding="utf-8-sig", newline="") as stream:
        for c, row, t in zip(cases, csv.DictReader(stream), group, strict=True):
            metrics = {k: float(t[k].mean()) for k in e.COMPONENTS}
            verify(row, dict(case=c, arm=arm, seed=SEED, extra_k=depth, **metrics,
                             relaxed=int(t["relaxed"].sum()), errors=int(t["relaxed_errors"].sum()),
                             people_sha=str(t["people_sha"]), initial_sha=str(t["initial_sha"])), c)
            if (np.any(t["relaxed"][~e.phases()["afternoon"]]) or np.any(t["relaxed_errors"] > t["relaxed"])
                    or not np.array_equal(t["relaxed"] > 0, t["relaxed_steps"] > 0)):
                raise ValueError(f"Lượt nới không hợp lệ tại {c}.")
    digest = sha256(checkpoint.read_bytes()).hexdigest()
    print(f"{info['label']} khớp JSON, CSV và {len(group)} biên nhận · SHA-256 {digest}")
    return cases, group, digest


def compare(root, prior_csv=None):
    arms, summaries, hashes, paired, phases = {}, {}, {}, [], []
    with validation_seed():
        for tag, depth in LEVELS.items():
            cases, group, hashes[tag] = read_run(root, tag)
            arms[depth] = group
            if not depth:
                if prior_csv:
                    with prior_csv.open(encoding="utf-8-sig", newline="") as stream:
                        previous = {r["case"]: r["people_sha"] for r in csv.DictReader(stream)}
                    if any(previous[c] == str(t["people_sha"]) for c, t in zip(cases, group, strict=True)):
                        raise ValueError("Có tòa giữ nguyên chuỗi người của lần trước.")
                    print("Cả tám tòa có chuỗi người khác seed trước.")
                continue
            rows = []
            for c, a, b in zip(cases, arms[0.], group, strict=True):
                for key in ("people", "hour", "weekday", "rate_e", "rate_g"):
                    if not np.array_equal(a[key], b[key]):
                        raise ValueError(f"Lệch {key} tại {c}.")
                row, parts = e.compare(c, a, b)
                verify(sum(r["delta_score_sum"] for r in parts), float((b["score"] - a["score"]).sum()), c)
                rows.append(row)
                paired.append(dict(extra_k=depth, **row))
                phases.extend(dict(extra_k=depth, **r) for r in parts)
            summaries[depth] = e.summary(rows, len(cases))
    for c, a, b in zip(cases, arms[1.5], arms[2.], strict=True):
        if not np.array_equal(np.flatnonzero(a["relaxed_steps"])[:1], np.flatnonzero(b["relaxed_steps"])[:1]):
            raise ValueError(f"Hai mức nới kích hoạt lần đầu khác nhau tại {c}.")
    save_csv(root, "chi_tiet_cap.csv", paired)
    save_csv(root, "chi_tiet_giai_doan.csv", phases)
    (root / "ket_qua.json").write_text(json.dumps(
        dict(seed=SEED, cases=cases, steps=e.STEPS, checkpoint_sha256=hashes, summaries=summaries),
        indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    links = {LABELS[d]: f"{SEED}-{tag}" for tag, d in LEVELS.items()}
    export_comparison(root, cases, arms, summaries, LABELS, SEED, links)
    return arms, summaries


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Thư mục chứa đủ ba gói v6, 1p5k và 2k.")
    parser.add_argument("--prior-csv", type=Path, help="CSV theo ca của seed 74111 để đối chiếu lịch người.")
    args = parser.parse_args()
    compare(args.folder, args.prior_csv)
