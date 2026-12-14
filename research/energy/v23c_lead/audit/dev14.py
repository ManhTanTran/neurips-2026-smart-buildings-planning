"""Đối chiếu ngoại tuyến A early và v23c, chỉ đọc kết quả dev_14."""
import ast
import base64
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd

ROOT = Path("experiments/v23c/dev14").resolve()
OUT = Path("reports/tracks")
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
N = 8640
METRICS = ("score", "energy", "carbon", "comfort")
SHA = lambda b: hashlib.sha256(b).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def plan(root):
    manifest = json.loads((root / "cases.json").read_bytes())
    schedule = {}
    version = None
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        book = json.loads((root / name / (name + ".ipynb")).read_bytes())
        cfg, source = ["".join(c["source"]) for c in book["cells"][1:3]]
        cases = ast.literal_eval(re.search(r"(?m)^CASES=(.*)", cfg)[1])
        require(len(cases) == 2, name)
        schedule[i] = cases
        sha = re.search(r"EXPECTED = '([a-f0-9]{64})'", source)[1]
        blob = lzma.decompress(base64.b64decode(re.search(r"b64decode\('([^']+)", source)[1]))
        require(SHA(blob) == sha and version in (None, sha), "Khác phiên bản gói")
        if version is None:
            version = sha
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                require(json.loads(z.read("cases.json")) == manifest, "Sai manifest")
                policy = Path(__file__).parents[1] / "policy.py"
                require(z.read("lead.py").decode().splitlines() == policy.read_text(encoding="utf8").splitlines(),
                        "Khác mã A")
                require('LeadPolicy(m,s,"early")' in z.read("benchmark.py").decode(), "Sai nhánh A")
                for case, meta in manifest.items():
                    base = "data/" + case + "/"
                    for f in ("zone_map.npy", "floor_plan.npy"):
                        require(SHA(z.read(base + f)) == meta["hashes"][f], case)
                    gin = z.read(base + "config.gin").decode()
                    require("morning_start_hour = 6" in gin and " 06:00'" in gin, "Khác giờ bắt đầu")
    require(len(manifest) == 14 and set(sum(schedule.values(), [])) == set(manifest), "Thiếu ca")
    return schedule, version


def validate_trace(row, t):
    require(all(v.shape == (N,) and np.isfinite(v).all() for v in t.values()), "Sai chiều hoặc NaN")
    for k in METRICS:
        value = t[k].mean()
        require(abs(row[k] - (abs(value) if k == "score" else value)) < 1e-10, "Sai điểm " + k)
    require(np.allclose(t["score"], t["comfort"] + t["carbon"] + t["energy"], rtol=1e-6, atol=1e-8),
            "Sai thành phần reward")
    for k in ("cold", "hot"):
        require(np.isclose(row[k], t[k].sum()), "Sai mức lệch nhiệt")
    require(np.isclose(row["tmin"], t["tmin"].min()-273.15), "Sai nhiệt độ")
    require(np.isin(t["weekday"], np.arange(7)).all() and
            np.all((t["hour"] >= 0) & (t["hour"] < 24)), "Sai đồng hồ")


def load_batch(path, cases, version):
    records = {}
    with zipfile.ZipFile(path) as z:
        expected = {c.replace("/", "__") + "_" + a + ext for c in cases for a in ARMS
                    for ext in (".json", ".npz")}
        require(len(z.namelist()) == 24 and set(z.namelist()) == expected, "Thiếu hoặc trùng tệp")
        for c in cases:
            ref = None
            for a in ARMS:
                key = c.replace("/", "__") + "_" + a
                r = json.loads(z.read(key + ".json"))
                require((r["case"], r["arm"], r["version"], r["seed"], r["steps"]) ==
                        (c, a, version, 71004, N), "Sai biên nhận " + key)
                with np.load(io.BytesIO(z.read(key + ".npz")), allow_pickle=False) as f:
                    t = {k: f[k] for k in f.files}
                validate_trace(r, t)
                if ref is None:
                    ref = r, t
                require(all(ref[0][k] == r[k] and re.fullmatch("[a-f0-9]{64}", r[k])
                            for k in ("initial_sha", "occupancy_sha", "zone_sha")), "Khác nguồn " + key)
                require(all(np.array_equal(t[k], ref[1][k]) for k in ("hour", "weekday", "people")),
                        "Khác lịch hoặc số người " + key)
                if a in ("v23c", "A"):
                    records[c, a] = r, t
    return records


def windows(t):
    h, w = t["hour"], t["weekday"]
    pre = (w < 5) & (h >= 2.5) & (h < 6)
    morning = (h >= 6) & (h < 10)
    return dict(full=np.ones(len(h), bool), pre=pre, last_hour=pre & (h >= 5),
                morning=morning, rest=~(morning | pre), first2=morning & (h < 8) & (w < 5),
                afternoon=(h >= 10) & (h < 18), evening=h >= 18)


def day_pairs(t):
    # Tách theo lần qua nửa đêm, không giả định ngày đầu/cuối đủ 24 giờ.
    h, w = t["hour"], t["weekday"]
    idx = np.split(np.arange(len(h)), np.flatnonzero(np.diff(h) < 0) + 1)
    for day, (x, y) in enumerate(zip(idx, idx[1:])):
        if w[x[0]] >= 5 or len(x) != 288 or len(y) != 288:
            continue
        require(w[y[0]] == (w[x[0]]+1) % 7, "Lệch ngày")
        yield day, int(w[x[0]]), x, y


