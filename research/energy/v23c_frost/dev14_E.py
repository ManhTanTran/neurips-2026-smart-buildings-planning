"""Đọc ZIP dev14 đã tải. Không gọi Kaggle, không khởi tạo mô phỏng."""
import ast
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np

ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
LIMITS = (0, 5, 8)
STEPS = 8640
ROOT = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[3] / "reports/tracks"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def schedule(root):
    manifest = json.loads((root/"cases.json").read_text("utf8"))
    plans = {}
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        cells = json.loads((root/name/(name+".ipynb")).read_text("utf8"))["cells"]
        spec = "".join(cells[1]["source"]).splitlines()
        cases = ast.literal_eval(next(s for s in spec if s.startswith("CASES=")).split("=", 1)[1])
        sha = ast.literal_eval("".join(cells[2]["source"]).splitlines()[0].split("=", 1)[1])
        plans[i] = (root/"results"/str(i)/(name+".zip"), cases, sha)
    check(len({v[2] for v in plans.values()}) == 1, "Khác phiên bản gói")
    check(sorted(c for _, cs, _ in plans.values() for c in cs) == sorted(manifest)
          and len(manifest) == 14, "Danh sách ca không khớp")
    return manifest, plans


def read_zip(path, cases, version):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        expected = {f"{c.replace('/', '__')}_{a}.{ext}"
                    for c in cases for a in ARMS for ext in ("json", "npz")}
        check(len(z.namelist()) == len(expected) == 24 and set(z.namelist()) == expected,
              "Thiếu hoặc trùng tệp")
        for c in cases:
            keys = set()
            for a in ARMS:
                stem = c.replace("/", "__")+"_"+a
                r = json.loads(z.read(stem+".json"))
                check((c,a,71004,STEPS,version) == tuple(r[k] for k in
                      ("case","arm","seed","steps","version")), stem+" sai biên nhận")
                keys.add(tuple(r[k] for k in ("initial_sha","occupancy_sha","zone_sha")))
                with np.load(io.BytesIO(z.read(stem+".npz")), allow_pickle=False) as log:
                    arrays = {k: log[k] for k in log.files}
                    for k in ("tmin","score","hour","weekday","people"):
                        check(arrays[k].shape == (STEPS,) and np.isfinite(arrays[k]).all(),
                              stem+" sai dữ liệu "+k)
                    t = arrays["tmin"].astype(float)
                    check(abs(t.min()-273.15-r["tmin"]) < 1e-8, stem+" sai Tmin °C")
                    check(abs(abs(arrays["score"].mean())-r["score"]) < 1e-10, stem+" sai điểm")
                    axis = np.stack([arrays[k] for k in ("hour","weekday","people")])
                    if a == ARMS[0]:
                        base_axis = axis
                    else:
                        check(np.array_equal(axis,base_axis),stem+" lệch trục thời gian hoặc số người")
                    result[c,a] = (t,axis,digest)
            check(len(keys)==1, c+" khác trạng thái hoặc lịch người")
    return result


def measure(t, ref, axis):
    hour, weekday, people = axis
    j = int(np.argmin(t))
    row = dict(tmin_c=float(t[j]-273.15), delta_tmin_c=float(t[j]-ref.min()),
               min_step_1based=j+1, weekday_mon0=int(weekday[j]), hour=float(hour[j]),
               people_at_min=float(people[j]))
    for limit in LIMITS:
        mask, base = t < 273.15+limit, ref < 273.15+limit
        edges = np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int)))
        longest = max(edges[1::2]-edges[::2], default=0)
        row.update({f"{k}_{limit}":float(v)/12 for k,v in {
            "hours":mask.sum(), "delta_h":mask.sum()-base.sum(),
            "new_h":(mask & ~base).sum(), "avoided_h":(base & ~mask).sum(),
            "longest_h":longest, "night_19_06_h":(mask & ((hour>=19)|(hour<6))).sum(),
            "building_occupied_h":(mask & (people>0)).sum()}.items()})
    return row


def save(rows, path):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def analyze(manifest, plans, results, out):
    rows = []
    for i, (_,cases,version) in plans.items():
        data = results[i]
        for c in cases:
            for a in ARMS:
                t,axis,digest = data[c,a]
                rows.append(dict(case=c,climate=c.split("/")[1].split("_")[0],
                                 group=manifest[c]["group"],arm=a,
                                 **measure(t,data[c,"v23c"][0],axis),
                                 batch=i,zip_sha256=digest,version=version))
    check(len(rows)==84,"Chưa đủ 84 lượt")
    groups = []
    for climate in ["all",*sorted({r["climate"] for r in rows})]:
        for a in ARMS:
            sub = [r for r in rows if r["arm"]==a and climate in ("all",r["climate"])]
            worst = min(sub,key=lambda r:r["tmin_c"])
            rec = dict(climate=climate,arm=a,cases=len(sub),tmin_c=worst["tmin_c"],
                       worst_case=worst["case"])
            for n in LIMITS:
                rec[f"cases_lt_{n}"] = sum(r[f"hours_{n}"]>0 for r in sub)
                for f in ("hours","delta_h","new_h","avoided_h","night_19_06_h","building_occupied_h"):
                    k = f"{f}_{n}"
                    rec[k] = sum(round(r[k]*12) for r in sub)/12
                rec[f"longest_h_{n}"] = max(r[f"longest_h_{n}"] for r in sub)
            groups.append(rec)
    save(rows,out/"dev14_E_cases.csv")
    save(groups,out/"dev14_E_summary.csv")
    print("Đã xác minh và tổng hợp 84 lượt.")


def main(root, wait):
    manifest, plans = schedule(root)
    results = {}
    while True:
        status = (root/"status.log").read_text("utf8",errors="replace").splitlines()
        print(time.strftime("%F %T"),status[-1] if status else "Chưa có trạng thái",flush=True)
        for i,(path,cases,version) in plans.items():
            if not path.exists() or i in results:
                continue
            try:
                results[i] = read_zip(path,cases,version)
            except (OSError,zipfile.BadZipFile,EOFError,ValueError,KeyError) as e:
                print("Đang tải dở hoặc sai dữ liệu",i,str(e)[:200],flush=True)
        print("Lô hợp lệ",sorted(results),flush=True)
        if len(results)==7:
            for i,(path,_,_) in plans.items():
                if hashlib.sha256(path.read_bytes()).hexdigest()!=next(iter(results[i].values()))[2]:
                    del results[i]
            if len(results)==7:
                return analyze(manifest,plans,results,OUT)
        if not wait:
            return
        time.sleep(300)


if __name__=="__main__":
    main(ROOT,"--wait" in sys.argv)
