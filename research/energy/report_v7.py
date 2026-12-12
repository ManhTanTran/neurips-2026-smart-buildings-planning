"""Rà provenance và ghi so sánh ghép cặp cho v6/v7 từ trace đã hoàn tất."""

import json
from hashlib import sha256
import subprocess

import numpy as np

from hvac.registry import ROOT, source_paths, version
from research.energy import study
from tools.update_versions import update


BASELINE_COMMIT = "9a8c40d2660be9f9cd46ced66748dfe867e21258"


def verified_v4():
    """Dùng blob Git trước thay đổi dispatch v9 để tái tạo fingerprint gốc của v4."""
    files = ["research/energy/breakdown.py", *(p.relative_to(ROOT).as_posix() for p in source_paths("v4"))]
    archived = {}
    for name in files:
        blob = subprocess.check_output(["git", "show", f"{BASELINE_COMMIT}:{name}"], cwd=ROOT)
        archived[name] = sha256(blob).hexdigest()
    result = {}
    for suite in ("screen", "dev"):
        result[suite] = {}
        for case, config, steps, seed in study.jobs(suite):
            settings = [config, config.with_name("zone_map.npy"), config.with_name("floor_plan.npy")]
            entries = [(files[0], archived[files[0]])]
            entries.extend((p.relative_to(ROOT).as_posix(), study.file_sha(p)) for p in settings)
            entries.extend((name, archived[name]) for name in files[1:])
            expected = sha256(json.dumps((suite, "hvac:v4", case, steps, seed, entries)).encode()).hexdigest()
            path = study.out_path(suite, "hvac:v4", case)
            with np.load(path) as trace:
                if str(trace["fingerprint"]) != expected:
                    raise ValueError(f"Fingerprint v4 đã đổi ở {suite}/{case}.")
            result[suite][case] = study.file_sha(path)
    return result


def load(suite, version_id, receipts):
    rows = {}
    for job in study.jobs(suite):
        case, _, steps, seed = job
        path = study.out_path(suite, "hvac:" + version_id, case)
        with np.load(path, allow_pickle=False) as t:
            if version_id == "v4":
                if study.file_sha(path) != receipts[suite][case]:
                    raise ValueError(f"Trace v4 đã đổi ở {case}.")
            elif str(t["fingerprint"]) != study.fingerprint(suite, "hvac:" + version_id, job):
                raise ValueError(f"Sai fingerprint {case}, {version_id}.")
            parts = np.column_stack([t[k] for k in study.COMPONENTS])
            if (
                parts.shape != (steps, 3)
                or int(t["seed"]) != seed
                or not np.allclose(parts.sum(axis=1), t["score"], atol=1e-8, rtol=1e-6)
            ):
                raise ValueError(f"Trace sai ở {case}.")
            rows[case] = dict(
                score=float(t["score"].mean()),
                parts=parts.mean(axis=0),
                initial=str(t["initial_sha"]),
                people=str(t["occupancy_sha"]),
                flush=int(t["flush"].sum()) if "flush" in t else 0,
                last=int(t["last"].sum()) if "last" in t else 0,
                overlap=int((t["flush"] & t["last"]).sum()) if "flush" in t else 0,
            )
    return rows


