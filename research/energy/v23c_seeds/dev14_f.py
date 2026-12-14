"""F · Kiểm tra độc lập dev_14. Chỉ đọc notebook và ZIP, không thực thi mã nhúng."""
import argparse
import ast
import base64
import hashlib
import io
import itertools
import json
import lzma
import math
from pathlib import Path
import re
import time
import zipfile

import numpy as np
import pandas as pd

ROOT = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[3] / "reports/tracks/dev14_F"
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
METRICS = ("score", "comfort", "energy", "carbon")
EPS = 1e-12
N = 8640


def check(condition, message):
    if not condition:
        raise ValueError(message)


def notebooks(root):
    cases = json.loads((root/"cases.json").read_text("utf8"))
    batches, versions = {}, set()
    for i in range(1,8):
        name = f"v23c_dev14_{i}"
        cells = json.loads((root/name/(name+".ipynb")).read_text("utf8"))["cells"]
        cfg = "".join(cells[1]["source"])
        batches[i] = ast.literal_eval(re.search("^CASES=(.+)$", cfg, re.M)[1])
        check(len(set(batches[i]))==2, name)
        tree = ast.parse("".join(cells[2]["source"]))
        version = ast.literal_eval(tree.body[0].value)
        packed = ast.literal_eval(tree.body[1].value.args[0].args[0])
        bundle = lzma.decompress(base64.b64decode(packed))
        check(hashlib.sha256(bundle).hexdigest()==version, "SHA mã "+name)
        versions.add(version)
        if i==1:
            with zipfile.ZipFile(io.BytesIO(bundle)) as z:
                check(json.loads(z.read("cases.json"))==cases, "Manifest nhúng")
                for case, r in cases.items():
                    for f in ("floor_plan.npy","zone_map.npy"):
                        check(hashlib.sha256(z.read(f"data/{case}/{f}")).hexdigest()==r["hashes"][f],case)
    check(len(versions)==1 and len(cases)==14 and sorted(sum(batches.values(),[]))==sorted(cases),"Lịch 7 lô")
    check(len({k.split("/")[0] for k in cases})==8,"Số tòa")
    return cases, batches, versions.pop()


def verify_zip(path, batch, version):
    rows = []
    with zipfile.ZipFile(path) as z:
        expected = {c.replace("/","__")+"_"+a+ext for c in batch for a in ARMS for ext in (".json",".npz")}
        check(len(z.namelist())==24 and set(z.namelist())==expected, f"Thiếu hoặc trùng tệp {path}")
        for case in batch:
            baseline = None
            for arm in ARMS:
                key = case.replace("/","__")+"_"+arm
                r = json.loads(z.read(key+".json"))
                check((r["case"],r["arm"],r["steps"],r["seed"],r["version"])==
                      (case,arm,N,71004,version),key)
                for k in ("initial_sha","occupancy_sha","zone_sha","action_sha"):
                    check(re.fullmatch("[a-f0-9]{64}",r[k]),k+" "+key)
                with np.load(io.BytesIO(z.read(key+".npz")),allow_pickle=False) as log:
                    a = {k:log[k] for k in log.files}
                check(all(v.shape==(N,) and np.isfinite(v).all() for v in a.values()),key+" số bước")
                for k in METRICS:
                    value = a[k].mean()
                    check(abs((abs(value) if k=="score" else value)-r[k])<1e-11,k+" "+key)
                check(np.allclose(a["comfort"]+a["energy"]+a["carbon"],a["score"],
                                   rtol=1e-6,atol=1e-8),key+" reward")
                check(abs(a["tmin"].min()-273.15-r["tmin"])<1e-8,key+" nhiệt độ")
                for k in ("cold","hot"):
                    check(np.isclose(a[k].sum(),r[k],rtol=1e-9,atol=1e-8),k+" "+key)
                identity = (r["initial_sha"],r["occupancy_sha"],r["zone_sha"],
                            *(hashlib.sha256(a[k].tobytes()).hexdigest() for k in ("people","hour","weekday")))
                if baseline is None:
                    baseline = identity
                check(identity==baseline,"Lệch cặp "+key)
                rows.append({k:r[k] for k in ("case","arm","version","seed","steps","initial_sha",
                     "occupancy_sha","zone_sha","action_sha",*METRICS,"cold","hot","tmin")})
    return rows


