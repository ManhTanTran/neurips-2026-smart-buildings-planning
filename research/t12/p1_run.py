"""Thử ngắn, chấm ghép cặp rồi báo cáo hiệu theo giờ đo."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
import pandas as pd

from p0 import Recorder, ROOT, OUT, PARTS
from p1_policy import P1Policy
from diagnose import policies

JOBS = [(s, a) for s in (73001, 73002) for a in ("v23c", "a", "p1")]


class Trace(Recorder):
    def __call__(self, env, p, stamp, action, info, resp):
        super().__call__(env, p, stamp, action, info, resp)
        zero = np.zeros(p.nz, dtype=int)
        self.rows[-1].update(
            reserve=getattr(p, "reserve", zero).copy(),
            used=getattr(p, "used", zero).copy(),
            early_only=np.full(p.nz, int(getattr(p, "_early_only", False))),
            early_count=getattr(p, "early", zero).copy())


def worker(seed, arm, n):
    from breakdown import run
    refkey = "v23c" if arm=="p1" else arm
    ref = json.loads((ROOT/"manifest.json").read_bytes())["baseline"][f"{seed}_{refkey}"]
    config = ROOT/f"starter-kit/smart_buildings/training_scenarios/building_1015/minneapolis_2_{seed}/config.gin"
    rec = Trace()
    cls = P1Policy if arm=="p1" else policies()[arm]
    series, meta = run(config, n, seed, cls, record=rec)
    rows = rec.frame()
    assert len(rows)==n*43 and rows.room.nunique()==43 and not rows.isna().any().any()
    assert np.isfinite(rows.select_dtypes(include="number")).all().all()
    assert (rows.used<=rows.reserve).all() and rows.early_count.max()<=2
    assert meta["initial_sha"] == ref["initial_sha"]
    if n==4 or arm!="p1":
        assert rec.commands.hexdigest()==ref[f"commands_{n}"]
    if n==4:
        print(f"Đạt 4 bước · {seed} · {arm}",flush=True)
        return
    assert rec.people.hexdigest()==ref["people_sha"] and meta["occupancy_sha"]==ref["occupancy_sha"]
    if arm!="p1":
        assert meta["action_sha"]==ref["action_sha"]
        for k in PARTS:
            np.testing.assert_allclose(series[k].mean(),ref[k],rtol=1e-9,atol=1e-12)
    at = rows.drop_duplicates("step").set_index("step")
    whole = pd.DataFrame(series)
    whole["measured"] = at.measured
    whole["time"] = at.time
    whole["lead_scale"] = at.lead_scale
    whole["early_only"] = at.early_only
    whole["rooms_changed"] = (rows.used>0).groupby(rows.step).sum()
    whole["step"] = whole.index
    for name, table in [("phong",rows),("toa",whole)]:
        table.assign(seed=seed,arm=arm).to_csv(OUT/f"{name}_{seed}_{arm}.csv.gz",
            index=False,compression={"method":"gzip","compresslevel":3})
    receipt = dict(seed=seed,arm=arm,people_sha=rec.people.hexdigest(),**{
        k:meta[k] for k in ("initial_sha","occupancy_sha","action_sha")})
    (OUT/f"kiem_tra_{seed}_{arm}.json").write_text(json.dumps(receipt))
    print(f"Đã xong {seed} · {arm} · {int(whole.rooms_changed.sum())} lượt phòng đổi mục tiêu",flush=True)


def summarize(folder):
    results, rooms = [], []
    for seed,arm in JOBS:
        t = pd.read_csv(folder/f"toa_{seed}_{arm}.csv.gz")
        x = pd.read_csv(folder/f"phong_{seed}_{arm}.csv.gz")
        assert len(t)==2016 and len(x)==2016*43
        date = pd.to_datetime(t.measured)
        minute = date.dt.hour*60 + date.dt.minute
        for lo,hi in [(0,24),(4,6),(6,8),(6,9),(6,10),(9,19),(19,24),(0,4)]:
            sub=t[(minute>=lo*60)&(minute<hi*60)]
            assert len(sub)==(hi-lo)*84
            results.append(dict(seed=seed,arm=arm,start=lo,end=hi,
                                **{k:sub[k].sum()*1e6/2016 for k in PARTS}))
        m=minute.to_numpy()[x.step.to_numpy()]
        x["morning"]=(m>=360)&(m<600)
        x["cold_morning"]=x.morning&(x.cold_k>0)
        x["cold_full"]=x.cold_morning&(x.valve_full==1)
        x["penalty"]=x.morning*x.comfort*1e6/2016
        x["early"]=(x.early_only==1)&(x.used>0)
        x["one"]=x.used==1
        x["two"]=x.used==2
        rooms.append(x.groupby(["seed","arm","room"],as_index=False).agg(
            early_steps=("early","sum"),one_steps=("one","sum"),two_steps=("two","sum"),
            cold_06_10=("cold_morning","sum"),cold_full=("cold_full","sum"),comfort_micro_06_10=("penalty","sum")))
    scores = pd.DataFrame(results)
    scores.to_csv(folder/"diem_p1.csv",index=False,encoding="utf-8-sig")
    pd.concat(rooms).to_csv(folder/"phong_p1.csv",index=False,encoding="utf-8-sig")
    indexed=scores.set_index(["arm","seed","start","end"])[PARTS]
    diffs=[]
    for arm in ("v23c","a"):
        d=indexed.loc[arm]-indexed.loc["p1"]
        d["energy_carbon"]=d.energy+d.carbon
        diffs.append(d.reset_index().assign(reference=arm))
    pd.concat(diffs).to_csv(folder/"doi_chung_tru_p1.csv",index=False,encoding="utf-8-sig")


if __name__=="__main__":
    if sys.platform!="linux" or not OUT.is_dir() or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chấm trong Kaggle.")
    if len(sys.argv)>1:
        worker(*JOBS[int(sys.argv[1])],int(sys.argv[2]))
    else:
        for n in (4,2016):
            print(f"Chạy {n} bước mỗi nhánh",flush=True)
            def start(i):
                subprocess.run([sys.executable,"-B","-u",__file__,str(i),str(n)],check=True)
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(start,range(len(JOBS))))
        summarize(OUT)
        print("Đã ghép cặp P1 với v23c và nhóm a.")

