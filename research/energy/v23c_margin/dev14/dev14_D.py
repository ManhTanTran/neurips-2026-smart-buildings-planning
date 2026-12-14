"""Đọc ZIP dev_14 đã tải, kiểm tra biên nhận và phân tích từng giờ."""
import ast
import base64
import csv
import hashlib
import io
import json
import lzma
from pathlib import Path
import re
import sys
import zipfile

import numpy as np

DATA = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[4] / "reports/tracks"
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
PAIRS = (("D1", "v23c"), ("AM", "v23c"), ("AM", "D1"))
PARTS = ("comfort", "energy", "carbon")
METRICS = ("score", *PARTS, "hot", "cold", "fan_w", "cooling_w")
SHA = ("initial_sha", "occupancy_sha", "zone_sha")
STEPS = 8640


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def plan():
    groups = json.loads((DATA / "cases.json").read_bytes())
    batches = {}
    versions = set()
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        book = json.loads((DATA / name / (name + ".ipynb")).read_bytes())
        config, source = ["".join(c["source"]) for c in book["cells"][1:3]]
        cases = ast.literal_eval(re.search(r"(?m)^CASES=(.*)$", config)[1])
        require(len(cases) == 2, name)
        batches[i] = cases
        payload = lzma.decompress(base64.b64decode(re.search(r"b64decode\('([^']+)", source)[1]))
        version = digest(payload)
        require(version == re.search("EXPECTED = '([^']+)", source)[1], name)
        versions.add(version)
        if i == 1:
            with zipfile.ZipFile(io.BytesIO(payload)) as code:
                require(json.loads(code.read("cases.json")) == groups, "Sai tập ca")
                policy = code.read("policy.py")
                require(b"else self.late_offset" in policy and b"late_offset = -.015" in policy
                        and b"class Morning(Margin):\n    late_offset=0." in
                        code.read("benchmark.py").replace(b"\r\n", b"\n"), "Sai cấu hình AM")
                for case, info in groups.items():
                    prefix = f"data/{case}/"
                    for filename in ("zone_map.npy", "floor_plan.npy"):
                        require(digest(code.read(prefix + filename)) == info["hashes"][filename], case)
                    gin = code.read(prefix + "config.gin").decode()
                    for key, hour in (("morning", 6), ("evening", 19)):
                        require(float(re.search(rf"(?m)^{key}_start_hour = ([\d.]+)", gin)[1]) == hour, case)
    require(len(versions) == 1 and len(groups) == 14 and
            set(sum(batches.values(), [])) == set(groups), "Các lô không khớp")
    return groups, batches, versions.pop()


def validate(row, t, version, case, arm):
    require((row["case"], row["arm"], row["seed"], row["steps"], row["version"]) ==
            (case, arm, 71004, STEPS, version), f"Sai biên nhận {case} {arm}")
    for key in (*SHA, "action_sha"):
        require(re.fullmatch("[a-f0-9]{64}", row[key]), key)
    for k, v in t.items():
        require(v.shape == (STEPS,) and np.isfinite(v).all(), f"Sai chuỗi {case} {arm} {k}")
    require(((t["hour"] >= 0) & (t["hour"] < 24)).all(), "Sai giờ")
    np.testing.assert_allclose(t["score"], sum(t[k] for k in PARTS), atol=1e-8, rtol=1e-6)
    np.testing.assert_allclose(t["deviation_people"], t["hot"] + t["cold"], atol=1e-7)
    computed = dict(score=abs(t["score"].mean()), hot=t["hot"].sum(), cold=t["cold"].sum(),
                    tmin=t["tmin"].min() - 273.15, **{k: t[k].mean() for k in PARTS})
    for k, v in computed.items():
        require(np.isclose(row[k], v, rtol=1e-9, atol=1e-11), f"Sai {case} {arm} {k}")
    require(t["score"].mean() >= 0, "Cần đổi cách phân bổ dấu theo giờ")


def check_pair(ref, new):
    for k in ("case", "steps", "seed", "version", *SHA):
        require(ref[0][k] == new[0][k], f"Khác {k} ở {new[0]['case']}")
    for k in ("hour", "weekday", "people"):
        np.testing.assert_array_equal(ref[1][k], new[1][k])