def collect(root, wait=False):
    cases,batches,ver = notebooks(root)
    done = {}
    while True:
        files = {i:root/f"results/{i}/v23c_dev14_{i}.zip" for i in batches}
        for i,f in files.items():
            try:
                if not f.is_file():
                    done.pop(i,None)
                    continue
                sig=(f.stat().st_mtime_ns,f.stat().st_size)
                if i in done and done[i][0]==sig:
                    continue
                data=verify_zip(f,batches[i],ver)
                if (f.stat().st_mtime_ns,f.stat().st_size)!=sig:
                    done.pop(i,None)
                    continue
                done[i]=(sig,data)
            except (zipfile.BadZipFile, EOFError, OSError) as e:
                done.pop(i,None)
                print("ZIP chưa đọc được",i,e,flush=True)
        status=(root/"status.log").read_text("utf8",errors="replace").splitlines()[-1]
        print(status,"Đã xác minh",sorted(done),flush=True)
        if len(done)==7:
            df=pd.DataFrame([r for i in batches for r in done[i][1]])
            df["building"]=df.case.str.split("/").str[0]
            df["group"]=df.case.map(lambda c:cases[c]["group"])
            return df
        if not wait:
            return None
        time.sleep(300)


def clusters(n):
    """Liệt kê chính xác phân bố bootstrap n lần rút hoàn lại từ n tòa."""
    counts = np.array([np.bincount(t,minlength=n)
                       for t in itertools.combinations_with_replacement(range(n),n)])
    fact = np.array([math.factorial(i) for i in range(n+1)])
    w = fact[n]//fact[counts].prod(axis=1)
    check(w.sum()==n**n,"Sai trọng số đa thức")
    return counts,w/w.sum()


def quantiles(v, w):
    order=np.argsort(v)
    return v[order][np.searchsorted(np.cumsum(w[order]),[.025,.975])]


def ranks(v):
    """Đồng hạng lấy hạng giữa. Chia đều xác suất đứng đầu nếu hòa."""
    diff=v[:,:,None]-v[:,None,:]
    rank=1+(diff>EPS).sum(axis=2)+.5*((abs(diff)<=EPS).sum(axis=2)-1)
    best=v<=v.min(axis=1,keepdims=True)+EPS
    return rank,best/best.sum(axis=1,keepdims=True)


def statistics(df):
    scores=df.pivot(index="case",columns="arm",values="score")[list(ARMS)]
    check(scores.notna().all().all() and (scores>0).all().all(),"Thiếu cặp")
    buildings=scores.index.str.split("/").str[0]
    groups=scores.groupby(buildings)
    totals=groups.sum()
    names=totals.index.tolist()
    n=len(names)
    size=groups.size().to_numpy()
    sums=totals.to_numpy()
    avg=sums/size[:,None]
    counts,w=clusters(n)
    signs=np.array(list(itertools.product([-1.,1.],repeat=n)))
    out={"buildings":totals.assign(cases=size).reset_index(names="building")}
    summary, pairs, lobo, orders=[],[],[],[]
    for scheme, num, den in (("case",sums,size),("building",avg,np.ones(n))):
        score=num.sum(axis=0)/den.sum()
        boot=(counts@num)/(counts@den)[:,None]
        drop=(num.sum(axis=0)-num)/(den.sum()-den)[:,None]
        rank,_=ranks(score[None,:])
        br,first=ranks(boot)
        dr,db=ranks(drop)
        for i,arm in enumerate(ARMS):
            rlo,rhi=quantiles(br[:,i],w)
            summary.append(dict(weight=scheme,arm=arm,score=score[i],rank=rank[0,i],
                first_pct=100*w@first[:,i],mean_rank=w@br[:,i],rank_lo=rlo,rank_hi=rhi,
                drop_first=db[:,i].sum(),drop_rank_min=dr[:,i].min(),drop_rank_max=dr[:,i].max()))
            for k,b in enumerate(names):
                lobo.append(dict(weight=scheme,omitted=b,arm=arm,score=drop[k,i],rank=dr[k,i],
                         delta=drop[k,i]-drop[k,0],pct=100*(drop[k,i]/drop[k,0]-1)))
        order=np.argsort(score)
        orders.append(dict(weight=scheme,full_order=" < ".join(ARMS[i] for i in order),
            same_rank_pct=100*w@np.all(br==rank,axis=1),same_rank_drop=int(np.all(dr==rank,axis=1).sum())))
        for i,j in itertools.combinations(range(len(ARMS)),2):
            d=score[j]-score[i]
            bv=boot[:,j]-boot[:,i]
            dv=drop[:,j]-drop[:,i]
            g=num[:,j]-num[:,i]
            per=avg[:,j]-avg[:,i]
            lo,hi=quantiles(bv,w)
            plo,phi=quantiles(100*bv/boot[:,i],w)
            check(abs(w.sum()-1)<1e-12,"Trọng số")
            pairs.append(dict(weight=scheme,base=ARMS[i],arm=ARMS[j],delta=d,pct=100*d/score[i],
                lo=lo,hi=hi,pct_lo=plo,pct_hi=phi,better_pct=100*w@(bv < -EPS),tie_pct=100*w@(abs(bv)<=EPS),
                wins=int((per < -EPS).sum()),ties=int((abs(per)<=EPS).sum()),losses=int((per>EPS).sum()),
                drop_min=dv.min(),drop_max=dv.max(),omit_min=names[dv.argmin()],omit_max=names[dv.argmax()],
                drop_wins=int((dv < -EPS).sum()),signflip_p=np.mean(abs(signs@g)>=abs(g.sum())-EPS)))
    pairs=pd.DataFrame(pairs)
    for _,part in pairs.groupby("weight"):
        p=part.signflip_p.sort_values()
        pairs.loc[p.index,"holm_p"]=np.minimum(1,np.maximum.accumulate(p.to_numpy()*np.arange(len(p),0,-1)))
    out.update(summary=pd.DataFrame(summary),pairs=pairs,leave_one_out=pd.DataFrame(lobo),order=pd.DataFrame(orders))
    out["buildings"][list(ARMS)]=avg
    out["audit"]=df.sort_values(["case","arm"])
    if "group" in df:
        out.update(sensitivity(df, scores, buildings, names, sums, size))
    return out


