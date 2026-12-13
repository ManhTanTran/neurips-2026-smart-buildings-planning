"""Kiểm tra tệp Kaggle và tổng hợp ba mức nới T11. Chỉ đọc các kết quả đã lưu."""
import argparse
import csv
from html import escape
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from research.t11_occupancy import experiment as e, session as s
from tools.build_t11_depths import DEPTHS, POLICY, SOURCE_SHA, unpack

LEVELS = {"0p5k": .5, **DEPTHS}
LABELS = {0.: "v6", .5: "T11 0,5 K", 1.: "T11 1 K", 1.5: "T11 1,5 K"}


def verify(actual, expected, name):
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise ValueError(f"Khác cột ở {name}.")
        for key in expected:
            verify(actual[key], expected[key], f"{name}/{key}")
    elif isinstance(expected, (float, int)) and not isinstance(expected, bool):
        if not math.isclose(float(actual), expected, rel_tol=1e-9, abs_tol=1e-11):
            raise ValueError(f"Sai giá trị số ở {name}.")
    elif actual != expected and not (expected is None and actual == ""):
        raise ValueError(f"Sai giá trị ở {name}.")


def read_run(folder, depth, original=None):
    book, = folder.glob("*.ipynb")
    files, cfg = unpack(json.loads(book.read_text(encoding="utf8")))
    digest = sha256(files[s.MANIFEST]).hexdigest()
    if original is None:
        if digest != SOURCE_SHA or depth != .5:
            raise ValueError("Sai gói tham chiếu 0,5 K.")
    else:
        expected = dict(original)
        expected[POLICY] = original[POLICY].replace(b"EXTRA_K = 0.5", f"EXTRA_K = {depth:.1f}".encode())
        expected[s.MANIFEST] = files[s.MANIFEST]
        if (files != expected or cfg["extra_k"] != depth or cfg["v6_source_manifest"] != SOURCE_SHA
                or cfg["cases"] != json.loads(original[s.MANIFEST])["cases"]):
            raise ValueError("Khác cấu hình ngoài tham số nới.")
    if cfg["seed"] != e.SEED or cfg["steps"] != e.STEPS:
        raise ValueError("Sai số bước hoặc seed.")
    cases = cfg["cases"]
    jobs = [(c, arm) for c in cases for arm in "AB"]
    checkpoint = folder / f"{e.PREFIX}_checkpoint.zip"
    raw = s.restore(checkpoint, digest, jobs)
    if set(raw) != set(jobs):
        raise ValueError("Chưa đủ dữ liệu A/B.")
    traces = {k: s.load_trace(v, *k) for k, v in raw.items()}
    rows, phases = [], []
    for case in cases:
        a, b = traces[case, "A"], traces[case, "B"]
        row, parts = e.compare(case, a, b)
        rows.append(row)
        phases.extend(parts)
        for key in ("people", "hour", "weekday"):
            if not np.array_equal(a[key], b[key]):
                raise ValueError(f"Lệch {key} tại {case}.")
        allowed = e.phases()["afternoon"]
        if (np.any(b["relaxed_errors"] > b["relaxed"]) or np.any(b["relaxed"][~allowed])
                or not np.array_equal(b["relaxed"] > 0, b["relaxed_steps"] > 0)):
            raise ValueError(f"Sai thống kê can thiệp ở {case}.")
        verify(sum(p["delta_score_sum"] for p in parts), float((b["score"] - a["score"]).sum()), case)
    result = json.loads((folder / f"{e.PREFIX}_result.json").read_text(encoding="utf8"))
    rebuilt = dict(manifest_sha=digest, seed=e.SEED, steps_per_arm=e.STEPS,
                   finished_arms=len(jobs), cases=cases, **e.summary(rows, len(cases)))
    verify(result, rebuilt, "JSON")
    for label, records in (("cases", rows), ("phases", phases)):
        with (folder / f"{e.PREFIX}_{label}.csv").open(encoding="utf-8-sig", newline="") as stream:
            for actual, expected in zip(csv.DictReader(stream), records, strict=True):
                verify(actual, expected, label)
    print(LABELS[depth], "đã khớp JSON, CSV và", len(raw), "biên nhận · SHA-256",
          sha256(checkpoint.read_bytes()).hexdigest())
    return files, raw, traces, result


def ratio(new, base):
    return 100 * (new.sum() / base.sum() - 1) if base.sum() else None