def batch(blob, cases, version):
    results = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if len(z.namelist()) != len(cases)*12 or z.testzip() is not None:
            raise zipfile.BadZipFile("Sai số tệp hoặc CRC")
        for case in cases:
            for arm in ARMS:
                name = case.replace("/", "__") + "_" + arm
                row = json.loads(z.read(name + ".json"))
                with np.load(io.BytesIO(z.read(name + ".npz")), allow_pickle=False) as arrays:
                    t = dict(arrays)
                validate(row, t, version, case, arm)
                if arm != "v23c":
                    check_pair(results[case, "v23c"], (row, t))
                if arm in ARMS[:3]:
                    results[case, arm] = row, t
    return results


def violation(delta):
    return delta["comfort"] > .25 * max(0., -delta["energy"] - delta["carbon"]) + 1e-12


def analyze(data, groups):
    pairs, hours = [], []
    for case, info in sorted(groups.items()):
        for arm, ref in PAIRS:
            x, a = data[case, arm]
            y, b = data[case, ref]
            meta = dict(case=case, group=info["group"], arm=arm, ref=ref)
            delta = {k: x[k] - y[k] for k in ("score", *PARTS)}
            pairs.append(dict(**meta, seed=x["seed"], steps=x["steps"], base=y["score"],
                              candidate=x["score"], **delta, pct=100*delta["score"]/y["score"],
                              violation=int(violation(delta)), seconds=x["seconds"]-y["seconds"],
                              margin_changes=x["margin_changes"], same_actions=x["action_sha"]==y["action_sha"],
                              **{k: x[k] for k in SHA}))
            h = a["hour"].astype(int)
            for hour in range(24):
                mask = h == hour
                # Điểm đóng góp trên toàn lượt. Nóng/lạnh theo người × K × phút.
                stats = {k: float((a[k][mask]-b[k][mask]).sum()) *
                         (5 if k in ("hot", "cold") else 1 / len(h)) for k in METRICS}
                hours.append(dict(**meta, hour=hour, steps=int(mask.sum()),
                                  base=float(b["score"][mask].sum()/len(h)), **stats))
            require(abs(sum(r["score"] for r in hours[-24:])-delta["score"]) < 1e-12, case)
    return pairs, hours


def summary(rows):
    buildings = sorted({r["case"].split("/")[0] for r in rows})
    clusters = [[r["score"] for r in rows if r["case"].split("/")[0] == b] for b in buildings]
    sums = np.array([sum(v) for v in clusters])
    sizes = np.array([len(v) for v in clusters])
    best = np.argmin(sums/sizes)
    ids = np.random.default_rng(42).integers(len(clusters), size=(20000, len(clusters)))
    bootstrap = sums[ids].sum(axis=1)/sizes[ids].sum(axis=1)
    means = {k: float(np.mean([r[k] for r in rows])) for k in ("score", *PARTS, "base", "candidate", "seconds")}
    return dict(**means, pct=100*means["score"]/means["base"], wins=sum(r["score"] < 0 for r in rows),
                violations=sum(r["violation"] for r in rows), best=buildings[best],
                without_best=float((sums.sum()-sums[best])/(sizes.sum()-sizes[best])),
                ci=np.quantile(bootstrap, [.025,.975]).tolist())


def main():
    groups, batches, version = plan()
    data, hashes = {}, {}
    print((DATA/"status.log").read_text("utf-8-sig").splitlines()[-1])
    for i, cases in batches.items():
        path = DATA / "results" / str(i) / f"v23c_dev14_{i}.zip"
        if not path.is_file():
            continue
        try:
            blob = path.read_bytes()
            data.update(batch(blob, cases, version))
            hashes[i] = digest(blob)
        except (OSError, EOFError, zipfile.BadZipFile) as e:
            print("ZIP có thể đang tải", i, e)
    print("Lô đã xác minh", sorted(hashes))
    if len(hashes) < 7:
        return 2
    pairs, hours = analyze(data, groups)
    for name, rows in (("pairs",pairs), ("hours",hours)):
        with (OUT/f"dev14_D_{name}.csv").open("w",encoding="utf-8-sig",newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for arm, ref in PAIRS:
        print(arm, ref, summary([r for r in pairs if (r["arm"],r["ref"]) == (arm,ref)]))
    print("SHA gói và các lô", version, hashes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
