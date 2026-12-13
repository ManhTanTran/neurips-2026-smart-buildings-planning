"""Kiểm tra kết quả đã tải từ Kaggle và đo ảnh hưởng trong 131 giờ sau khi tắt T11."""
import argparse
from contextlib import contextmanager
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

from research.t11_occupancy import experiment as e, session as s
from tools.build_t11_depths import unpack
from tools.build_t11_recovery import (BUILDINGS, MANIFEST, SCENARIOS, SEED, SNAPSHOTS,
                                      STEPS, TAGS, REGIME_SHA)
from tools.compare_t11_depths import ratio, save_csv, verify

END_NAMES = ("T5 19h", "T6 13h", "T7 06h", "T2 06h tuần sau", "T2 19h tuần sau",
             "T3 06h tuần sau", "T4 06h tuần sau")
PHASES = (("Trước khi nới", 0, 372), ("Từ 13h thứ Hai đến 19h thứ Năm", 372, 1308),
          ("Sau khi tắt đến 13h thứ Sáu", 1308, 1524), ("Tới mốc sáu ngày", 1524, 1728),
          ("Cuối tuần", 1728, 2304), ("Thứ Hai tuần sau", 2304, 2592),
          ("Thứ Ba tuần sau", 2592, 2880))


@contextmanager
def protocol():
    old = e.SEED, e.STEPS
    e.SEED, e.STEPS = SEED, STEPS
    try:
        yield
    finally:
        e.SEED, e.STEPS = old


def read(root, tag):
    folder = root / tag
    book = json.loads((folder / f"t11_recovery_{tag}.ipynb").read_text(encoding="utf8"))
    files, cfg = unpack(book)
    digest = sha256(files[MANIFEST]).hexdigest()
    cases = cfg["cases"]
    arm = "B" if tag.endswith("-t11") else "A"
    if (cfg["tag"], cfg["label"], cfg["seed"], cfg["steps"], cfg["arm"], tuple(cfg["snapshots"])) != (
            tag, TAGS[tag], SEED, STEPS, arm, SNAPSHOTS):
        raise ValueError(f"Sai thông số ở {tag}.")
    if tag.startswith("v23a") and sha256(files["research/t11_occupancy/v23a.py"]).hexdigest() != REGIME_SHA:
        raise ValueError("Mã v23a khác mã đã khóa.")
    if tuple(int(c[9:13]) for c in cases) != BUILDINGS or len(set(cases)) != 8:
        raise ValueError("Nhóm tòa không khớp.")
    for case, meta in zip(cases, cfg["buildings"], strict=True):
        prefix = SCENARIOS + case + "/"
        zone = np.load(io.BytesIO(files[prefix + "zone_map.npy"]), allow_pickle=False)
        digest_zone = sha256(repr(zone.shape).encode() + zone.astype("uint8").tobytes()).hexdigest()
        if digest_zone != meta["geometry_sha256"] or meta["case"] != case:
            raise ValueError(f"Mặt bằng khác tại {case}.")
        if f"  seed = {SEED}\n" not in files[prefix + "config.gin"].decode():
            raise ValueError(f"Sai seed tại {case}.")
    checkpoint = folder / f"{e.PREFIX}_checkpoint.zip"
    jobs = [(c, arm) for c in cases]
    raw = s.restore(checkpoint, digest, jobs)
    if set(raw) != set(jobs):
        raise ValueError(f"Thiếu lượt chạy {tag}.")
    group = [s.load_trace(raw[job], *job) for job in jobs]
    summary = json.loads((folder / f"{e.PREFIX}_result.json").read_text(encoding="utf8"))
    depth = 1.5 if arm == "B" else 0.
    verify(summary, dict(manifest_sha=digest, seed=SEED, steps_per_arm=STEPS, label=TAGS[tag],
                         arm=arm, extra_k=depth, cases=cases, complete=True, finished=len(cases),
                         score=float(np.mean([t["score"] for t in group]))), tag)
    with (folder / f"{e.PREFIX}_cases.csv").open(encoding="utf-8-sig", newline="") as stream:
        for c, t, row in zip(cases, group, csv.DictReader(stream), strict=True):
            metrics = {k: float(t[k].mean()) for k in e.COMPONENTS}
            verify(row, dict(case=c, arm=arm, seed=SEED, extra_k=depth, **metrics,
                             relaxed=int(t["relaxed"].sum()), errors=int(t["relaxed_errors"].sum()),
                             people_sha=str(t["people_sha"]), initial_sha=str(t["initial_sha"])), c)
            hist = t["thermal_history"]
            if (not np.array_equal(t["thermal_ends"], SNAPSHOTS) or len(hist) != len(SNAPSHOTS)
                    or not np.isfinite(hist).all() or not np.array_equal(hist[[1, -1]], t["thermal_k"])):
                raise ValueError(f"Thiếu mốc nhiệt độ ở {c}.")
            if (t["relaxed"][~e.phases()["afternoon"]].any() or np.any(t["relaxed_errors"] > t["relaxed"])
                    or not np.array_equal(t["relaxed"] > 0, t["relaxed_steps"] > 0)):
                raise ValueError(f"Nới sai thời điểm ở {c}.")
    fingerprint = sha256(checkpoint.read_bytes()).hexdigest()
    print(f"{TAGS[tag]} · Đã xác minh đủ {len(group)} lượt, CSV và JSON. SHA-256 {fingerprint}")
    return cfg, group, fingerprint


