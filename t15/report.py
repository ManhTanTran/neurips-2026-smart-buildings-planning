"""Đọc kết quả đã hoàn tất, không dùng điểm để điều phối mô phỏng."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from build import CASES, REFS, traces

OUT = Path("../reports/tracks")
OUT.mkdir(parents=True,exist_ok=True)
DATA = Path("results/recovery")
SCORES = ["score","comfort","energy","carbon"]
WINDOWS = [(0,4),(0,6),(6,10),(10,13),(13,19),(19,24)]


def load():
    runs = {"B0":traces("v23a")[0],"v6":traces("v6")[0]}
    gates = []
    for arm in ("M1","M3"):
        for num in ("1015","1013","1028","1007"):
            gate = json.loads((DATA/f"moc_{arm}_{num}.json").read_text())
            gaps = np.array(gate.pop("gaps")).reshape(-1,2)
            if len(gaps):
                gate.update(mean_W=gaps[:,0].mean(),max_W=gaps[:,0].max(),
                            mean_pct=100*gaps[:,1].mean(),max_pct=100*gaps[:,1].max())
            gates.append(gate)
    for arm in ("T","O","M1","M3"):
        if arm.startswith("M") and not any(g["changes"] for g in gates if g["arm"]==arm):
            continue
        runs[arm]={}
        for case in CASES:
            r = dict(np.load(DATA/f"{arm}_{case[9:13]}.npz",allow_pickle=False))
            b = runs["B0"][case]
            assert str(r["case"])==case and r["steps"]==2880 and r["seed"]==74112 and r["arm"]==arm
            assert all(np.array_equal(r[k],b[k]) for k in ("initial_sha","people_sha","occupancy_sha","hour","weekday","people"))
            assert all(r[k].shape==(2880,) and np.isfinite(r[k]).all() for k in SCORES)
            assert np.allclose(r["score"],r["comfort"]+r["energy"]+r["carbon"],atol=1e-8,rtol=1e-6)
            assert r["counters"].shape==(2880,5)
            if arm=="T":
                assert np.array_equal(r["counters"][:,2],b["vacant"])
            runs[arm][case]=r
    return runs,pd.DataFrame(gates)


def table(runs,windows):
    rows=[]
    for arm,bycase in runs.items():
        for case,r in bycase.items():
            refs = ["B0"] + (["v6"] if arm=="M1" else ["T"] if arm=="O" else [])
            for start,stop in windows:
                mask = (r["hour"]>=start)&(r["hour"]<stop)
                for ref in refs:
                    b = runs[ref][case]
                    row = dict(arm=arm,reference=ref,case=case,hours=f"{start:02}–{stop:02}",
                               changes=r["counters"][mask,0].sum() if "counters" in r else np.nan,
                               steps=mask.sum())
                    for k in SCORES:
                        row[k]=r[k][mask].mean()
                        row["ref_"+k]=b[k][mask].mean()
                        row["delta_"+k]=row[k]-row["ref_"+k]
                    rows.append(row)
    data=pd.DataFrame(rows)
    avg=data.groupby(["arm","reference","hours"],as_index=False).mean(numeric_only=True)
    avg["case"]="Trung bình"
    data=pd.concat([data,avg],ignore_index=True)
    data["delta_pct"]=100*data.delta_score/data.ref_score.replace(0,np.nan)
    return data


def details(runs):
    records=[]
    for case in CASES:
        b,t=runs["B0"][case],runs["T"][case]
        v,h,e=t["counters"][:,2:].sum(axis=0)
        row=dict(case=case,vacant=v,B0_hits=b["base_hits"].sum(),B0_errors=b["base_errors"].sum(),
                 T_hits=h,T_errors=e)
        if "M1" in runs:
            a=runs["M1"][case]["errors"]
            diff=a[:,4]-a[:,5]
            row.update(forecasts=len(a),limited=int(a[:,3].sum()),
                       mae=np.abs(diff).mean() if len(a) else np.nan,
                       bias=diff.mean() if len(a) else np.nan,
                       rmse=np.sqrt((diff**2).mean()) if len(a) else np.nan)
        records.append(row)
    return pd.DataFrame(records)


def exclusions(full):
    bycase=full[full["case"]!="Trung bình"]
    rows=[]
    for (arm,ref),g in bycase.groupby(["arm","reference"]):
        for case in CASES:
            rest=g[g["case"]!=case]
            r=dict(arm=arm,reference=ref,excluded=case,
                   delta_pct=100*rest.delta_score.sum()/rest.ref_score.sum())
            for k in SCORES:
                r[k]=rest[k].mean()
                r["delta_"+k]=rest["delta_"+k].mean()
            rows.append(r)
    return pd.DataFrame(rows)


def export(name,data):
    data.to_csv(OUT/f"t15_{name}.csv",index=False,encoding="utf-8-sig",float_format="%.12g")


def t12(runs):
    rows = []
    for ref in ("v23c","a"):
        for case in CASES:
            f=REFS/f"{ref}_{case[9:13]}.npz"
            if ref=="a" and case[9:13] not in ("1015","1028"):
                continue
            d=dict(np.load(f))
            b=runs["B0"][case]
            assert all(np.array_equal(d[k],b[k]) for k in ("seed","steps","initial_sha","people_sha","occupancy_sha","hour","weekday","people"))
            for start,stop in [(0,24),*WINDOWS]:
                mask=(b["hour"]>=start)&(b["hour"]<stop)
                for arm in ("B0","M1"):
                    if arm not in runs:
                        continue
                    r=runs[arm][case]
                    row=dict(arm=arm,reference=ref,case=case,hours=f"{start:02}–{stop:02}")
                    for k in SCORES:
                        row[k]=r[k][mask].mean()
                        row["ref_"+k]=d[k][mask].mean()
                        row["delta_"+k]=row[k]-row["ref_"+k]
                    rows.append(row)
    data=pd.DataFrame(rows)
    avg=data.groupby(["arm","reference","hours"],as_index=False).mean(numeric_only=True)
    avg["case"]="Trung bình"
    data=pd.concat([data,avg],ignore_index=True)
    data["delta_pct"]=100*data.delta_score/data.ref_score.replace(0,np.nan)
    return data


def main():
    runs,gates=load()
    export("doi_chung_t12",t12(runs))
    forecasts=[]
    audit=[]
    for arm in ("M1","M3","T","O"):
        for case,r in runs.get(arm,{}).items():
            audit.append(dict(case=case,arm=arm,**{k:r[k].item() for k in
                        ("seed","steps","initial_sha","people_sha","occupancy_sha","action_sha")}))
            if arm=="M1":
                for issued,opening,zone,limited,pred,actual in r["errors"]:
                    forecasts.append(dict(case=case,opening=int(opening),minutes=int(opening-issued)*5,
                                          limited=int(limited),error=pred-actual))
    if forecasts:
        f=pd.DataFrame(forecasts)
        f["absolute"]=f.error.abs()
        f["squared"]=f.error**2
        summary=f.groupby(["case","opening","minutes","limited"],as_index=False).agg(
            n=("error","size"),bias=("error","mean"),mae=("absolute","mean"),mse=("squared","mean"))
        export("du_bao",summary)
    export("kiem_tra",pd.DataFrame(audit))
    full=table(runs,[(0,24)])
    leave=exclusions(full)
    diag=details(runs)
    for name,df in [("theo_ca",full),("theo_gio",table(runs,[(i,i+1) for i in range(24)])),
                    ("khung_gio",table(runs,WINDOWS)),("bo_tung_ca",leave),
                    ("chan_doan",diag),("kich_hoat",gates)]:
        export(name,df)
    avg=full[full["case"]=="Trung bình"]
    print(avg[["arm","reference","score","delta_pct","delta_comfort","delta_energy","delta_carbon","changes"]].to_string(index=False))
    print(diag.to_string(index=False))
    print(gates.drop(columns=["reasons"]).to_string(index=False))
    print(leave.groupby(["arm","reference"]).delta_pct.agg(["min","max"]))
    print(full.groupby(["arm","reference"]).delta_pct.agg(["min","max"]))


if __name__=="__main__":
    main()
