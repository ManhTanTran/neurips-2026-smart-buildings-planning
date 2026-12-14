"""Tương tác A × D1, chỉ đọc các ZIP dev14 đã tải."""
import ast
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile
import numpy as np

SOURCE = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[3] / "reports/tracks"
ARMS = ("v23c", "A", "D1", "AD", "AM", "ADB")
PARTS = ("score", "energy", "carbon", "comfort")
N = 8640
EPS = 1e-12


def schedule(folder):
    cases = json.loads((folder/"cases.json").read_text("utf8"))
    jobs = {}
    for i in range(1, 8):
        stem = f"v23c_dev14_{i}"
        cells = json.loads((folder/stem/(stem+".ipynb")).read_text("utf8"))["cells"]
        pair = ast.literal_eval(next(s.split("=",1)[1] for s in cells[1]["source"] if s.startswith("CASES=")))
        version = ast.literal_eval(cells[2]["source"][0].split("=",1)[1])
        assert len(set(pair)) == 2
        jobs[i] = (folder/"results"/str(i)/(stem+".zip"), pair, version)
    assert len({v for _,_,v in jobs.values()}) == 1
    assert len(cases) == 14 and set(cases) == {c for _,pair,_ in jobs.values() for c in pair}
    return jobs


def read_pair(path, pair, version):
    data = {}
    with zipfile.ZipFile(path) as z:
        names = {c.replace("/", "__")+"_"+a+ext for c in pair for a in ARMS for ext in (".json", ".npz")}
        assert len(z.namelist()) == len(names) and set(z.namelist()) == names, path
        for c in pair:
            rows, values = {}, []
            for a in ARMS:
                name = c.replace("/", "__")+"_"+a
                r = json.loads(z.read(name+".json"))
                assert (r["case"], r["arm"], r["seed"], r["steps"], r["version"]) == (c,a,71004,N,version)
                rows[a] = r
                with np.load(io.BytesIO(z.read(name+".npz")), allow_pickle=False) as log:
                    x = np.column_stack([log[k] for k in PARTS])
                    clock = np.column_stack([log[k] for k in ("hour","weekday","people")])
                assert x.shape == (N,4) and np.isfinite(x).all()
                assert clock.shape == (N,3) and np.isfinite(clock).all()
                assert np.all((clock[:,0] >= 0) & (clock[:,0] < 24))
                if a == ARMS[0]:
                    ref = clock
                else:
                    np.testing.assert_array_equal(clock,ref)
                means = x.mean(axis=0)
                assert means[0] >= 0
                np.testing.assert_allclose(means,[r[k] for k in PARTS],rtol=0,atol=1e-10)
                np.testing.assert_allclose(x[:,0],x[:,1:].sum(axis=1),atol=1e-8,rtol=1e-6)
                if a in ARMS[:4]:
                    values.append(x)
            for k in ("initial_sha","occupancy_sha","zone_sha"):
                assert len({r[k] for r in rows.values()}) == 1 and rows["AD"][k]
            data[c] = (rows,ref[:,0].astype(int),np.stack(values,axis=1))
    return data


def effects(x):
    base, a, d, ad = x
    return {"AD_v23c":ad-base, "AD_A":ad-a, "AD_D1":ad-d, "I":(ad-a)-(d-base)}


def split_hours(hours, values):
    # Mỗi giờ đóng góp vào điểm toàn ca. Tổng 24 giờ phải khôi phục đúng điểm.
    part = np.zeros((24,4,4))
    np.add.at(part,hours,values/len(hours))
    np.testing.assert_allclose(part.sum(axis=0),values.mean(axis=0),rtol=0,atol=1e-12)
    return part


def summarize(level, label, window, values):
    avg = values.mean(axis=0)
    ds = effects(avg)
    out = dict(level=level,label=label,window=window,n=len(values))
    out.update({a:avg[i,0] for i,a in enumerate(ARMS[:4])})
    for name,v in ds.items():
        for k,y in zip(PARTS,v):
            out[name+"_"+k] = y
    wins = (values[:,3,0,None] - values[:,1:3,0]) < -EPS
    out["wins_both"] = int(wins.all(axis=1).sum())
    out["mean_beats_both"] = int(max(ds["AD_A"][0],ds["AD_D1"][0]) < -EPS)
    out["best_single_gap"] = float((values[:,3,0]-values[:,1:3,0].min(axis=1)).mean())
    return out


def aggregate(data):
    cases = sorted(data)
    cube = np.stack([split_hours(data[c][1],data[c][2]) for c in cases])
    groups = {("all","dev14"):list(range(len(cases)))}
    for i,c in enumerate(cases):
        b,w = c.split("/")
        for tag,key in (("case",c),("building",b),("weather",w)):
            groups.setdefault((tag,key),[]).append(i)
    rows = []
    windows = [("full",0,24),("00–06",0,6),("06–10",6,10),("10–18",10,18),("18–24",18,24)]
    windows += [(f"{h:02d}h",h,h+1) for h in range(24)]
    for (tag,key),idx in groups.items():
        for window,start,end in windows:
            r = summarize(tag,key,window,cube[idx,start:end].sum(axis=1))
            if tag=="case" and window=="full":
                receipt = data[key][0]
                for a in ("v23c","A","D1"):
                    r["action_diff_"+a] = int(receipt["AD"]["action_sha"] != receipt[a]["action_sha"])
                for a,k in (("A","lead_changes"),("AD","lead_changes"),("D1","margin_changes"),("AD","margin_changes")):
                    r[a+"_"+k] = receipt[a][k]
            rows.append(r)
    return rows


def sensitivity(rows):
    cases = [r for r in rows if r["level"] == "case" and r["window"] == "full"]
    buildings = np.array([r["label"].split("/")[0] for r in cases])
    ids = np.unique(buildings)
    draws = np.random.default_rng(71004).integers(len(ids), size=(20000,len(ids)))
    sizes = np.array([sum(buildings==b) for b in ids])
    for k in ("AD_v23c_score","AD_A_score","AD_D1_score","I_score"):
        values = np.array([r[k] for r in cases])
        sums = np.array([values[buildings==b].sum() for b in ids])
        boot = sums[draws].sum(axis=1)/sizes[draws].sum(axis=1)
        drop = (sums.sum()-sums)/(sizes.sum()-sizes)
        print(k, "khoảng 95%", np.quantile(boot,[.025,.975]),
              "bỏ từng tòa", min(drop), max(drop))


def main():
    jobs = schedule(SOURCE)
    data = {}
    pending = []
    for i,(path,pair,version) in jobs.items():
        if not path.exists() or not zipfile.is_zipfile(path):
            pending.append(i)
            continue
        try:
            data.update(read_pair(path,pair,version))
        except (zipfile.BadZipFile,EOFError,PermissionError):
            pending.append(i)
            continue
        print("Đã kiểm tra lô",i,hashlib.sha256(path.read_bytes()).hexdigest())
    if pending:
        print("Chờ ZIP hoàn chỉnh",pending)
        return 2
    assert len(data)==14
    rows = aggregate(data)
    sensitivity(rows)
    with (OUT/"dev14_H.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print("Đã ghi",len(rows),"dòng phân tích")
    return 0


if __name__ == "__main__":
    sys.exit(main())
