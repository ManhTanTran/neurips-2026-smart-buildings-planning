"""Đối chiếu ngoại tuyến ADB − AD. Không gọi Kaggle hay simulator."""
import ast
import base64
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import sys
import zipfile

import numpy as np
import pandas as pd

DATA = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[3] / "reports/tracks"
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
COSTS = ("score", "energy", "carbon", "comfort")
FIELDS = (*COSTS, "hot", "cold", "hour", "weekday", "people", "tmin", "deviation_people")
HASHES = ("initial_sha", "occupancy_sha", "zone_sha")
N = 8640


def check(ok, message):
    if not ok:
        raise ValueError(message)


def manifest():
    cases = json.loads((DATA / "cases.json").read_text(encoding="utf8"))
    batches = {}
    versions = set()
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        cells = json.loads((DATA / name / (name + ".ipynb")).read_text(encoding="utf8"))["cells"]
        cfg, src = ("".join(c["source"]) for c in cells[1:3])
        group = ast.literal_eval(re.search(r"(?m)^CASES\s*=\s*(.*)", cfg)[1])
        bundle = lzma.decompress(base64.b64decode(re.search(r"b64decode\('([^']+)'", src)[1]))
        version = hashlib.sha256(bundle).hexdigest()
        check(version in src and len(group) == 2, name)
        with zipfile.ZipFile(io.BytesIO(bundle)) as z:
            check(json.loads(z.read("cases.json")) == cases, "Khác danh sách ca")
        batches[i] = group
        versions.add(version)
    check(len(versions) == 1 and len(cases) == 14 and
          set(sum(batches.values(), [])) == set(cases), "Lệch phiên bản hoặc ca")
    return cases, batches, versions.pop()


def validate(row, t, n=N):
    for name in FIELDS:
        check(t[name].shape == (n,) and np.isfinite(t[name]).all(), f"Sai trace {name}")
    check(((t["hour"] >= 0) & (t["hour"] < 24)).all(), "Giờ không hợp lệ")
    np.testing.assert_allclose(t["score"], t["energy"] + t["carbon"] + t["comfort"],
                               rtol=1e-6, atol=1e-8)
    np.testing.assert_allclose(t["hot"] + t["cold"], t["deviation_people"], atol=1e-7)
    for k in COSTS:
        avg = t[k].mean()
        np.testing.assert_allclose(abs(avg) if k == "score" else avg, row[k], rtol=1e-10, atol=1e-12)
    for k in ("hot", "cold"):
        np.testing.assert_allclose(t[k].sum(), row[k], atol=1e-8)
    np.testing.assert_allclose(t["tmin"].min()-273.15, row["tmin"], atol=1e-8)


def pair(left, right, a, b):
    for k in ("case", "seed", "steps", "version", *HASHES):
        check(left[k] == right[k], f"Khác {k}")
    for k in ("hour", "weekday", "people"):
        np.testing.assert_array_equal(a[k], b[k])
    row = {k: left[k] for k in ("case", "seed", "steps", "version", *HASHES)}
    row["building"] = left["case"].split("/")[0]
    row["changed"] = left["action_sha"] != right["action_sha"]
    if not row["changed"]:
        for k in FIELDS:
            np.testing.assert_array_equal(a[k], b[k])
    for tag, receipt in (("AD", left), ("ADB", right)):
        for k in ("action_sha", "score", "seconds", "margin_changes", "lead_changes", "tmin"):
            row[f"{tag}_{k}"] = receipt[k]
    morning = (a["hour"] >= 6) & (a["hour"] < 10)
    for k in (*COSTS, "hot", "cold"):
        # Chi phí đóng góp vào cả lượt. Độ lệch tích phân theo người·K·phút.
        scale = 5 if k in ("hot", "cold") else 1 / len(morning)
        diff = (b[k] - a[k]) * scale
        row[k] = float(diff.sum())
        row["am_" + k] = float(diff[morning].sum())
        row["other_" + k] = float(diff[~morning].sum())
        for tag, start, end in (("pre",0,6), ("day",10,18), ("late",18,24)):
            mask = (a["hour"] >= start) & (a["hour"] < end)
            row[tag + "_" + k] = float(diff[mask].sum())
    for tag, trace in (("AD", a), ("ADB", b)):
        row[tag + "_am_cost"] = float(trace["score"][morning].sum() / len(morning))
    check(abs(row["score"] - (right["score"] - left["score"])) < 1e-12, "Lệch dấu điểm")
    row["score"] = right["score"] - left["score"]
    row["pct"] = row["score"] * 100 / left["score"]
    row["win"] = row["score"] < -1e-12
    row["loss"] = row["score"] > 1e-12
    return row


