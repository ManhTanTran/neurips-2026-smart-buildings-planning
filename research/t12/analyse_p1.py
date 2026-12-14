"""Phân tích ngoại tuyến P1. Dùng chung định nghĩa hồi nhiệt đã khóa ở P0."""
from analyse_p0 import ROOT, HERE, REF, recovery
from hashlib import sha256
import json
import numpy as np
import pandas as pd

DATA = ROOT / "T12-P1/results"
OUT = HERE / "p1_results"
PARTS = ["score","comfort","energy","carbon"]
SLOTS = [(0,24),(0,4),(4,6),(6,6.5),(6,8),(6,9),(6,10),(9,19),(19,24)]
ARMS = ["v23c","a","p1"]


def read_one(seed,arm,m):
    tag=f"{seed}_{arm}"
    ref=m["baseline"][f"{seed}_{'v23c' if arm=='p1' else arm}"]
    receipt=json.loads((DATA/f"kiem_tra_{tag}.json").read_bytes())
    for k in ["initial_sha","people_sha","occupancy_sha"]:
        assert receipt[k]==ref[k]
    x=pd.read_csv(DATA/f"phong_{tag}.csv.gz",float_precision="round_trip")
    b=pd.read_csv(DATA/f"toa_{tag}.csv.gz",float_precision="round_trip")
    assert len(x)==43*2016 and x.room.nunique()==43 and not x.duplicated(["step","room"]).any()
    assert (x.arm==arm).all() and (x.seed==seed).all()
    np.testing.assert_array_equal(b.step,np.arange(2016))
    x["id"]=x.room.str.split("_").str[-1].astype(int)
    occ=x.sort_values(["step","id"]).people.to_numpy("<f8")
    assert sha256(occ.tobytes()).hexdigest()==ref["people_sha"]
    x["measured"]=pd.to_datetime(x.measured)
    b["measured"]=pd.to_datetime(b.measured)
    assert (x.measured-pd.to_datetime(x.time)==pd.Timedelta(minutes=5)).all()
    for frame in (x,b):
        frame["day"]=frame.measured.dt.strftime("%Y-%m-%d")
        frame["minute"]=frame.measured.dt.hour*60+frame.measured.dt.minute
    g=x.groupby("step")
    np.testing.assert_array_equal(g.measured.first(),b.measured)
    np.testing.assert_array_equal(g.people.sum(),b.people)
    np.testing.assert_allclose(g.comfort.sum(),b.comfort,atol=1e-7,rtol=1e-5)
    np.testing.assert_allclose(b.score,b.comfort+b.energy+b.carbon,atol=1e-8,rtol=1e-6)
    if arm!="p1":
        assert receipt["action_sha"]==ref["action_sha"]
        path=REF/f"building_1015__minneapolis_2_{tag}.npz"
        assert sha256(path.read_bytes()).hexdigest()==ref["source_sha"]
        with np.load(path) as old:
            for k in PARTS+["people","lead_scale","gas_w","fan_w","cooling_w","pump_w"]:
                np.testing.assert_allclose(b[k],old[k],atol=1e-12,rtol=1e-10)
    x["penalty"]=x.comfort*1e6/2016
    x["mae"]=x.forecast_error_k.abs()
    x["cold"]=x.cold_k>0
    x["hot"]=x.hot_k>0
    x["full_cold"]=x.cold&(x.valve_full==1)
    x["limited_cold"]=x.cold&(x.flow_ratio<.999999)&(x.flow_m3_s>0)
    x["occupied_cold"]=x.cold&(x.people>0)
    days=b.loc[b.people>0,"day"].unique()
    assert len(days)==4
    r=recovery(x[x.day.isin(days)])
    x["one"]=x.used==1
    x["two"]=x.used==2
    x["early"]=(x.used>0)&(x.early_only==1)
    use=x.groupby(["seed","arm","id"]).agg(one=("one","sum"),two=("two","sum"),early=("early","sum"))
    assert (x.used<=x.reserve).all() and x.used.isin([0,1,2]).all()
    if arm=="p1":
        assert x.loc[x.used>0,"minute"].le(360).all()
    return b,r,use