def sensitivity(df, scores, buildings, names, sums, size):
    # Không thay đổi thiết kế chính. Kiểm tra độ nhạy khi bảo toàn số tòa D2/D3/D4.
    group=df.groupby("building").group.first().loc[names]
    blocks=[np.where(group.to_numpy()==g)[0] for g in sorted(group.unique())]
    draws=[clusters(len(ix)) for ix in blocks]
    idx=np.array(list(itertools.product(*(range(len(d[0])) for d in draws))))
    c=np.zeros((len(idx),len(names)))
    wt=np.ones(len(idx))
    for j,(ix,(cc,ww)) in enumerate(zip(blocks,draws)):
        c[:,ix]=cc[idx[:,j]]
        wt*=ww[idx[:,j]]
    check(np.isclose(wt.sum(),1),"Bootstrap phân tầng")
    val=(c@sums)/(c@size)[:,None]
    _,best=ranks(val)
    strat=[]
    for i,arm in enumerate(ARMS):
        lo,hi=quantiles(100*(val[:,i]/val[:,0]-1),wt)
        strat.append(dict(arm=arm,first_pct=100*wt@best[:,i],pct_lo=lo,pct_hi=hi))
    weather=scores.index.str.split("/").str[1]
    tests=[]
    for label, groups, kind in (("drop_2", itertools.combinations(names,2), buildings),
                                ("drop_weather",[(t,) for t in sorted(set(weather))],weather),
                                ("only_group",[(t,) for t in sorted(group.unique())],group.loc[buildings])):
        for g in groups:
            keep=np.isin(kind,g)
            if label!="only_group":
                keep=~keep
            v=scores.loc[keep].mean().to_numpy()
            r,_=ranks(v[None,:])
            tests.append(dict(test=label,key="+".join(g),cases=int(keep.sum()),
                     best=ARMS[v.argmin()],a_rank=r[0,3],**dict(zip(ARMS,100*(v/v[0]-1)))))
    return {"stratified":pd.DataFrame(strat),"sensitivity":pd.DataFrame(tests)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait",action="store_true")
    args=parser.parse_args()
    df=collect(ROOT,args.wait)
    if df is not None:
        results=statistics(df)
        OUT.mkdir(exist_ok=True,parents=True)
        for name,frame in results.items():
            frame.to_csv(OUT/(name+".csv"),index=False,encoding="utf-8-sig")
        print(results["summary"].round(7).to_string(index=False))
