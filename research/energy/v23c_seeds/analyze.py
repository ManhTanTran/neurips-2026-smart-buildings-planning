"""Kiểm toán ZIP Kaggle và xuất bảng tổng hợp, không gọi simulator."""
import csv
import gzip
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = (73001, 73002, 74111, 74112)
FIELDS = ("score", "comfort", "energy", "carbon", "mean_people", "peak", "first_hour",
          "morning_score", "morning_comfort")


def verify(archive):
    with zipfile.ZipFile(archive) as z:
        summary = json.loads(z.read("summary.json"))
        assert summary["complete"] and summary["runs"] == 40 and summary["controls"] == 4
        assert summary["params"] == json.loads((HERE / "g01-02.json").read_text("utf8"))["params"]
        rows = []
        for name in sorted(z.namelist()):
            if name == "summary.json" or not name.endswith(".json"):
                continue
            r = json.loads(z.read(name))
            assert r["version"] == summary["version"] and r["arm"] == "v23c"
            log = z.read(name[:-5] + ".csv.gz")
            assert hashlib.sha256(log).hexdigest() == r["log_sha"]
            data = list(csv.DictReader(io.StringIO(gzip.decompress(log).decode())))
            assert len(data) == r["steps"] == 2016
            total = np.array([float(t["total"]) for t in data], dtype="<f8")
            assert hashlib.sha256(total.tobytes()).hexdigest() == r["occupancy_sha"]
            assert hashlib.sha256("".join(t["zones"] for t in data).encode()).hexdigest() == r["zone_sha"]
            for k in ("score", "comfort", "energy", "carbon"):
                value = np.mean([float(t[k]) for t in data])
                assert abs(r[k] - (abs(value) if k == "score" else value)) < 1e-12
            rows.append(r)
        assert len(rows) == len(list(csv.DictReader(io.StringIO(z.read("cases.csv").decode())))) == 44
        return rows, summary


def aggregate(rows):
    return {k: dict(mean=float(x.mean()), sd=float(x.std(ddof=1)), low=float(x.min()), high=float(x.max()))
            for k in FIELDS if (x := np.array([r[k] for r in rows])).size}


def analyze(rows, summary):
    ref = {(r["case"], r["seed"]): r for r in json.loads((HERE/"t6_reference.json").read_text("utf8"))}
    main = [r for r in rows if r["suite"] != "atlanta_csv"]
    cases = sorted({k[0] for k in ref})
    index = {(r["case"], r["seed"]): r for r in main}
    assert len(main) == 40 and set(index) == {(c, s) for c in cases for s in SEEDS}
    assert all(summary["by_case"][c]["initial_sha"] == 1 for c in cases)
    paired = [r for r in rows if r["suite"] == "atlanta_csv"]
    assert {r["seed"] for r in paired} == set(SEEDS)
    out = dict(summary, groups={}, control={}, reference={})
    for r in paired:
        base = index[r["case"], r["seed"]]
        out["control"][r["seed"]] = dict(same_total=r["occupancy_sha"] == base["occupancy_sha"],
            same_zones=r["zone_sha"] == base["zone_sha"], delta=r["score"] - base["score"])
    for key, old in ref.items():
        r = index[key]
        out["reference"][str(key)] = dict(delta=r["score"]-old["score"],
            **{k: r[k] == old[k] for k in ("initial_sha", "action_sha", "occupancy_sha")})
    groups = {"all": main, "screen": [r for r in main if r["suite"] == "screen"],
              "rest": [r for r in main if r["suite"] == "rest"],
              "t6": [index[k] for k in ref], "extra": [r for r in main if r["seed"] in SEEDS[2:]]}
    groups.update({c: [index[c,s] for s in SEEDS] for c in cases})
    groups.update({str(s): [index[c,s] for c in cases] for s in SEEDS})
    for key, group in groups.items():
        out["groups"][key] = aggregate(group)
    matrix = np.array([[index[c,s]["score"] for s in SEEDS] for c in cases])
    assert np.isclose(matrix.var(axis=1).sum()/100, summary["independent"]["sd"]**2, atol=1e-18)
    assert np.isclose(matrix.mean(axis=0).std(), summary["common"]["sd"])
    out["variance_share"] = dict(zip(cases, (matrix.var(axis=1)/matrix.var(axis=1).sum()).tolist()))
    return out


if __name__ == "__main__":
    archive = Path(sys.argv[1])
    rows, summary = verify(archive)
    result = analyze(rows, summary)
    archive.with_name("analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf8")
    with archive.with_name("groups.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "metric", "mean", "sd", "min", "max"])
        for group, metrics in result["groups"].items():
            for metric, stats in metrics.items():
                w.writerow([group, metric, *stats.values()])
    print("Đã xác minh 44 lượt và xuất bảng tổng hợp.")
