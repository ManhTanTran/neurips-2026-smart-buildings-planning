import csv, io, json, gzip, hashlib, zipfile, statistics as st
from pathlib import Path
root=Path(__file__).resolve().parent
import sys
z=zipfile.ZipFile(sys.argv[1])
assert not z.testzip()
s=json.loads(z.read("summary.json"))
winner=s["locked"]
assert s["complete"] and s["stage"]=="confirm"
rows=list(csv.DictReader(io.StringIO(z.read("cases.csv").decode())))
assert len(rows)==44
data={}
for row in rows:
    name="train_"+row["arm"]+"_"+row["case"].replace("/","_")+"_"+row["seed"]+"_2016"
    x=json.loads(z.read(name+".json"))
    assert x["version"]==s["version"]
    log=z.read(name+".csv.gz")
    assert hashlib.sha256(log).hexdigest()==x["log_sha"]
    a=list(csv.DictReader(io.StringIO(gzip.decompress(log).decode())))
    assert len(a)==x["steps"]==2016
    assert abs(abs(st.mean(float(v["score"]) for v in a))-x["score"])<1e-10
    assert all(not int(v["changed"]) or not (int(v["now"]) or int(v["flush"])) for v in a)
    key=(x["case"],x["seed"],x["steps"],x["initial_sha"],x["occupancy_sha"])
    group=data.setdefault(x["arm"],{})
    assert key not in group
    group[key]=x
    if "1015" in name or "1014" in name:
        print(name, *(f"{k}={x[k]}" for k in ("changed","changed_heat","reached_min","morning_cost","morning_comfort","morning_cold","occupied_cold","mixed_steps","night_cost","next_cost")), "số mẫu tối đa", max(int(v["samples"]) for v in a))
assert len(data[winner])==20 and data[winner].keys()==data["v23c"].keys()
print("SHA",s["version"],"khóa",winner)
for label in ["screen","confirm","unused"]:
    for arm,r in s[label].items():
        print(label,arm,len(r["pairs"]),r["reference"],r["candidate"],r["pct"],r["wins"],r["same_actions"],r["worst"]["case"],r["worst"]["seed"],r["worst"]["score"],r.get("bootstrap95"))
        if label!="screen":
            print(r["delta"])
for case in sorted({k[0] for k in data[winner]}):
    def mean(arm,field):
        return st.mean(r[field] for k,r in data[arm].items() if k[0]==case)
    print(case, mean("v23c","score"), mean(winner,"score"), *(mean(winner,k)-mean("v23c",k) for k in ("score","energy","carbon","comfort","changed","changed_heat")))
for name in ["cases.csv","summary.json","lock.json"]:
    assert z.read(name) == (root/name).read_bytes(), name
print("Đã kiểm tra 44 lượt và ba tệp kết quả heating.")
