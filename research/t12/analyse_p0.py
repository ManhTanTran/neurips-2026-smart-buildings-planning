"""Phân tích ngoại tuyến P0 theo giờ đo và theo từng phòng."""
from pathlib import Path
import json
from hashlib import sha256
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "experiments"
DATA = ROOT / "T12-P0/results"
REF = ROOT / "T12-step1/abcd-results"
OUT = HERE / "p0_results"


def load():
    frames = []
    manifest = json.loads((DATA / "p0_manifest.json").read_bytes())
    assert manifest["files"]["p0.py"] == sha256((HERE / "p0.py").read_bytes()).hexdigest()
    for seed, arm in manifest["jobs"]:
        name = f"{seed}_{arm}"
        x = pd.read_csv(DATA / f"p0_{name}.csv.gz",float_precision="round_trip")
        building = pd.read_csv(DATA / f"toa_{name}.csv.gz",float_precision="round_trip")
        assert len(x) == 2016*43 and x.room.nunique()==43 and not x.duplicated(["step","room"]).any()
        assert (x.seed==seed).all() and (x.arm==arm).all()
        x["measured"] = pd.to_datetime(x.measured)
        assert (x.measured-pd.to_datetime(x.time)==pd.Timedelta(minutes=5)).all()
        x["day"] = x.measured.dt.strftime("%Y-%m-%d")
        x["minute"] = x.measured.dt.hour*60 + x.measured.dt.minute
        x["id"] = x.room.str.split("_").str[-1].astype(int)
        f = REF / f"building_1015__minneapolis_2_{name}.npz"
        ref = manifest["baseline"][name]
        assert sha256(f.read_bytes()).hexdigest()==ref["source_sha"]
        with np.load(f) as old:
            for key in ["score","energy","carbon","comfort","gas_w","fan_w","cooling_w","pump_w","people"]:
                np.testing.assert_allclose(building[key],old[key],atol=1e-12,rtol=1e-10)
            g=x.groupby("step")
            np.testing.assert_array_equal(g.people.sum(), old["people"])
            np.testing.assert_allclose(g.comfort.sum(),old["comfort"],atol=1e-7,rtol=1e-5)
            np.testing.assert_allclose(g.temp_k.mean(),old["mean_zone_k"],atol=1e-8,rtol=0)
            occ=x.sort_values(["step","id"]).people.to_numpy("<f8")
            assert sha256(occ.tobytes()).hexdigest()==ref["people_sha"]
        np.testing.assert_allclose(x.temp_k-x.forecast_k,x.forecast_error_k,atol=1e-10)
        frames.append(x)
    df=pd.concat(frames,ignore_index=True)
    assert len(df)==346752
    assert df.groupby(["seed","step","id"]).people.nunique().max()==1
    df["penalty"]=df.comfort*1e6/2016
    df["mae"]=df.forecast_error_k.abs()
    df["limited"]=(df.flow_ratio<.999999)&(df.flow_m3_s>0)
    df["full"]=(df.valve_full==1)
    df["cold"]=df.cold_k>0
    df["hot"]=df.hot_k>0
    df["full_cold"]=df.full&df.cold
    df["limited_cold"]=df.limited&df.cold
    df["occupied_cold"]=df.cold&(df.people>0)
    df["open95"]=df.valve>=.95
    df["coil_gap"]=df.model_coil_w-df.coil_w
    return df


def recovery(x):
    out=[]
    for (arm,seed,day,room),g in x[x.minute.between(360,599)].groupby(["arm","seed","day","id"]):
        g=g.sort_values("minute")
        assert len(g)==48
        ok=(~g.cold).to_numpy()
        idx=np.flatnonzero(ok[:-2]&ok[1:-1]&ok[2:])
        first=int(idx[0]) if len(idx) else 48
        out.append(dict(arm=arm,seed=seed,day=day,id=room,delay_min=first*5,
                        censored=first==48, cold06_k=g.cold_k.iloc[0],temp06_k=g.temp_k.iloc[0],
                        heat06_k=g.heat_k.iloc[0],cold_minutes=5*g.cold.sum(),
                        relapse=bool((~ok[first+3:]).any()),
                        deficit_k_min=5*g.cold_k.sum(),penalty=g.penalty.sum(),
                        occupied_cold=g.occupied_cold.sum(),hot_minutes=5*g.hot.sum(),
                        mae=g.mae.mean(),bias=g.forecast_error_k.mean(),
                        full_cold=g.full_cold.sum(),limited_cold=g.limited_cold.sum()))
    return pd.DataFrame(out)


