"""Tái kiểm tra nhánh mô phỏng và ước lượng lợi ích theo hai kỳ."""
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
import trial as t

ROOT=Path(__file__).resolve().parents[3]
DIR=ROOT/"T14-2-kaggle"
RUN=DIR/sys.argv[1]
OUT=RUN/"verified"
OUT.mkdir(exist_ok=True)
book=json.loads((DIR/"upload/t14_2_counterfactual_cpu.ipynb").read_bytes())
src="".join(book["cells"][2]["source"])
raw=base64.b85decode(src.split("'''")[1])
assert sha256(raw).hexdigest()==src.split('"')[1]
bundle=ZipFile(BytesIO(lzma.decompress(raw)))
manifest=bundle.read("manifest.json")
assert bundle.read("trial.py").decode()==Path(t.__file__).read_text("utf-8-sig")
with ZipFile(RUN/"t142_results.zip") as z:
    assert z.read("manifest.json")==manifest
    for k in z.namelist():
        assert k==Path(k).name
        (OUT/k).write_bytes(z.read(k))
    for path in OUT.glob("*.npz"):
        assert t.read(path) is not None
    model=t.read(OUT/"model.npz")
    t.report(OUT)
    t.live_report(OUT)
    for k,v in t.read(OUT/"model.npz").items():
        np.testing.assert_allclose(v,model[k],rtol=1e-12,atol=1e-12)
    for name in ("paired.csv","live.csv"):
        pd.testing.assert_frame_equal(pd.read_csv(OUT/name),pd.read_csv(BytesIO(z.read(name))),rtol=1e-8,atol=1e-10)
costs=[]
for i,(case,seed) in enumerate(t.PLAN):
    base=t.read(OUT/f"{t.tag(i)}_base.npz")
    live=t.read(OUT/f"{t.tag(i)}_live.npz")
    for field in ["commands","obs","values","occupancy"]:
        np.testing.assert_array_equal(base[field][:2016],live[field][:2016])
    with np.load(ROOT/"T14-1-kaggle/v1/verified"/f"K1_{case.replace('/','__')}_{seed}_base_2016.npz") as prev:
        np.testing.assert_array_equal(base["commands"][:2016].astype(str),prev["commands"])
        for j,k in enumerate(t.FIELDS[:4]):
            np.testing.assert_allclose(base["values"][:2016,j],prev[k],rtol=0,atol=1e-10)
    np.testing.assert_array_equal([t.choose(model,x) for x in live["features"][5:]],live["decisions"])
    for wk in (1,2):
        costs.append(dict(case=case,seed=seed,week=wk,baseline=base["values"][(wk-1)*2016:wk*2016,0].sum()))
den=pd.DataFrame(costs)
d=pd.read_csv(OUT/"paired.csv")
l=pd.read_csv(OUT/"live.csv")
keys=["case","seed","week","weekday"]
assert len(d)==300 and not d.duplicated(keys+["arm"]).any()
np.testing.assert_allclose(d.delta24+d.delta_next,d.delta48,atol=1e-10)
for col in ("delta24","delta48"):
    d["best_"+col]=d.groupby(keys)[col].transform("min")
best=d.loc[d.groupby(keys).delta24.idxmin()].copy()
best.to_csv(RUN/"best.csv",index=False,encoding="utf-8-sig")
summary=[]
for week in (1,2,0):
    frame=d[d.week==week] if week else d
    denom=den.loc[den.week==week,"baseline"].sum() if week else den.baseline.sum()
    for label,group in [(str(a),frame[frame.arm==a]) for a in t.ARMS]+[("best24",frame.loc[frame.groupby(keys).delta24.idxmin()]),("best48",frame.loc[frame.groupby(keys).delta48.idxmin()])]:
        summary.append(dict(week=week,choice=label,**{k:-100*group[k].sum()/denom for k in ("delta24","delta_next","delta48")}))
s=pd.DataFrame(summary)
s.to_csv(RUN/"summary.csv",index=False,encoding="utf-8-sig")
print(s.round(5).to_string(index=False))
print("Lợi ích theo tòa của lựa chọn sau khi biết chi phí 24h, % trên điểm tuần gốc")
print(-100*best.groupby(["week","case"])[["delta24","delta_next","delta48"]].sum().div(den.groupby(["week","case"]).baseline.sum(),axis=0))
print("Số nhánh có hiệu ứng ngày 2 lớn hơn 10% ngày 1, đổi dấu, tổng thay đổi thực")
valid=d[d.delta24.abs()>1e-6]
print(len(valid[valid.delta_next.abs()>.1*valid.delta24.abs()]),len(valid[valid.delta24*valid.delta48<0]),len(valid))
print("Tỷ trọng độ lớn tuyệt đối ngày sau",valid.delta_next.abs().sum()/valid.delta24.abs().sum())
print("Tác động qua lead_scale",sum(d.lead_change.abs()>1.e-8))
p=l.pivot(index=["case","seed"],columns="mode",values="score")
p["gain_pct"]=100*(1-p.live/p.base)
p.to_csv(RUN/"live_pairs.csv",encoding="utf-8-sig")
print(p.to_string())
print(l[l["mode"]=="live"][["case","seed","actions"]].to_string(index=False))
means=l.groupby("mode")[t.FIELDS[:4]].mean()
print(means.to_string(),100*(1-means.loc["live"]/means.loc["base"]))
print("Cải thiện tuần 2 khi bỏ từng tòa")
for case in t.CASES:
    sub=p.drop(index=case,level=0)
    print(case,100*(1-sub.live.sum()/sub.base.sum()))