def diff(df,keys,cols):
    indexed=df.set_index(["arm"]+keys)[cols]
    return pd.concat([(indexed.loc[label]-indexed.loc["p1"]).reset_index().assign(reference=label)
                      for label in ARMS[:2]],ignore_index=True)


def main():
    m=json.loads((DATA/"p1_manifest.json").read_bytes())
    for k in ["p1_run.py","p1_policy.py"]:
        assert m["files"][k]==sha256((HERE/k).read_bytes()).hexdigest()
    scores,rec,usage,daily=[],[],[],[]
    for seed,arm in m["jobs"]:
        b,r,u=read_one(seed,arm,m)
        rec.append(r)
        usage.append(u)
        for start,end in SLOTS:
            sub=b[b.minute.between(60*start,60*end,inclusive="left")]
            assert len(sub)==(end-start)*84
            scores.append(dict(seed=seed,arm=arm,start=start,end=end,
                               **{k:sub[k].sum()*1e6/2016 for k in PARTS}))
        for day,sub in b.groupby("day"):
            daily.append(dict(seed=seed,arm=arm,day=day,early=int(sub.early_only.sum()),
                              changed=int(sub.rooms_changed.sum()),
                              **{k:sub[k].sum()*1e6/2016 for k in PARTS}))
    scores=pd.DataFrame(scores)
    old=pd.read_csv(DATA/"diem_p1.csv")
    keys=["seed","arm","start","end"]
    np.testing.assert_allclose(scores.set_index(keys).loc[old.set_index(keys).index,PARTS],old[PARTS],atol=1e-8)
    effects=diff(scores,["seed","start","end"],PARTS)
    effects["energy_carbon"]=effects.energy+effects.carbon
    r=pd.concat(rec,ignore_index=True)
    r["late"]=r.cold06_k>0
    assert len(r)==1032
    def aggregate(by):
        return r.groupby(by).agg(delay=("delay_min","mean"),miss=("censored","sum"),
                cold06=("cold06_k","mean"),late=("late","sum"),relapse=("relapse","sum"),
                cold_minutes=("cold_minutes","mean"),deficit=("deficit_k_min","mean"),
                penalty=("penalty","sum"),occupied_cold=("occupied_cold","sum"),
                mae=("mae","mean"),bias=("bias","mean"),full_cold=("full_cold","sum"))
    rooms=aggregate(["seed","arm","id"]).join(pd.concat(usage)).reset_index()
    assert len(rooms)==258
    summary=aggregate(["seed","arm"]).reset_index()
    rd=diff(rooms,["seed","id"],["delay","miss","cold06","late","relapse","cold_minutes","penalty","full_cold"])
    oldroom=pd.read_csv(DATA/"phong_p1.csv")
    oldroom["id"]=oldroom.room.str[5:].astype(int)
    ck=["seed","arm","id"]
    np.testing.assert_allclose(rooms.set_index(ck).sort_index().penalty,
        oldroom.set_index(ck).sort_index().comfort_micro_06_10,atol=1e-8)
    OUT.mkdir(exist_ok=True)
    for name,df in [("diem",scores),("hieu",effects),("phong",rooms),("hieu_phong",rd),
                    ("buoi",r),("hoi_nhiet",summary),("ngay",pd.DataFrame(daily))]:
        df.to_csv(OUT/f"{name}.csv",index=False,encoding="utf-8-sig")
    print("Đã kiểm tra 520.128 dòng, 1.032 lượt phòng–buổi.")
    print(scores.query("end==24").round(3).to_string(index=False))
    print(effects.query("end==24").round(3).to_string(index=False))
    print(summary.round(4).to_string(index=False))
    print(pd.DataFrame(daily).query("arm=='p1'").round(2).to_string(index=False))


if __name__=="__main__":
    main()
