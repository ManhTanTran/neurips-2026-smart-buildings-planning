"""Kiểm tra ZIP Kaggle và tổng hợp kết quả từ log từng bước."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from research.energy.v23c_oat.policy import PARAMS
from research.energy.v23c_oat.metrics import compare

folder = Path(sys.argv[1])
z = zipfile.ZipFile(folder / "v23c_oat.zip")
summary = json.loads(z.read("summary.json"))
lock = json.loads(z.read("lock.json"))
assert summary["complete"] and summary["stage"] == "confirm"
assert summary["params"] == PARAMS == lock["params"]
book = json.loads((ROOT/"notebooks/v23c_oat.ipynb").read_text("utf8"))
assert lock["version"] == summary["version"] == book["cells"][2]["source"][0].split("'")[1]
cases = list(csv.DictReader(io.StringIO(z.read("cases.csv").decode())))
assert len(cases) == 40 and len(lock["traces"]) == 8
arms = {"v23c": [], "H": []}
logs = {}
for row in cases:
    case, seed, arm = row["case"], int(row["seed"]), row["arm"]
    name = f"train_{arm}_{case.replace('/', '_')}_{seed}_2016"
    r = json.loads(z.read(name+".json"))
    raw = z.read(name+".csv.gz")
    assert r["version"] == summary["version"] and r["steps"] == 2016
    assert hashlib.sha256(raw).hexdigest() == r["log_sha"]
    assert r["selected"] == (r["log_sha"] in lock["traces"])
    data = list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode())))
    assert len(data) == 2016 and (case, seed, arm) not in logs
    logs[case, seed, arm] = data
    for k in ("score", "energy", "carbon", "comfort"):
        mean = np.mean([float(x[k]) for x in data])
        assert abs(r[k] - (abs(mean) if k == "score" else mean)) < 1e-12
    arms[arm].append(r)
assert len(set(r["case"] for r in arms["H"])) == 10
assert set(r["seed"] for r in arms["H"]) == {73001, 73002}
for stage, flag in (("confirm", None), ("screen", True), ("unused", False)):
    pair = compare(*[[r for r in group if flag is None or r["selected"] == flag] for group in arms.values()])
    assert pair == summary[stage]["H"]
    print(stage, pair["reference"], pair["candidate"], pair["wins"], pair["same_actions"], pair["pct"])
    print(pair["delta"])
    if flag is None:
        print(pair["worst"], pair.get("bootstrap95"))
for arm, group in arms.items():
    print(arm, {k:np.mean([r[k] for r in group]).item() for k in
                ("energy","carbon","comfort","morning_cost","morning_comfort","recovery_cost","post_cost")})
    print({k:sum(r[k] for r in group) for k in ("eligible","trusted","flush","changed","diff","flush_diff")})
for r in arms["H"]:
    key = r["case"],r["seed"]
    a,b = logs[key+("v23c",)], logs[key+("H",)]
    assert sum(x["action"]!=y["action"] for x,y in zip(a,b)) == r["diff"]
    assert all(x["oat"] == y["oat"] for x,y in zip(a,b))
    print(*key, r["eligible"],sum(x["trusted"]==x["eligible"]=="1" for x in b),r["changed"],r["diff"],r["flush_diff"])
rows = []
climate = lambda r: r["case"].split("/")[1].split("_")[0]
for c in ["all"]+sorted(set(map(climate, arms["v23c"]))):
    group = [r for r in arms["v23c"] if c=="all" or climate(r)==c]
    for window, flags in [("all",[0,1]),("near",[1]),("other",[0])]:
        for h in (15,30,60):
            row = dict(climate=c, window=window, minutes=h)
            for model in ("persist","trend"):
                items = [(r, f"{model}_{h}_{f}_") for r in group for f in flags]
                n = sum(r[p+"n"] for r,p in items)
                row["n"] = n
                for m in ("mae","bias"):
                    row[model+"_"+m] = sum(r[p+"n"]*r[p+m] for r,p in items if r[p+"n"])/n if n else None
            rows.append(row)
with (folder/"forecast.csv").open("w", encoding="utf8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0])
    w.writeheader()
    w.writerows(rows)
for name in ("summary.json","lock.json","cases.csv"):
    z.extract(name,folder)
