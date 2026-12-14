"""Phân tích log 1015 ngoại tuyến, không gọi simulator hay policy."""
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parents[2] / "reports/tracks/v23c_seeds_1015"
ARCHIVE = ROOT / "run/result/v23c_seeds.zip"
N = 2016
SEEDS = [73001, 73002, 74111, 74112]


def load():
    frames = []
    with zipfile.ZipFile(ARCHIVE) as z:
        for name in sorted(z.namelist()):
            if "1015_minneapolis_2" not in name or not name.endswith(".json"):
                continue
            r = json.loads(z.read(name))
            log = name[:-5] + ".csv.gz"
            assert hashlib.sha256(z.read(log)).hexdigest() == r["log_sha"]
            df = pd.read_csv(z.open(log), compression="gzip", float_precision="round_trip")
            assert len(df) == N and np.isclose(df.score.mean(), r["score"], atol=1e-12, rtol=0)
            assert hashlib.sha256(df.total.to_numpy("<f8").tobytes()).hexdigest() == r["occupancy_sha"]
            assert hashlib.sha256("".join(df.zones).encode()).hexdigest() == r["zone_sha"]
            frames.append(df.assign(seed=r["seed"], initial=r["initial_sha"]))
    x = pd.concat(frames, ignore_index=True).sort_values(["seed", "time"])
    assert x.initial.nunique() == 1 and list(x.seed.unique()) == SEEDS
    t = pd.to_datetime(x.measured)
    assert (t - pd.to_datetime(x.time) == pd.Timedelta(minutes=5)).all()
    x["day"] = t.dt.day
    x["minute"] = 60*t.dt.hour + t.dt.minute
    assert (x.people == x.total).all()
    x["deviation_k"] = x.deviation_people.div(x.people.where(x.people > 0)).fillna(0)
    assert (x.comfort - .12*x.deviation_k).abs().max() < 1e-8
    assert np.allclose(x.comfort + x.energy + x.carbon, x.score, atol=1e-8)
    return x


def analyze(x):
    OUT.mkdir(exist_ok=True)
    m = x.minute
    morning = (m >= 360) & (m < 600)
    occupied = x.people > 0
    y = x[morning & x.day.between(21, 24)].copy()
    assert len(y) == 4*4*48 and set(x.loc[occupied, "day"]) == {21, 22, 23, 24}
    rooms = y.zones.map(json.loads)
    assert (rooms.map(lambda d: sum(d.values())) == y.people).all()
    y["occupied_rooms"] = rooms.map(lambda d: " ".join(f"{k}={int(v)}" for k,v in d.items() if v))
    y["comfort_micro"] = y.comfort*1e6/N
    y[["seed", "time", "measured", "people", "occupied_rooms", "mean_zone_k", "deviation_k",
       "comfort_micro", "gas_w", "cooling_w"]].to_csv(OUT/"morning.csv", index=False)
    day = y.groupby(["day","seed"]).agg(people=("people","mean"), comfort=("comfort_micro","sum"),
            min_mean_k=("mean_zone_k","min"), gas_kw=("gas_w","mean"), cooling_w=("cooling_w","mean"))
    day.gas_kw /= 1000
    day.to_csv(OUT/"daily.csv")
    total = x.groupby("seed").score.mean()*1e6
    def contribution(label, mask, field="comfort"):
        v = x.loc[mask].groupby("seed")[field].sum().reindex(SEEDS, fill_value=0)*1e6/N
        return dict(segment=label, **{str(s):v[s] for s in SEEDS}, mean=v.mean(),
                    delta=v[73002]-v[73001], cov_pct=100*v.cov(total)/total.var(),
                    remaining_sd=(total-v).std())
    rows = [contribution(k, m>=0, k) for k in ("score","comfort","energy","carbon")]
    rows += [contribution("06–10", morning), contribution("ngoài 06–10", ~morning),
             contribution("giờ lệnh 06–10", x.hour.between(6,10,inclusive="left")),
             contribution("06:00", m==360), contribution("06–08", (m>=360)&(m<480))]
    for a,b in [(360,390),(390,420),(420,480),(480,540),(540,600)]:
        rows.append(contribution(f"{a//60:02}:{a%60:02}–{b//60:02}:{b%60:02}", (m>=a)&(m<b)))
    for a,b in [(1,5),(6,10),(11,20),(21,86)]:
        rows.append(contribution(f"{a}–{b} người", morning & x.people.between(a,b)))
    for d in range(21,25):
        rows.append(contribution(f"sáng {d}/02", morning & (x.day==d)))
    result = pd.DataFrame(rows).set_index("segment")
    result.to_csv(OUT/"components.csv")
    print(result.round(2).to_string())
    print("Số bước có người theo ngưỡng", y.loc[y.people>0, "people"].value_counts(bins=[0,5,10,20,86], sort=False))
    print("Tổng người rất sớm", y[y.minute<390].groupby("seed").people.mean())
    print("Trước khi có người", x[x.measured<="2023-02-21 06:00:00"].groupby("measured")[["mean_zone_k","gas_w","fan_w"]].nunique().max())
    print("Nhiệt độ và công suất theo ngày",day.round(3).to_string())


if __name__ == "__main__":
    analyze(load())
