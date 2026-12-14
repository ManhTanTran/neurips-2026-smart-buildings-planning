"""Phân tích sưởi dev14 từ ZIP đã tải. Không gọi simulator hay Kaggle."""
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

ROOT = Path("experiments/v23c/dev14").resolve()
OUT = Path(__file__).resolve().parents[3] / "reports/tracks"
ARMS = ("v23c", "D1", "AM", "A", "AD", "ADB")
COLD = ("minneapolis_4", "fairbanks_6", "denver_1")
N = 8640
PARTS = ("energy", "carbon", "comfort")
METRICS = ("gas_kwh", "cold_person_kmin", "score", *PARTS, "cold_steps", "person_min")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def schedule(root):
    cases = json.loads((root/"cases.json").read_bytes())
    groups = {}
    version = None
    for i in range(1, 8):
        name = f"v23c_dev14_{i}"
        cells = json.loads((root/name/(name+".ipynb")).read_bytes())["cells"]
        cfg, src = ("".join(c["source"]) for c in cells[1:3])
        groups[i] = ast.literal_eval(re.search(r"(?m)^CASES=(.*)$", cfg)[1])
        digest = re.search("EXPECTED = '([a-f0-9]{64})'", src)[1]
        if version is None:
            version = digest
            raw = lzma.decompress(base64.b64decode(src.split("b64decode('")[1].split("'")[0]))
            require(hashlib.sha256(raw).hexdigest() == digest, "Sai SHA mã")
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                require(json.loads(z.read("cases.json")) == cases, "Sai danh sách ca")
        require(version == digest and len(groups[i]) == 2, "Khác gói mã hoặc số ca")
    require(sorted(sum(groups.values(), [])) == sorted(cases) and len(cases) == 14, "Trùng hoặc thiếu ca")
    return version, groups


def validate(r, a, version, case, arm):
    require((r["case"], r["arm"], r["version"], r["seed"], r["steps"]) ==
            (case, arm, version, 71004, N), "Sai biên nhận")
    for key in ("hour", "weekday", "people", "gas_w", "cold", "hot", "deviation_people", "score", *PARTS):
        require(a[key].shape == (N,) and np.isfinite(a[key]).all(), "Sai chuỗi "+key)
    for key in ("score", *PARTS, "cold", "hot"):
        value = a[key].sum() if key in ("cold", "hot") else a[key].mean()
        require(np.isclose(value, r[key], atol=1e-10, rtol=1e-9), "Sai tổng "+key)
    require(np.allclose(a["score"], sum(a[k] for k in PARTS), atol=1e-8, rtol=1e-6), "Sai điểm")
    require(np.allclose(a["cold"]+a["hot"], a["deviation_people"]), "Sai độ lệch")
    require(np.all(a["cold"] >= 0) and np.all(a["people"][a["cold"] > 0] > 0), "Sai thiếu nhiệt")


def load_batch(path, cases, version):
    with zipfile.ZipFile(path) as z:
        stems = {(case, arm):case.replace("/", "__")+"_"+arm for case in cases for arm in ARMS}
        expected = {s+ext for s in stems.values() for ext in (".json", ".npz")}
        require(len(z.namelist()) == 24 and set(z.namelist()) == expected and z.testzip() is None,
                "ZIP sai CRC hoặc thiếu tệp")
        batch = {}
        for (case, arm), stem in stems.items():
            r = json.loads(z.read(stem+".json"))
            with np.load(io.BytesIO(z.read(stem+".npz")), allow_pickle=False) as log:
                a = dict(log)
            validate(r, a, version, case, arm)
            if arm != "v23c":
                ref, base = batch[case, "v23c"]
                for k in ("initial_sha", "occupancy_sha", "zone_sha"):
                    require(r[k] == ref[k], "Khác nguồn "+k)
                for k in ("hour", "weekday", "people"):
                    require(np.array_equal(base[k], a[k]), "Khác chuỗi "+k)
            batch[case, arm] = r, a
    return batch


def windows(a):
    h = a["hour"]
    work = a["weekday"] < 5
    rec = work & (h >= 3) & (h < 10)
    # Mặt nạ cố định theo nền cho cả sáu nhánh, chọn cả buổi có dùng gas.
    day = np.cumsum(np.r_[0, np.diff(h) < 0])
    active = np.unique(day[rec & (a["gas_w"] > 0)])
    yield "all", np.ones(len(h), bool)
    yield "03-10_work", rec
    yield "03-10_gas", rec & np.isin(day, active)
    yield "03-06_work", rec & (h < 6)
    yield "06-10_work", rec & (h >= 6)
    yield "10-19_work", work & (h >= 10) & (h < 19)
    yield "19-03", (h >= 19) | (h < 3)
    yield "06-10", (h >= 6) & (h < 10)
    for hour in range(24):
        yield f"h{hour:02}", (h >= hour) & (h < hour+1)
        yield f"wd{hour:02}", work & (h >= hour) & (h < hour+1)


def metrics(a, mask):
    return dict(steps=int(mask.sum()), gas_kwh=a["gas_w"][mask].sum()/12000,
                cold_person_kmin=5*a["cold"][mask].sum(), person_min=5*a["people"][mask].sum(),
                cold_steps=int((a["cold"][mask] > 0).sum()),
                **{k:a[k][mask].sum()/len(mask) for k in ("score", *PARTS)})


def table(batch):
    rows = []
    for case in sorted({c for c, arm in batch}):
        for label, mask in windows(batch[case,"v23c"][1]):
            for arm in ARMS:
                r, a = batch[case,arm]
                values = metrics(a, mask)
                if arm == "v23c":
                    ref = values
                rows.append(dict(case=case, climate=case.split("/")[1], arm=arm, window=label,
                                 **values, **{"d_"+k:values[k]-ref[k] for k in METRICS}))
    return pd.DataFrame(rows)


def aggregate(df):
    cold = df.climate.isin(COLD)
    blocks = {"dev14":df, "cold7":df[cold], "other7":df[~cold], **dict(tuple(df.groupby("climate")))}
    output = []
    for group, block in blocks.items():
        by = block.groupby(["arm","window"])
        means = by.mean(numeric_only=True)
        means["cases"] = by.size()
        means["worse_cold"] = by.d_cold_person_kmin.apply(lambda x:(x > 1e-8).sum())
        means["worse_gas"] = by.d_gas_kwh.apply(lambda x:(x > 1e-8).sum())
        means["worst_cold"] = by.d_cold_person_kmin.max()
        output.append(means.reset_index().assign(group=group))
    return pd.concat(output,ignore_index=True)


def main(root):
    version, groups = schedule(root)
    print("Gói mã", version)
    data = {}
    print((root/"status.log").read_text("utf8").splitlines()[-1])
    for i, cases in groups.items():
        path = root/"results"/str(i)/f"v23c_dev14_{i}.zip"
        if not path.exists():
            continue
        try:
            data.update(load_batch(path, cases, version))
            print("Đã kiểm tra lô", i)
        except (OSError, EOFError, zipfile.BadZipFile, ValueError, KeyError) as err:
            print("Lô chưa đọc được", i, err)
    print("Số lượt hợp lệ", len(data))
    if len(data) != 84:
        return 2
    df = table(data)
    summary = aggregate(df)
    for name, block in (("cases",df),("summary",summary)):
        block.to_csv(OUT/f"dev14_G_{name}.csv",index=False,encoding="utf-8-sig")
    print("Đã ghi hai CSV dev14 G")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT))