def calculate(case, data):
    (r, b), (s, a) = [data[case, m] for m in ("v23c", "A")]
    building, strip = case.split("/")
    row = dict(case=case, building=building, climate=strip.rsplit("_", 1)[0],
               steps_changed=s["lead_changes"], action_changed=int(r["action_sha"] != s["action_sha"]),
               seconds_v23c=r["seconds"], seconds_A=s["seconds"])
    masks = windows(b)
    row.update({k:r[k] for k in ("initial_sha","zone_sha","occupancy_sha","steps","seed","version")
                if k in r})
    row["action_sha_v23c"], row["action_sha_A"] = r["action_sha"], s["action_sha"]
    days = []
    for mode, t in (("v23c", b), ("A", a)):
        for k in METRICS:
            row[mode+"_"+k] = abs(t[k].mean()) if k == "score" else t[k].mean()
        for k in ("cold","hot"):
            row[mode+"_"+k] = t[k].sum()
        row[mode+"_14_17_comfort"] = t["comfort"][(t["hour"]>=14)&(t["hour"]<17)].sum()/len(t["hour"])
        for k, mask in masks.items():
            for metric in METRICS:
                row[mode+"_"+k+"_"+metric] = t[metric][mask].sum()/len(mask)
            row[mode+"_"+k+"_kwh"] = sum(t[v][mask].sum() for v in ("fan_w","pump_w","cooling_w"))/12000
    for k in list(row):
        if k.startswith("v23c_"):
            row["delta_"+k[5:]] = row["A_"+k[5:]] - row[k]
    require(abs(sum(row["delta_"+k+"_score"] for k in ("pre","morning","rest"))-row["delta_score"])<1e-10,
            "Không khép điểm cả kỳ")
    row["pct"] = 100*row["delta_score"]/row["v23c_score"]
    row["violation"] = int(row["delta_comfort"] > .25*max(0.,-row["delta_energy"]-row["delta_carbon"])+1e-12)
    for day, weekday, x, y in day_pairs(b):
        d = dict(case=case, day=day, weekday=weekday)
        for k, ix in dict(pre=x[masks["pre"][x]], morning=x[masks["morning"][x]], day=x,
                          overnight=y[b["hour"][y]<2.5], next=y).items():
            for m, t in (("v23c",b),("A",a)):
                d[m+"_"+k] = t["score"][ix].sum()/288
            d["delta_"+k] = d["A_"+k]-d["v23c_"+k]
        night = y[b["hour"][y]<2.5]
        d["delta_night_k"] = (a["mean_zone_k"][night]-b["mean_zone_k"][night]).mean()
        days.append(d)
    return row, days


def batch_path(root, i):
    return root / "results" / str(i) / f"v23c_dev14_{i}.zip"


def collect(root=ROOT):
    schedule, version = plan(root)
    data = {}
    for i, cases in schedule.items():
        path = batch_path(root, i)
        if not path.exists():
            print(f"Lô {i} chưa tải về")
            continue
        try:
            data.update(load_batch(path, cases, version))
        except (zipfile.BadZipFile, OSError, EOFError) as err:
            print(f"Lô {i} chưa đọc được, có thể đang tải", err)
    return data, version


def aggregate(frame, days):
    rows = []
    for kind in ("all", "climate", "building", "case"):
        for label, g in ([("dev_14",frame)] if kind=="all" else frame.groupby(kind)):
            d = days[days.case.isin(g.case)]
            base = g.v23c_score.mean()
            row = dict(kind=kind, group=label, cases=len(g), wins=(g.delta_score < -1e-12).sum(),
                       losses=(g.delta_score > 1e-12).sum(), violations=g.violation.sum(),
                       lead_steps=g.steps_changed.sum(), changed=g.action_changed.sum(),
                       pct=100*g.delta_score.mean()/base, days=len(d))
            row.update(g.filter(regex="^(delta_|A_|v23c_|seconds_)").mean().to_dict())
            row.update({"daily_"+k:v for k,v in d.filter(regex="^(delta_|A_|v23c_)").mean().items()})
            rows.append(row)
    return pd.DataFrame(rows)


def uncertainty(frame):
    g = frame.groupby("building")[["v23c_score","delta_score"]].sum()
    x, y = g.to_numpy().T
    ix = np.random.default_rng(71004).integers(len(x), size=(20000, len(x)))
    boot = 100*y[ix].sum(1)/x[ix].sum(1)
    drop = 100*(y.sum()-y)/(x.sum()-x)
    return np.quantile(boot,[.025,.975]), dict(zip(g.index,drop))


def export(data, version, out=OUT):
    require(len(data)==28, "Cần đủ 7 ZIP hợp lệ")
    rows, days = [], []
    for case in sorted(set(c for c, m in data)):
        r, d = calculate(case, data)
        rows.append(r)
        days.extend(d)
    frame, daily = pd.DataFrame(rows), pd.DataFrame(days)
    summary = aggregate(frame, daily)
    for label, df in (("cases",frame), ("days",daily), ("summary",summary)):
        df.to_csv(out / f"dev14_A_{label}.csv",index=False,encoding="utf-8-sig")
    print("Phiên bản đã xác thực", version)
    print(summary[["group","pct","lead_steps","changed","delta_pre_score","delta_morning_score",
                   "delta_rest_score","delta_pre_kwh","daily_delta_day","daily_delta_overnight",
                   "daily_delta_next"]].to_string(index=False))
    print("Khoảng 95% và bỏ từng tòa",uncertainty(frame))


if __name__ == "__main__":
    data, version = collect()
    if len(data) == 28:
        export(data, version)
    else:
        print("Số cặp đã kiểm tra", len(data)//2)