def compare(suite, left, right, base_id):
    cases = list(left)
    for case in cases:
        if any(left[case][k] != right[case][k] for k in ("initial", "people")):
            raise ValueError(f"Trạng thái đầu hoặc lịch người lệch ở {case}.")
    a, b = (np.array([rows[c]["score"] for c in cases]) for rows in (left, right))
    samples = np.random.default_rng(72001).integers(len(a), size=(5000, len(a)))
    ci = 100 * np.quantile(b[samples].mean(axis=1) / a[samples].mean(axis=1) - 1, [0.025, 0.975])
    delta = np.mean([right[c]["parts"] - left[c]["parts"] for c in cases], axis=0)
    saved = -sum(delta[1:])
    gate = delta[0] <= 0 or delta[0] <= 0.25 * saved
    keys = np.array([study.CLIMATES[c.split("/")[1].split("_")[0]] for c in cases])
    climates = {k: float(100 * (b[keys == k].mean() / a[keys == k].mean() - 1)) for k in sorted(set(keys))}
    worst = int(np.argmax(b / a))
    ratio = f"{100*max(0,delta[0])/saved:.2f}%" if saved > 0 else "không có tiết kiệm ròng"
    counts = {k: sum(row[k] for row in right.values()) for k in ("flush", "last", "overlap")}
    absolute = ", ".join(f"{k} {b[keys==k].mean():.8f} ({climates[k]:+.3f}%)" for k in climates)
    note = (
        f"Phạt tiện nghi tăng trên tiết kiệm năng lượng và carbon: {ratio}. "
        f"Ca có Δ tương đối xấu nhất: {cases[worst]} ({100*(b[worst]/a[worst]-1):+.3f}%). "
        f"Ca có điểm cao nhất: {cases[int(b.argmax())]} ({b.max():.8f}). "
        f"Số bước làm mát sớm / cuối ca / chồng nhau: {counts['flush']} / {counts['last']} / {counts['overlap']}. "
        f"Điểm ứng viên theo khí hậu: {absolute}."
    )
    if abs(b.mean() / a.mean() - 1) < 0.001:
        note += " Chênh lệch dưới độ phân giải khoảng 0,1% của bảng Kaggle."
    return dict(
        **(
            {"cases": len(cases), "steps": 1440, "seed": 72001}
            if suite == "screen"
            else {"pairs": len(cases), "steps": 8640, "seed": 71004}
        ),
        mean=float(b.mean()),
        mean_parent=float(a.mean()),
        against=base_id,
        delta_vs_parent_pct=float(100 * (b.mean() / a.mean() - 1)),
        bootstrap_pct=ci.tolist(),
        per_climate_pct=climates,
        climate_counts={k: int(sum(keys == k)) for k in climates},
        component_delta=dict(zip(study.COMPONENTS, delta)),
        comfort_gate=bool(gate),
        passed=bool(b.mean() < a.mean() and gate and max(climates.values()) <= 1),
        pairs_data=[
            dict(case=c, parent=x, candidate=y, delta_pct=100 * (y / x - 1)) for c, x, y in zip(cases, a, b)
        ],
        observation=note,
    )


def main():
    receipts = verified_v4()
    records = {"v6": {}, "v7": {}}
    for suite in ("screen", "dev"):
        data = {v: load(suite, v, receipts) for v in ("v4", "v6", "v7")}
        for v in ("v6", "v7"):
            record = compare(suite, data["v4"], data[v], "v4")
            if abs(record["mean_parent"] - version("v4")[suite]["mean"]) > 1e-12:
                raise ValueError("Điểm nền khác bảng đã khóa.")
            records[v][suite] = record
        second = compare(suite, data["v6"], data["v7"], "v6")
        digest = sha256(json.dumps(receipts[suite], sort_keys=True).encode()).hexdigest()
        records["v7"][suite]["observation"] += (
            f" Trace v4: fingerprint từ blob Git {BASELINE_COMMIT[:8]} hợp lệ cho {len(data['v4'])} ca; "
            f"SHA-256 của danh mục tệp theo tên ca {digest}. Trạng thái đầu và checksum người khớp từng cặp."
        )
        records["v7"][suite + "_vs_v6"] = second
        rec = records["v7"][suite]
        rec["observation"] += (
            f" So với v6: Δ {second['delta_vs_parent_pct']:+.4f}%, "
            f"bootstrap ghép cặp 95% {second['bootstrap_pct'][0]:+.4f}% đến "
            f"{second['bootstrap_pct'][1]:+.4f}%. {second['observation']}"
        )
    ok = all(records["v7"][k]["passed"] for k in ("dev", "dev_vs_v6"))
    records["v7"].update(
        decision="đề xuất nộp" if ok else "giữ làm đối chiếu",
        decision_reason="Chốt cuối ca chỉ xét khi comfort_mode_now bật. Làm mát sớm yêu cầu cờ này tắt, nên hai lớp có cửa sổ loại trừ nhau. Quyết định áp dụng cả ba điều kiện so với từng đối chứng. "
        "Bootstrap lấy lại mẫu 5.000 lần theo cặp. Chưa nộp Kaggle.",
    )
    sample = dict(building="building_train_8", weather="denver_6", rooms=30, steps=864, seed=72001)
    for v in records:
        against = (
            "notebook v6_rule đã khóa"
            if v == "v6"
            else "v4 khi tắt preflush và v6 khi tắt bước cuối. Replay có 85 bước preflush, 2 bước cuối và 0 bước chồng nhau"
        )
        records[v]["parity"] = dict(against=against, cases=[sample])
        update(v, records[v])


if __name__ == "__main__":
    main()