def save_csv(folder, name, records):
    with (folder / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def save_html(folder, cases, arms, labels=LABELS, seed=e.SEED, notebooks=None):
    # Mỗi điểm trên biểu đồ là tổng lũy kế tại một mốc giờ tròn.
    metrics = []
    for d, group in arms.items():
        records = []
        for t, a in zip(group, arms[0.], strict=True):
            records.append(dict(
                scores=np.r_[0., np.cumsum(t["score"])[11::12]].tolist(),
                comfort=[float(t["comfort"][:end].mean()) for end in (e.TAIL, e.STEPS)],
                errors=int(t["relaxed_errors"].sum()), relaxed=int(t["relaxed"].sum()),
                gaps=np.abs(t["thermal_k"] - a["thermal_k"]).max(axis=1).tolist(),
            ))
        metrics.append(dict(label=labels[d], cases=records))
    data = json.dumps(dict(cases=cases, metrics=metrics, hours=[e.TAIL // 12, e.STEPS // 12]),
                      ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = Path(__file__).with_name("t11_depths_report.html").read_text(encoding="utf8")
    if notebooks is None:
        notebooks = {"v6 và 0,5 K": "v6-ab", "1 K": "v6-1k", "1,5 K": "v6-1p5k"}
    links = " &nbsp; · &nbsp; ".join(
        f'<a href="https://www.kaggle.com/code/tantranmanh/t11-occupancy-{escape(slug)}/versions/1">{escape(label)}</a>'
        for label, slug in notebooks.items())
    columns = "".join(f"<th>{escape(m['label'])}</th>" for m in metrics[1:])
    template = (template.replace("{{SEED}}", str(seed)).replace("{{LINKS}}", links)
                .replace("{{COLUMNS}}", columns).replace("{{REF}}", escape(metrics[1]["label"].removeprefix("T11 "))))
    (folder / "so_sanh.html").write_text(template.replace("/*DATA*/null", data), encoding="utf8")


def compare(folder):
    original = None
    arms, results = {}, {}
    for tag, depth in LEVELS.items():
        files, raw, traces, result = read_run(folder / tag, depth, original)
        if original is None:
            original = files
            cases = result["cases"]
            controls = {c: raw[c, "A"] for c in cases}
            arms[0.] = [traces[c, "A"] for c in cases]
        if any(raw[c, "A"] != controls[c] for c in cases):
            raise ValueError("Ba phiên không dùng cùng biên nhận v6.")
        arms[depth] = [traces[c, "B"] for c in cases]
        results[depth] = result
    export_comparison(folder, cases, arms, results)
    return arms, results


def export_comparison(folder, cases, arms, results, labels=LABELS, seed=e.SEED, notebooks=None):
    scores = {d: np.stack([arm["score"] for arm in group]) for d, group in arms.items()}
    temps = {d: np.stack([np.max(np.abs(t["thermal_k"] - a["thermal_k"]), axis=1)
                          for t, a in zip(group, arms[0.], strict=True)]) for d, group in arms.items()}
    ref_depth = next(d for d in scores if d)
    ref_label = labels[ref_depth].removeprefix("T11 ")
    base, reference = scores[0.], scores[ref_depth]
    early = slice(None, e.TAIL)
    totals, by_case, by_phase, comparisons = [], [], [], []
    for d, new in scores.items():
        group = arms[d]
        label = labels[d]
        gain = base - new
        totals.append({
            "Chính sách": label, "Điểm toàn kỳ": new.mean(), "So với v6 (%)": ratio(new, base),
            f"So với {ref_label} (%)": ratio(new, reference),
            "Đến 13h thứ Sáu so với v6 (%)": ratio(new[:, early], base[:, early]),
            "Đóng góp sau 13h thứ Sáu (%)": 100 * gain[:, e.TAIL:].sum() / gain.sum() if gain.sum() else None,
            "Điểm năng lượng": np.mean([a["energy"] for a in group]),
            "Điểm carbon": np.mean([a["carbon"] for a in group]),
            "Phạt tiện nghi": np.mean([a["comfort"] for a in group]),
            "Tổng lượt phòng nới": int(sum(a["relaxed"].sum() for a in group)),
            "Lượt còn người": int(sum(a["relaxed_errors"].sum() for a in group)),
            "Ca lệch trên 0,1 K lúc 06h thứ Bảy": int(sum(temps[d][:, 1] > .1)),
            "Lệch tối đa 06h thứ Bảy (K)": temps[d][:, 1].max(),
            "Qua sàng lọc": ("Đạt" if results[d]["pass_screen"] else "Không đạt") if d else "Mốc",
        })
        for i, c in enumerate(cases):
            others = np.arange(len(cases)) != i
            by_case.append({
                "Ca": c, "Chính sách": label, "Điểm": new[i].mean(),
                "So với v6 (%)": ratio(new[i], base[i]), f"So với {ref_label} (%)": ratio(new[i], reference[i]),
                "Đến 13h thứ Sáu so với v6 (%)": ratio(new[i, early], base[i, early]),
                "Δ phạt tiện nghi": (group[i]["comfort"] - arms[0.][i]["comfort"]).mean(),
                "Lượt phòng nới": int(group[i]["relaxed"].sum()),
                "Lượt còn người": int(group[i]["relaxed_errors"].sum()),
                "Lệch tối đa 13h thứ Sáu (K)": temps[d][i, 0],
                "Lệch tối đa 06h thứ Bảy (K)": temps[d][i, 1],
                "So với v6 nếu bỏ ca này (%)": ratio(new[others], base[others]),
            })
        for phase, mask in e.phases().items():
            by_phase.append({"Chính sách": label, "Giai đoạn": phase, "Số bước mỗi ca": mask.sum(),
                             "Tổng điểm": new[:, mask].sum(), "Δ tổng điểm so với v6": -gain[:, mask].sum(),
                             f"Δ tổng điểm so với {ref_label}": (new - reference)[:, mask].sum()})
        for other, ref in scores.items():
            if other >= d:
                continue
            deltas = (new - ref).sum(axis=1)
            comparisons.append({
                "Chính sách": label, "Mốc": labels[other], "Thay đổi toàn kỳ (%)": ratio(new, ref),
                "Thay đổi đến 13h thứ Sáu (%)": ratio(new[:, early], ref[:, early]),
                "Thắng": (deltas < 0).sum(), "Hòa": (deltas == 0).sum(), "Thua": (deltas > 0).sum(),
            })
    save_csv(folder, "tong_hop.csv", totals)
    save_csv(folder, "theo_ca.csv", by_case)
    save_csv(folder, "theo_giai_doan.csv", by_phase)
    save_csv(folder, "so_sanh_cap.csv", comparisons)
    save_html(folder, cases, arms, labels, seed, notebooks)
    print("Cùng tám biên nhận v6. Đã lưu bốn bảng và biểu đồ tương tác tại", folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Thư mục có các thư mục con 0p5k, 1k và 1p5k.")
    compare(parser.parse_args().folder)
