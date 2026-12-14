"""Tái tính kết quả, so lệnh với K1 trước và phân tích cửa sổ khởi động."""
from pathlib import Path
import sys
import base64
import json
from hashlib import sha256
import lzma
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT/"T14-1-kaggle"
RUN = DIR/sys.argv[1]
OUT = RUN/"verified"
OUT.mkdir(exist_ok=True)
book = json.loads((DIR/"upload/t14_1_lead_cpu.ipynb").read_bytes())
src = "".join(book["cells"][2]["source"])
raw = base64.b85decode(src.split("'''")[1])
assert sha256(raw).hexdigest()==src.split('"')[1]
bundle = ZipFile(BytesIO(lzma.decompress(raw)))
manifest = bundle.read("manifest.json")
run = sha256(manifest).hexdigest()
metrics = {}
exec(bundle.read("metrics.py"),metrics)
parts = metrics["PARTS"]
with ZipFile(RUN/"t141_results.zip") as z:
    assert z.read("manifest.json")==manifest
    (OUT/"manifest.json").write_bytes(manifest)
    for phase in ("K0","K1"):
        jobs=metrics["jobs"](phase)
        for job in jobs:
            for suffix in (".npz",".sha256"):
                k=metrics["name"](job)+suffix
                (OUT/k).write_bytes(z.read(k))
        metrics["compare"](OUT,jobs,run)
        for path in OUT.glob(phase+"_*.csv"):
            pd.testing.assert_frame_equal(pd.read_csv(path),pd.read_csv(BytesIO(z.read(path.name))),
                                          atol=1e-11,rtol=1e-9)
daily, zones, rows = [],[],[]
for job in jobs:
    _,case,seed,arm,n=job
    k=metrics["name"](job)+".npz"
    with np.load(OUT/k) as trace:
        x=dict(trace)
    if arm=="base":
        with np.load(ROOT/"T14-kaggle/v1/verified"/k) as prev:
            for field in (*parts,"commands","initial_sha","people_sha","lead","flush"):
                np.testing.assert_array_equal(x[field],prev[field],err_msg=f"{case} {seed} {field}")
    key=dict(case=case,seed=seed,arm=arm)
    hr=x["hour"]
    assert hr[0]==6 and len(hr)==2016
    pre=x["eligible"]>0
    on=x["engaged"]>0
    power=x["air_w"]+x["reheat_w"]
    rows.append(dict(**key,**{k:x[k].mean() for k in parts},
                     pre_cost=x["score"][pre].sum()/n,pre_steps=on.sum(),
                     cold=x["cold"].sum(),hot=x["hot"].sum(),
                     before10=x["comfort"][(hr>=6)&(hr<10)].sum()/n))
    for day in range(5):
        t=288*(day+1)
        assert x["weekday"][t]==day
        idx=np.arange(t-36,t)
        morning=np.arange(t,t+48)
        block=np.arange(t-36,t+252)
        def first(mask):
            a=idx[mask[idx]]
            return int((t-a[0])*5) if len(a) else 0
        action=idx[on[idx]]
        j=action[0] if len(action) else idx[-1]
        daily.append(dict(**key,weekday=day,people=x["people"][morning].sum(),
            start_min=first(on),net_heat_min=first((power.sum(1)>1000)&on),
            first_coil_min=first((x["reheat_w"].sum(1)>100)&on),
            raw_min=x["raw_min"][j],lead_min=x["effective_min"][j],lead_scale=x["lead"][j],
            gap_at_305=x["gap_k"][idx[1]],gas_kwh=x["gas_w"][idx].sum()/12000,
            pre_cost=x["score"][idx].sum(),early_penalty=x["comfort"][morning].sum(),
            **{k:x[k][block].sum() for k in parts}))
        if "1015" not in case:
            continue
        for i,zone in enumerate(x["zone_names"]):
            for period,mask in (("pre",action),("06-08",morning[:24]),("08-10",morning[24:])):
                if not len(mask):
                    continue
                zones.append(dict(**key,weekday=day,zone=zone,period=period,steps=len(mask),
                    cold=x["cold"][mask,i].sum(),temp_06=x["temp_k"][t,i]-273.15,
                    valve=x["valve"][mask,i].mean(),valve95=(x["valve"][mask,i]>=.95).mean(),
                    damper=x["damper"][mask,i].mean(),flow=x["flow"][mask,i].mean(),
                    supply_c=x["supply_k"][mask,i].mean()-273.15,
                    coil_w=x["reheat_w"][mask,i].mean(),net_w=power[mask,i].mean()))
def save(frame,name):
    frame.to_csv(RUN/(name+".csv"),index=False,encoding="utf-8-sig")
d=pd.DataFrame(daily)
z=pd.DataFrame(zones)
c=pd.DataFrame(rows)
save(d,"ngay")
save(z,"phong")
save(c,"ca")
a=c.groupby("arm").mean(numeric_only=True).drop(columns="seed")
a["gain_pct"]=100*(1-a.score/a.loc["base","score"])
save(a.reset_index(),"tong_hop")
print(a.round(8).to_string())
print(pd.read_csv(OUT/"K1_hieu_ung.csv").pivot(index=["case","seed"],columns="arm",values="gain_pct").round(4))
for keys in (["case","seed"],["case"]):
    print("Chọn sau khi có kết quả",keys,100*(1-c.groupby(keys+["arm"]).score.mean().groupby(level=list(range(len(keys)))).min().mean()/a.loc["base","score"]))
print(d.groupby(["case","arm"])[["start_min","lead_min","gas_kwh","early_penalty"]].mean().round(4))
print(d[d.case.str.contains("1015")].groupby(["weekday","arm"])[["start_min","net_heat_min","raw_min","gas_kwh","early_penalty","score"]].mean().round(3))
print(z[(z.arm=="base")&(z.weekday>0)&z.zone.isin(["VAV_27","VAV_19","VAV_40"])].groupby(["zone","period"])[["temp_06","valve95","damper","flow","supply_c","net_w"]].mean().round(3))

# Chẩn đoán hồi cứu, không ghép thành một rollout nhân quả.
daily_cost=d.pivot(index=["case","seed","weekday"],columns="arm",values="score")
best=daily_cost.idxmin(axis=1)
saved=daily_cost.base-daily_cost.min(axis=1)
daily_cost["best"]=best
daily_cost["saved"]=saved
daily_cost["points_pct"]=100*saved/(c[c.arm=="base"].score.sum()*2016)
save(daily_cost.reset_index(),"chon_sau")
print("Tổng mức giảm ghép ngày hồi cứu (%)",daily_cost.points_pct.sum())