def rollup(a, b, lo, hi):
    left, right = a["score"][lo:hi], b["score"][lo:hi]
    out = dict(start=lo, end=hi, steps=hi-lo, a_score=left.mean(), b_score=right.mean(),
               change_pct=ratio(right, left), delta_score_sum=(right-left).sum(),
               occupied_steps=int((a["people"][lo:hi] > 0).sum()),
               relaxed=int(b["relaxed"][lo:hi].sum()), errors=int(b["relaxed_errors"][lo:hi].sum()))
    for k in ("comfort", "energy", "carbon", "fan_w", "cooling_w", "gas_w", "pump_w"):
        out["delta_" + k.replace("_w", "_kwh")] = (b[k][lo:hi]-a[k][lo:hi]).sum() / (12000 if k in e.POWER else 1)
    return out


def save_dashboard(root, arms, cases):
    curves = {}
    for tag, group in arms.items():
        curves[tag] = [dict(
            score=np.r_[0., np.cumsum(t["score"])[11::12]].tolist(),
            energy=[float(np.mean(t["energy"][:h] + t["carbon"][:h])) for h in SNAPSHOTS],
            comfort=[float(np.mean(t["comfort"][:h])) for h in SNAPSHOTS],
            relaxed=int(t["relaxed"].sum()), errors=int(t["relaxed_errors"].sum()),
            gap=np.abs(t["thermal_history"] - arms[tag.split("-")[0]][i]["thermal_history"]).max(axis=1).tolist(),
        ) for i, t in enumerate(group)]
    data = dict(cases=cases, arms=curves, labels=TAGS, ticks=END_NAMES, stops=[k//12 for k in SNAPSHOTS])
    source = Path(__file__).with_name("t11_recovery_report.html").read_text(encoding="utf8")
    payload = json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    (root/"so_sanh.html").write_text(source.replace("/*DATA*/null", payload), encoding="utf8")


def gate(v6, t11):
    """Mốc 0,2% xét trên tổng điểm chưa làm tròn. Không tính ca hòa là thắng."""
    if v6.shape != (8, STEPS) or t11.shape != v6.shape or not np.isfinite([v6, t11]).all():
        raise ValueError("Chỉ xét điều kiện trên đủ tám cặp mười ngày.")
    base = float(v6.sum())
    if base <= 0:
        raise ValueError("Tổng điểm v6 không hợp lệ.")
    gain = (v6 - t11).sum(axis=1)
    wins = int((gain > 0).sum())
    return dict(reduction_pct=float(100 * gain.sum() / base), wins=wins, ties=int((gain == 0).sum()),
                losses=int((gain < 0).sum()), required_pct=0.2, required_wins=6,
                passed=bool(float(t11.sum()) <= .998 * base and wins >= 6))


def compare(root, include_v23a=True):
    arms, hashes, totals = {}, {}, []
    cases, geometry, common = None, None, None
    tags = ("v6", "v6-t11", "v23a") if include_v23a else ("v6", "v6-t11")
    pairs, milestones, phases, rows = [], [], [], []
    with protocol():
        for tag in tags:
            cfg, group, hashes[tag] = read(root, tag)
            shared = {k: v for k, v in cfg["files"].items() if not k.startswith("research/t11_occupancy/")}
            if common is None:
                common, cases, geometry = shared, cfg["cases"], cfg["buildings"]
            if (shared, cfg["cases"], cfg["buildings"]) != (common, cases, geometry):
                raise ValueError("Dữ liệu hoặc mã điều khiển giữa các nhánh không khớp.")
            arms[tag] = group
            if tag != "v6":
                for a, b in zip(arms["v6"], group, strict=True):
                    for key in ("initial_sha", "occupancy_sha", "people_sha", "people", "hour", "weekday", "rate_e", "rate_g"):
                        if not np.array_equal(a[key], b[key]):
                            raise ValueError(f"Khác {key} ở {tag}, {a['case']}.")
            totals.append(dict(policy=TAGS[tag], score_10d=np.mean([t["score"] for t in group]),
                               score_6d=np.mean([t["score"][:1728] for t in group]),
                               energy=np.mean([t["energy"] for t in group]),
                               carbon=np.mean([t["carbon"] for t in group]),
                               comfort=np.mean([t["comfort"] for t in group]),
                               relaxed=sum(int(t["relaxed"].sum()) for t in group),
                               errors=sum(int(t["relaxed_errors"].sum()) for t in group)))
        for i, (case, a, b) in enumerate(zip(cases, arms["v6"], arms["v6-t11"], strict=True)):
            # e.compare dùng tên mốc cũ sat06. Lần này cột cuối đo lúc 06h thứ Tư.
            row, _ = e.compare(case, a, b)
            rows.append(row)
            hist = np.abs(b["thermal_history"] - a["thermal_history"])
            pair = dict(case=case, v6=row["A_score"], t11=row["B_score"], change_pct=row["delta_pct"],
                        v6_6d=a["score"][:1728].mean(), t11_6d=b["score"][:1728].mean(),
                        change_6d_pct=ratio(b["score"][:1728], a["score"][:1728]),
                        post_stop_delta=(b["score"][1308:] - a["score"][1308:]).sum(),
                        extension_delta=(b["score"][1728:] - a["score"][1728:]).sum(),
                        gap_6d_k=hist[2].max(), gap_10d_k=hist[-1].max(),
                        relaxed=int(row["B_relaxed"]), errors=int(row["B_relaxed_errors"]),
                        initial_sha=row["initial_sha"], people_sha=row["people_sha"])
            if include_v23a:
                v = arms["v23a"][i]
                pair.update(v23a=v["score"].mean(), v23a_6d=v["score"][:1728].mean(),
                            v23a_vs_v6_pct=ratio(v["score"], a["score"]))
            pairs.append(pair)
            for j, (end, name) in enumerate(zip(SNAPSHOTS, END_NAMES, strict=True)):
                milestones.append(dict(case=case, point=name, **rollup(a, b, 0, end),
                                       max_room_gap=hist[j, 1:].max(), tank_gap=hist[j, 0],
                                       rooms_over_01=int((hist[j, 1:] > .1).sum())))
            for name, lo, hi in PHASES:
                phases.append(dict(case=case, phase=name, **rollup(a, b, lo, hi)))
        summary = e.summary(rows, len(cases))
        summary.pop("pass_screen")  # Dùng tiêu chí chủ dự án vừa xác nhận.
    scores = {tag: np.stack([t["score"] for t in group]) for tag, group in arms.items()}
    a, b = scores["v6"], scores["v6-t11"]
    decision = gate(a, b)
    recovery = [dict(step=h, point=name, change_pct=ratio(b[:, :h], a[:, :h]),
                     cumulative_delta=float((b[:, :h] - a[:, :h]).sum()),
                     cases_gap_over_01=sum(int(max(r["max_room_gap"], r["tank_gap"]) > .1)
                                             for r in milestones if r["end"] == h))
                for h, name in zip(SNAPSHOTS, END_NAMES, strict=True)]
    save_csv(root, "tong_hop.csv", totals)
    save_csv(root, "theo_ca.csv", pairs)
    save_csv(root, "moc_hoi_phuc.csv", milestones)
    save_csv(root, "giai_doan.csv", phases)
    data = dict(seed=SEED, steps=STEPS, buildings=geometry, checkpoint_sha256=hashes,
                gate=decision, recovery=recovery, results={"v6": summary})
    (root / "ket_qua.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    save_dashboard(root, arms, cases)
    print("Kết luận trên 8 ca", "đạt" if decision["passed"] else "không đạt", decision)
    return arms, data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--pair-only", action="store_true", help="Chỉ so sánh v6 và v6 + T11 khi chưa có v23a.")
    args = parser.parse_args()
    compare(args.folder, include_v23a=not args.pair_only)