def batch(path, group, version):
    rows = []
    before = path.stat()
    with zipfile.ZipFile(path) as z:
        expected = {case.replace("/", "__") + "_" + arm + ext
                    for case in group for arm in ARMS for ext in (".npz", ".json")}
        check(len(z.namelist()) == 24 and set(z.namelist()) == expected, "Thiếu hoặc trùng tệp")
        for case in group:
            receipts, traces = {}, {}
            for arm in ARMS:
                prefix = case.replace("/", "__") + "_" + arm
                r = json.loads(z.read(prefix + ".json"))
                check((r["case"], r["arm"], r["steps"], r["seed"], r["version"]) ==
                      (case, arm, N, 71004, version), prefix)
                for k in (*HASHES, "action_sha"):
                    check(re.fullmatch("[0-9a-f]{64}", r[k]), k)
                with np.load(io.BytesIO(z.read(prefix + ".npz")), allow_pickle=False) as f:
                    t = {k: f[k] for k in f.files}
                validate(r, t, N)
                receipts[arm], traces[arm] = r, t
            check(len({tuple(r[k] for k in HASHES) for r in receipts.values()}) == 1, case)
            rows.append(pair(receipts["AD"], receipts["ADB"], traces["AD"], traces["ADB"]))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    after = path.stat()
    check((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns), "Đang tải")
    return [dict(r, zip_sha=digest) for r in rows]


def stats(df):
    by = df.groupby("building")[["score", "AD_score"]].sum()
    by["n"] = df.groupby("building").size()
    rng = np.random.default_rng(71004)
    blocks = by.to_numpy()[rng.integers(len(by), size=(20000, len(by)))].sum(axis=1)
    ci = np.quantile(blocks[:, 0] / blocks[:, 2], [.025, .975])
    best = by.score.idxmin()
    savings = (-df.score).clip(lower=0).sum()
    return dict(pct=100*df.score.sum()/df.AD_score.sum(), ci=ci.tolist(),
                best=best, without=df[df.building != best].score.mean(),
                gross=savings, share=-df.score.min()/savings if savings else None,
                top2=-df.score.clip(upper=0).nsmallest(2).sum()/savings if savings else None)


def main():
    cases, groups, version = manifest()
    rows = []
    print((DATA / "status.log").read_text(encoding="utf8").splitlines()[-1])
    for i, group in groups.items():
        path = DATA / f"results/{i}/v23c_dev14_{i}.zip"
        try:
            part = batch(path, group, version)
        except FileNotFoundError:
            continue
        except (zipfile.BadZipFile, OSError, EOFError, ValueError, KeyError, AssertionError) as exc:
            print("Lô chưa hợp lệ", i, str(exc)[:200])
            continue
        rows.extend(dict(r, batch=i, group=cases[r["case"]]["group"]) for r in part)
    print("Số lô hợp lệ", len(rows)//2, flush=True)
    if len(rows) != 14:
        sys.exit(2)
    df = pd.DataFrame(rows).sort_values("case")
    df.to_csv(OUT / "dev14_B.csv", index=False, lineterminator="\n")
    print(stats(df))
    print(df[["case","changed","score","pct","am_score","other_score","comfort","hot","cold"]].to_string(index=False))
    print(df.mean(numeric_only=True).to_string())


if __name__ == "__main__":
    main()