def stats(df):
    return df.agg(n=("mae","size"),mae=("mae","mean"),bias=("forecast_error_k","mean"),
                  cold=("cold","sum"),hot=("hot","sum"),occupied_cold=("occupied_cold","sum"),
                  full=("full","sum"),open95=("open95","sum"),max_valve=("valve","max"),
                  full_cold=("full_cold","sum"),limited=("limited","sum"),limited_cold=("limited_cold","sum"),
                  min_ratio=("flow_ratio","min"),coil_gap_w=("coil_gap","mean"),
                  mean_hvac_w=("hvac_w","mean"),penalty=("penalty","sum"))


def main():
    df=load()
    days=df.loc[df.people>0,"day"].unique()
    assert len(days)==4
    x=df[df.day.isin(days)].copy()
    print("Đã kiểm tra",len(df),"dòng. Ngày có người",days)
    r=recovery(x)
    z=r.groupby(["arm","id"]).agg(delay=("delay_min","mean"),median=("delay_min","median"),
        censored=("censored","sum"),cold06=("cold06_k","mean"),late=("cold06_k",lambda s:(s>0).sum()),
        relapse=("relapse","sum"),cold_minutes=("cold_minutes","mean"),
        deficit=("deficit_k_min","mean"),penalty=("penalty","sum"),occupied_cold=("occupied_cold","sum"),
        mae=("mae","mean"),bias=("bias","mean"),full_cold=("full_cold","sum"),limited_cold=("limited_cold","sum"))
    z["penalty"]/=2
    windows=[]
    for a,b in [(240,360),(330,360),(360,365),(360,390),(360,480),(360,540),(360,600),(540,1140),(0,1440)]:
        sub=x[(x.minute>=a)&(x.minute<b)]
        windows.append(stats(sub.groupby(["arm","seed","id"])).reset_index().assign(start=a,end=b))
    windows=pd.concat(windows,ignore_index=True)
    OUT.mkdir(exist_ok=True)
    for k,data in [("theo_ngay",r),("hoi_nhiet",z.reset_index()),("theo_khung",windows)]:
        data.to_csv(OUT/f"{k}.csv",encoding="utf-8-sig",index=False)
    y=x[x.minute.between(360,599)].copy()
    y["damper_full_cold"]=y.cold & (y.damper>=.9999)
    y["hot_penalty"]=y.penalty*y.hot
    y["full_penalty"]=y.penalty*y.full
    y["abs_est"]=y.estimate_error_k.abs()
    cold=y[y.cold].copy()
    cold["both"]=cold.full & cold.damper_full_cold
    cold["neither"]=~(cold.full | cold.damper_full_cold)
    cold.groupby(["arm","seed","id"]).agg(
        n=("cold","size"),valve_full=("full","sum"),damper_full=("damper_full_cold","sum"),
        both=("both","sum"),neither=("neither","sum"),water_min=("water_k","min"),
        water_max=("water_k","max"),mae=("mae","mean"),bias=("forecast_error_k","mean"),
        mean_hvac_w=("hvac_w","mean")).to_csv(OUT/"khi_lanh.csv",encoding="utf-8-sig")
    metrics=dict(mae=("mae","mean"),p95=("mae",lambda t:t.quantile(.95)),bias=("forecast_error_k","mean"),
                 abs_est=("abs_est","mean"),cold=("cold","sum"),cold_full=("full_cold","sum"),
                 cold_damper_full=("damper_full_cold","sum"),min_flow_ratio=("flow_ratio","min"),
                 penalty=("penalty","sum"),hot_penalty=("hot_penalty","sum"),full_penalty=("full_penalty","sum"),
                 valve=("valve","mean"),damper=("damper","mean"),coil_w=("coil_w","mean"),hvac_w=("hvac_w","mean"))
    for label,keys in [("theo_seed",["arm","seed"]),("bao_hoa",["arm","id"]),("tong_quan",["arm"])]:
        m=y.groupby(keys).agg(**metrics)
        m["full_share_pct"]=100*m.full_penalty/m.penalty.where(m.penalty>0)
        if "seed" not in keys:
            m[["penalty","hot_penalty","full_penalty"]]/=2
        m.to_csv(OUT/f"{label}.csv",encoding="utf-8-sig")
    all_day=x[x.minute.between(360,1139)].groupby(["arm","seed","day","id"]).agg(
        min_cold=("cold_k","min"),max_temp=("temp_k","max"),cold_steps=("cold","sum"))
    all_day.to_csv(OUT/"ca_ngay.csv",encoding="utf-8-sig")
    u=z.loc["v23c"].add_suffix("_v23c").join(z.loc["a"].add_suffix("_a"))
    u["penalty_saved"]=u.penalty_v23c-u.penalty_a
    u["delay_saved"]=u.delay_v23c-u.delay_a
    u.sort_values("penalty_v23c",ascending=False).to_csv(OUT/"so_sanh_43_phong.csv",encoding="utf-8-sig")
    print(z.loc["v23c"].nlargest(10,"delay").round(3).to_string())
    y=x[x.minute.between(360,599)].copy()
    y["damper_full_cold"]=y.cold & (y.damper>=.9999)
    y["hot_penalty"]=y.penalty*y.hot
    y["full_penalty"]=y.penalty*y.full
    y["abs_est"]=y.estimate_error_k.abs()
    cold=y[y.cold].copy()
    cold["both"]=cold.full & cold.damper_full_cold
    cold["neither"]=~(cold.full | cold.damper_full_cold)
    cold.groupby(["arm","seed","id"]).agg(
        n=("cold","size"),valve_full=("full","sum"),damper_full=("damper_full_cold","sum"),
        both=("both","sum"),neither=("neither","sum"),water_min=("water_k","min"),
        water_max=("water_k","max"),mae=("mae","mean"),bias=("forecast_error_k","mean"),
        mean_hvac_w=("hvac_w","mean")).to_csv(OUT/"khi_lanh.csv",encoding="utf-8-sig")
    metrics=dict(mae=("mae","mean"),p95=("mae",lambda t:t.quantile(.95)),bias=("forecast_error_k","mean"),
                 abs_est=("abs_est","mean"),cold=("cold","sum"),cold_full=("full_cold","sum"),
                 cold_damper_full=("damper_full_cold","sum"),min_flow_ratio=("flow_ratio","min"),
                 penalty=("penalty","sum"),hot_penalty=("hot_penalty","sum"),full_penalty=("full_penalty","sum"),
                 valve=("valve","mean"),damper=("damper","mean"),coil_w=("coil_w","mean"),hvac_w=("hvac_w","mean"))
    for label,keys in [("theo_seed",["arm","seed"]),("bao_hoa",["arm","id"]),("tong_quan",["arm"])]:
        m=y.groupby(keys).agg(**metrics)
        m["full_share_pct"]=100*m.full_penalty/m.penalty.where(m.penalty>0)
        if "seed" not in keys:
            m[["penalty","hot_penalty","full_penalty"]]/=2
        m.to_csv(OUT/f"{label}.csv",encoding="utf-8-sig")
    all_day=x[x.minute.between(360,1139)].groupby(["arm","seed","day","id"]).agg(
        min_cold=("cold_k","min"),max_temp=("temp_k","max"),cold_steps=("cold","sum"))
    all_day.to_csv(OUT/"ca_ngay.csv",encoding="utf-8-sig")
    u=z.loc["v23c"].add_suffix("_v23c").join(z.loc["a"].add_suffix("_a"))
    u["penalty_saved"]=u.penalty_v23c-u.penalty_a
    u["delay_saved"]=u.delay_v23c-u.delay_a
    u.sort_values("penalty_v23c",ascending=False).to_csv(OUT/"so_sanh_43_phong.csv",encoding="utf-8-sig")
    print(z.loc["v23c"].nlargest(8,"penalty").round(3).to_string())
    print(r.groupby("arm")[["delay_min","censored","cold06_k","cold_minutes","relapse"]].mean())
    for a,b in [(240,360),(360,480),(360,600)]:
        print(a,b,stats(x[x.minute.between(a,b-1)].groupby("arm")).round(4).to_string())


if __name__=="__main__":
    main()
