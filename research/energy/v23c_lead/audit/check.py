"""Kiểm tra ngoại tuyến ZIP của lượt Kaggle, chạy từ thư mục gốc."""
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np

from ..cases import SCREEN, TRAIN
from ..metrics import compare
from ..policy import PARAMS

folder = Path("experiments/energy/v23c_lead")
z = zipfile.ZipFile(folder / "v23c_lead.zip")
assert z.testzip() is None
assert z.read("version.txt").decode() == "6d7135694150479c582306dcedf7c39e13af432e41edb6b512c7214e3c202452"


def read(key):
    return json.loads(z.read(key + ".json"))


lock = read("lock")
assert lock["mode"] == "early" and lock["params"] == PARAMS
assert lock["screen_sha"] == hashlib.sha256(z.read("screen.json")).hexdigest()
checked = set()
summary = {}
for stage, modes, cases, seeds in (("screen", ["early", "both"], SCREEN, [73001]),
                                   ("confirm", ["early"], TRAIN, [73001, 73002])):
    arms = {}
    for mode in ["v23c", *modes]:
        rows = read(stage + "_" + mode)
        arms[mode] = rows
        assert {(r["case"], r["seed"]) for r in rows} == {(c, s) for c in cases for s in seeds}
        for r in rows:
            case, seed = r["case"], r["seed"]
            path = f"{mode}/{case}/{seed}-2016/"
            assert r == read(path + "receipt") and r["params"] == PARAMS and r["mode"] == mode
            assert r["selected"] == (case in SCREEN and seed == 73001)
            if path in checked:
                continue
            checked.add(path)
            raw = z.read(path + "steps.csv")
            assert hashlib.sha256(raw).hexdigest() == r["csv_sha"]
            trace = list(csv.DictReader(io.StringIO(raw.decode())))
            assert len(trace) == r["steps"] == 2016
            parts = np.array([[float(t[k]) for k in ("score", "comfort", "energy", "carbon")] for t in trace])
            assert np.isfinite(parts).all()
            np.testing.assert_allclose(parts[:, 0], parts[:, 1:].sum(1), atol=1e-8, rtol=1e-6)
            np.testing.assert_allclose(abs(parts[:, 0].mean()), r["score"], atol=1e-14)
            np.testing.assert_allclose(parts[:, 1:].mean(0), [r[k] for k in ("comfort", "energy", "carbon")])
            assert sum(t["changed"] == "True" for t in trace) == r["changed"]
            if mode == "both":
                assert not any(t["new_min"] and float(t["new_min"]) < float(t["base_min"]) for t in trace)
            if stage == "confirm" or mode != "both":
                key = (case, seed)
                if key not in summary:
                    summary[key] = {"case": case, "seed": seed, "selected": r["selected"]}
                record = summary[key]
                for field in ["score", "first2", "pre_kwh", "changed", "mornings", "score_06_10"]:
                    record[mode+"_"+field] = r[field]
                record[mode+"_ontime"] = sum(t["on_time"] == "True" for t in trace)
                record[mode+"_commands"] = len(r["pre_commands"])
                record[mode+"_pre_score"] = sum(float(t["score"]) for t in trace if t["pre"] == "True") / 2016
                record[mode+"_06_10_comfort"] = sum(float(t["comfort"]) for t in trace
                                                    if 6 <= int(t["timestamp"][11:13]) < 10) / 2016
                if mode == "early":
                    base = list(csv.DictReader(io.StringIO(z.read(path.replace("early/", "v23c/")+"steps.csv").decode())))
                    assert all(a["timestamp"] == b["timestamp"] for a, b in zip(trace, base, strict=True))
                    changes = [a for a, b in zip(trace, base) if a["changed"] == "True" and a["action"] != b["action"]]
                    record["direct_changes"] = len(changes)
                    record["cold_changes"] = sum(t["cold_command"] == "True" for t in changes)
    for mode in modes:
        calc = compare(arms["v23c"], arms[mode], stage == "confirm")
        stored = read(stage)[mode]
        for field in ("baseline", "candidate", "delta", "pairs", "wins", "pct", "cluster_ci95"):
            assert calc.get(field) == stored.get(field)
    if stage == "screen":
        assert [r["action_sha"] for r in arms["early"]] == [r["action_sha"] for r in arms["both"]]
assert len(checked) == 44
with (folder / "v23c_lead_pairs.csv").open("w", encoding="utf-8-sig", newline="") as stream:
    writer = csv.DictWriter(stream, list(next(iter(summary.values()))))
    writer.writeheader()
    writer.writerows(summary.values())
print("Đã kiểm tra", len(checked), "lượt và", len(summary), "cặp.")
for label, rows in [("Tổng", list(summary.values())), ("Ngoài sàng", [v for v in summary.values() if not v["selected"]]),
                    *[(key, [v for v in summary.values() if key in (v["case"], v["seed"])]) for key in [73001,73002,*TRAIN]]]:
    def values(name):
        return np.array([sum(r[m+"_"+name] for r in rows) for m in ("v23c", "early")])
    x,y = values("score")
    print(label, "Δ %", round(100*(y/x-1),5), "đúng giờ", values("ontime"), values("mornings"),
          "đổi lịch",values("changed")[1], "đổi lệnh",sum(r["direct_changes"] for r in rows),
          "lạnh",sum(r["cold_changes"] for r in rows), "Δ kWh",round(np.diff(values("pre_kwh"))[0]/len(rows),2))
    if label == "Tổng":
        for k in ["pre_score","06_10_comfort","score_06_10","first2","commands"]:
            print(k, values(k)/len(rows))
