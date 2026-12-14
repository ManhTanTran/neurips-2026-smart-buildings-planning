"""Kiểm toán ZIP sau khi tải về, chỉ xử lý dữ liệu đã đo."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd


def verify(path):
    out = path.parent / "audit"
    out.mkdir(exist_ok=True)
    z = zipfile.ZipFile(path)
    summary = json.loads(z.read("summary.json"))
    assert summary["complete"] and summary["stage"] == "confirm"
    cases = pd.read_csv(z.open("cases.csv"))
    periods = pd.read_csv(z.open("periods.csv"))
    assert len(cases) == 44 and (cases.steps == 2016).all()
    assert cases.groupby("arm").size().to_dict() == dict(v23c=20, floor5=20, floor8=4)
    assert cases.version.eq(summary["version"]).all()
    keys = ["case", "seed", "steps", "initial_sha", "occupancy_sha"]
    assert not cases.duplicated(["arm", "case", "seed"]).any()
    assert cases.groupby(keys).ngroups == 20
    stats, zones = [], []
    for r in cases.itertuples():
        tag = f"train_{r.arm}_{r.case.replace('/', '_')}_{r.seed}_{r.steps}"
        data = z.read(tag + ".csv.gz")
        assert hashlib.sha256(data).hexdigest() == r.log_sha
        assert hashlib.sha256(z.read(tag + ".periods.json")).hexdigest() == r.periods_sha
        x = pd.read_csv(io.BytesIO(gzip.decompress(data)))
        assert len(x) == r.steps and np.isclose(abs(x.score.mean()), r.score, atol=1e-12)
        assert np.allclose(x.energy+x.carbon+x.comfort, x.score, atol=1e-8, rtol=1e-6)
        assert (x.target_c >= x.original_c).all()
        assert (x.heat <= x.trigger).all() and (x.trigger <= x.eligible).all()
        t = x.filter(regex="^C_")
        assert np.isclose(t.min().min(), r.tmin)
        meta = dict(case=r.case, arm=r.arm, seed=r.seed, selected=r.selected)
        for col in t:
            zone = dict(**meta, zone=col[2:], tmin=t[col].min(), time=x.time[t[col].idxmin()])
            for limit in (0, 5, 8):
                zone[f"zh_{limit}"] = (t[col] < limit).sum()/12
                zone[f"kh_{limit}"] = (limit-t[col]).clip(lower=0).sum()/12
            zones.append(zone)
        for limit in (0, 5, 8):
            assert np.isclose((t < limit).sum().sum()/12, getattr(r, f"zh_{limit}"))
            assert np.isclose((limit-t).clip(lower=0).sum().sum()/12, getattr(r, f"kh_{limit}"))
        morning = x.hour.ge(6) & x.hour.lt(10)
        active = x[x.trigger == 1]
        stats.append(dict(**meta, already_scheduled=active.scheduled.sum(),
                          raised_active=active.raised.sum(), active_low=active.target_c.min(),
                          negative_weekdays=str(sorted(x[t.min(axis=1)<0].weekday.unique().tolist())),
                          original_min=x.original_c.min(),
                          actual_gas_steps=((x.heat>0) & (x.gas_w>0)).sum(),
                          idle_min=x.loc[x.eligible==1, "original_c"].min(),
                          night_min=t.loc[x.eligible==1].min().min(),
                          morning_share=x.score[morning].sum()/x.score.sum(),
                          morning_comfort=x.comfort[morning].sum()/len(x)))
    pd.DataFrame(zones).to_csv(out/"zones.csv", index=False)
    cases = cases.merge(pd.DataFrame(stats), validate="one_to_one")
    cases.to_csv(out/"cases.csv", index=False)
    periods.to_csv(out/"periods.csv", index=False)
    metrics = ["score_sum","energy_sum","comfort_sum","carbon_sum","gas_kwh","electric_kwh",
               "tmin","heat", *[f"{k}_{v}" for k in ("kh","zh") for v in (0,5,8)]]
    join = ["case","seed","steps","selected","window","date","n","full"]
    paired = []
    for arm in ("floor5","floor8"):
        a = periods[periods.arm=="v23c"].set_index(join)[metrics]
        b = periods[periods.arm==arm].set_index(join)[metrics]
        assert a.index.is_unique and b.index.is_unique and b.index.isin(a.index).all()
        a = a.loc[b.index]
        pairs = pd.concat([a.add_prefix("base_"), b, (b-a).add_prefix("delta_")],axis=1)
        paired.append(pairs.assign(arm=arm).reset_index())
    pd.concat(paired,ignore_index=True).to_csv(out/"paired_periods.csv", index=False)
    print("Số cửa sổ", periods.groupby(["window","full"]).size())
    for label, mask in [("screen", cases.selected), ("confirm", cases.arm!="floor8"),
                        ("unused", ~cases.selected)]:
        print(label)
        sub = cases[mask]
        print(sub.groupby("arm")[["score","energy","comfort","carbon","gas_kwh","electric_kwh",
              "morning_share","morning_comfort"]].mean().to_string(float_format=lambda x:f"{x:.10f}"))
        print(sub.groupby("arm")[["trigger","requested","dispatch_on","coil_zones","heat",
              "actual_gas_steps","kh_0","zh_0","kh_5","zh_5","kh_8","zh_8"]].sum().round(3).to_string())
        print(sub.groupby("arm")[["tmin","night_min","idle_min"]].min())
        for arm, row in summary[label].items():
            print(arm, row["delta"]["score"],row["pct"],row["same_actions"],row["wins"],row["worst"]["case"],
                  row["worst"]["seed"],row["worst"]["score"])
            assert np.isclose(row["reference"], sub[sub.arm=="v23c"].score.mean())
            assert np.isclose(row["candidate"], sub[sub.arm==arm].score.mean())
    print("Đã kiểm tra", len(cases), "lượt,", len(zones), "phòng-lượt")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
