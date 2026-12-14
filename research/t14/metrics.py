"""Kiểm tra theo cặp và tổng hợp chi phí. Điểm thấp hơn tốt hơn."""
import json
from hashlib import sha256
import numpy as np
import pandas as pd

CASES = ("building_1015/minneapolis_2", "building_1010/phoenix_3",
         "building_1012/atlanta_3", "building_1014/fairbanks_1")
PARTS = ("score", "comfort", "energy", "carbon")
FIELDS = (*PARTS, "hour", "weekday", "people", "lead", "flush", "day_start",
          "fan_w", "cooling_w", "pump_w", "gas_w", "deviation_people")


def jobs(phase):
    if phase == "K0":
        return [(phase, c, 73001, a, 576) for c in (CASES[0], CASES[1], CASES[3])
                for a in ("base", "zero")]
    if phase != "K1":
        raise ValueError("Sai giai đoạn")
    return [(phase, c, seed, a, 2016) for c in CASES[:3] for seed in (73001, 73002)
            for a in ("base", "heat_plus", "heat_minus", "cool_plus", "cool_minus")]


def name(job):
    return "_".join(map(str, job)).replace("/", "__")


def validate(x, job, run):
    n = job[-1]
    if str(x["run_id"]) != run or str(x["job"]) != json.dumps(job):
        raise ValueError("Kết quả thuộc phiên bản khác. Dùng thư mục đầu ra mới.")
    for key in (*FIELDS, "eligible", "clip", "dh", "dc", "zones_active"):
        if x[key].shape != (n,) or not np.isfinite(x[key]).all():
            raise ValueError(f"Dữ liệu lỗi tại {key}")
    if x["commands"].shape != (n,) or (job[0] == "K0" and x["states"].shape != (n,)):
        raise ValueError("Thiếu lệnh hoặc trạng thái")
    np.testing.assert_allclose(x["score"], sum(x[k] for k in PARTS[1:]), atol=1e-8, rtol=1e-6)
    np.testing.assert_allclose((x["hot"] + x["cold"]).sum(axis=1), x["deviation_people"], atol=1e-8)


def compare(out, plan, run):
    phase = plan[0][0]
    results, hours, effects, rooms = [], [], [], []
    refs = {}
    for job in plan:
        _, case, seed, arm, n = job
        path = out / (name(job) + ".npz")
        if sha256(path.read_bytes()).hexdigest() != path.with_suffix(".sha256").read_text():
            raise ValueError(f"Sai checksum {path.name}")
        with np.load(path) as f:
            x = dict(f)
        validate(x, job, run)
        if arm == "base":
            refs[case, seed] = x
        b = refs[case, seed]
        for k in ("initial_sha", "people_sha", "occupancy_sha", "hour", "weekday", "people"):
            np.testing.assert_array_equal(x[k], b[k], err_msg=f"{name(job)} · {k}")
        if phase == "K0":
            for k in ("commands", "states", "lead", "flush", "hot", "cold"):
                np.testing.assert_array_equal(x[k], b[k], err_msg=f"{name(job)} · {k}")
            for k in FIELDS:
                np.testing.assert_allclose(x[k], b[k], rtol=0, atol=1e-10, err_msg=k)
        key = dict(case=case, seed=seed, arm=arm)
        mask = x["eligible"] > 0
        changed = x["commands"] != b["commands"]
        early = ((x["hour"] - x["day_start"]) % 24 < 2) & (x["people"] > 0)
        row = dict(**key, steps=n, **{k: x[k].mean() for k in PARTS},
                   **{k: float(x[k]) for k in ("rate", "init_s", "rss_mb", "seconds")},
                   eligible_steps=int(mask.sum()), occupied_steps=int((x["people"] > 0).sum()),
                   early_comfort=x["comfort"][early].sum(), changed_steps=int(changed.sum()))
        if arm != "base":
            if not mask.any() and phase == "K1":
                raise ValueError(f"Không có bước hợp lệ tại {case}")
            if mask.any():
                row.update(changed_pct=100*changed[mask].mean(), clip_pct=100*x["clip"][mask].mean(),
                           dh=x["dh"][mask].mean(), dc=x["dc"][mask].mean())
            if phase == "K1":
                base = b["score"].mean()
                effects.append(dict(**key, gain_pct=100*(base-row["score"])/base,
                                    **{"delta_"+k: row[k]-b[k].mean() for k in PARTS},
                                    changed_pct=row["changed_pct"], clip_pct=row["clip_pct"]))
        results.append(row)
        if phase == "K1":
            for h in range(24):
                m = x["hour"].astype(int) == h
                hours.append(dict(**key, hour=h, steps=m.sum(), eligible=mask[m].sum(),
                                  **{k: x[k][m].sum() for k in PARTS},
                                  **{k.removesuffix("_w")+"_kwh": x[k][m].sum()/12000 for k in ("gas_w","cooling_w","fan_w","pump_w")},
                                  hot=x["hot"][m].sum(), cold=x["cold"][m].sum(),
                                  delta_score=(x["score"][m]-b["score"][m]).sum()))
                for i, (hot, cold) in enumerate(zip(x["hot"][m].sum(0), x["cold"][m].sum(0))):
                    rooms.append(dict(**key, hour=h, zone_index=i, zone=x["zone_names"][i], hot=hot, cold=cold))
    def save(label, rows):
        pd.DataFrame(rows).to_csv(out / f"{phase}_{label}.csv", index=False, encoding="utf-8-sig")
    save("ca", results)
    if effects:
        save("gio", hours)
        save("phong", rooms)
        save("hieu_ung", effects)
        df = pd.DataFrame(effects)
        table = df.groupby(["case","arm"]).gain_pct.agg(["mean","min"]).reset_index()
        table["qua_05"] = table["min"] >= .5
        save("sang_loc", table)
        print("Số cặp tòa–biến thể giảm ≥0,5% ở cả hai seed", int(table.qua_05.sum()))
    print(phase, "đã kiểm tra đủ", len(plan), "lượt.", flush=True)

