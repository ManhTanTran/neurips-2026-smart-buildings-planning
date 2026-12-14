"""Kiểm toán P0 và phân rã phạt bằng cách ghép chéo lịch người với nhiệt độ."""
from pathlib import Path
from hashlib import sha256
import json
import zipfile

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUN = HERE/"run"
OUT = HERE.parents[2]/"reports/tracks/v23c_p0_1015"
SEEDS = [73001,73002,74111,74112]
KEY = ["seed", "measured"]


def read():
    refs = json.loads((HERE/"p0_ref.json").read_text("utf8"))
    frames = []
    with zipfile.ZipFile(RUN/"p0_result/v23c_p0_1015.zip") as z, zipfile.ZipFile(RUN/"result/v23c_seeds.zip") as old:
        summary = json.loads(z.read("summary.json"))
        assert summary["complete"] and len(summary["runs"])==4
        for r in summary["runs"]:
            s = r["seed"]
            assert all(r[k]==v for k,v in refs[str(s)].items())
            name = f"rooms_{s}.csv.gz"
            assert sha256(z.read(name)).hexdigest()==r["log_sha"]
            a = pd.read_csv(z.open(name), compression="gzip")
            assert a.seed.eq(s).all() and len(a)==7*85*43 and not a.duplicated(["measured","room"]).any()
            source = next(f for f in old.namelist() if f.endswith(f"1015_minneapolis_2_{s}.csv.gz"))
            base = pd.read_csv(old.open(source),compression="gzip").set_index("measured")
            g = a.groupby("measured")
            assert g.room.nunique().eq(43).all() and g.vav.nunique().eq(43).all()
            match = base.loc[sorted(a.measured.unique())]
            assert np.allclose(g.comfort.sum(),match.comfort,atol=1e-7,rtol=0)
            assert np.allclose(g.temp_k.mean(),match.mean_zone_k,atol=1e-7,rtol=0)
            assert np.allclose(g.people.sum(),match.people)
            assert np.allclose(g.coil_w.sum(),g.draw_w.first(),atol=.01)
            frames.append(a)
    x = pd.concat(frames, ignore_index=True).sort_values(KEY+["room"])
    t = pd.to_datetime(x.measured)
    x["minute"] = t.dt.hour*60+t.dt.minute
    x["day"] = t.dt.day
    x["micro"] = x.comfort * 1e6 / 2016
    x["err_k"] = x.predicted_k-x.temp_k
    x["pump_limit"] = x.pump_bar >= .999*x.pump_max_bar
    x["valve_limit"] = x.valve >= .999
    x["hydraulic"] = x.pump_limit & x.valve_limit
    x["discharge_limit"] = (x.discharge_k >= x.limit_k-.01) & (x.coil_w>0)
    x["damper_limit"] = x.damper>=.999
    x["static_limit"] = x.static_pa>=.999*x.design_pa
    x["ahu_clip"] = x.flow_ratio<.999
    x["tank_limit"] = (x.tank_after_k-x.tank_before_k>=x.tank_max_rise_k-.001) & (x.water_target_k>x.tank_after_k+.01)
    x["short_model"] = x.predicted_k < x.low_k-.05
    x["below_target"] = x.low_k < 294-.01
    x["ramp"] = x.need_coil_w-x.plan_coil_w
    x["delivery_gap"] = x.plan_coil_w-x.coil_w
    return x


def cross(y):
    # Hàng là quỹ đạo nhiệt, cột là lịch người. Không mô phỏng lại phản hồi.
    d = (y.cold_k+y.hot_k).to_numpy().reshape(4,-1)
    loss = .6*np.where(d<=5,d/5,1+((d-5)/5)**2)
    weights = (y.people/y.total.replace(0,np.nan)).fillna(0).to_numpy().reshape(4,-1)
    m = loss @ weights.T * 1e6/2016
    assert np.allclose(m.diagonal(),y.groupby("seed").micro.sum())
    return pd.DataFrame(m,index=SEEDS,columns=SEEDS)


def report(x):
    OUT.mkdir(exist_ok=True)
    y = x[x.day.between(21,24) & x.minute.between(360,599)].copy()
    assert len(y)==4*4*48*43
    assert (x.minute.between(180,600)).all()
    assert y.lo_k.eq(294).all() and y.hi_k.eq(297).all()
    daily=x[x.day.between(21,24) & (x.room=="room_27")]
    daily.to_csv(OUT/"room27.csv",index=False)
    y.pivot_table(index=["room","ahu"],columns="seed",values="micro",aggfunc="sum").to_csv(OUT/"room_seed.csv")
    table = cross(y)
    table.to_csv(OUT/"cross.csv",index_label="thermal_seed")
    delta=[]
    for s in SEEDS[1:]:
        a=73001
        schedule=((table.loc[a,s]-table.loc[a,a])+(table.loc[s,s]-table.loc[s,a]))/2
        diff=table.loc[s,s]-table.loc[a,a]
        delta.append(dict(seed=s,delta=diff,schedule=schedule,thermal=diff-schedule))
    pd.DataFrame(delta).to_csv(OUT/"delta.csv",index=False)
    print("Phạt ghép chéo",table.round(2))
    print("Phạt lạnh/nóng",y.groupby([y.cold_k>0,y.hot_k>0]).micro.sum()/4)
    flags = ["pump_limit","valve_limit","hydraulic","discharge_limit","damper_limit","static_limit",
             "ahu_clip","tank_limit","short_model","below_target"]
    groups = []
    for label, a in [("06–10",y),("06–06:30",y[y.minute<390]),("06:30–08",y[y.minute.between(390,479)]),
                     ("08–10",y[y.minute>=480])]+[(str(s),y[y.seed==s]) for s in SEEDS]:
        b = a[a.micro>0]
        groups.append(dict(group=label,rows=len(b),cost=a.micro.sum()/a.seed.nunique(),
                      **{k:100*b.loc[b[k],"micro"].sum()/b.micro.sum() for k in flags}))
    by = pd.DataFrame(groups)
    by.to_csv(OUT/"limits.csv",index=False)
    print(by.round(2).to_string(index=False))
    by_room=y.groupby(["room","ahu"]).agg(micro=("micro","sum"), cold_steps=("cold_k",lambda t:(t>0).sum()),
        min_k=("temp_k","min"), peak_k=("temp_k","max"),people=("people","sum"), hydraulic=("hydraulic","sum"),
        discharge=("discharge_limit","sum"),max_abs_err=("err_k",lambda t:t.abs().max()))
    by_room.micro/=4
    by_room=by_room.sort_values("micro",ascending=False)
    by_room.to_csv(OUT/"rooms.csv")
    print(by_room.head(12).round(2).to_string())
    day = x[x.day.between(21,24)].groupby(["day","seed","minute"])
    series = day.agg(cold=("cold_k",lambda s:(s>0).sum()),min_k=("temp_k","min"),avg_k=("temp_k","mean"),
        people=("people","sum"), micro=("micro","sum"), supply=("water_k","first"), target=("water_target_k","first"),
        pump=("pump_bar","first"),valves=("valve_limit","sum"),hydraulic=("hydraulic","sum"),
        discharge=("discharge_limit","sum"), clipped=("ahu_clip","sum"), burner=("burner_w","first"),
        draw=("draw_w","first"),tank_limit=("tank_limit","first"),outside=("outside_k","first"),
        engaged=("engaged","first"),lead=("lead_scale","first"))
    series.to_csv(OUT/"timeline.csv")
    print(series.loc[(slice(None),73001,360),:].round(3).to_string())


if __name__=="__main__":
    report(read())
