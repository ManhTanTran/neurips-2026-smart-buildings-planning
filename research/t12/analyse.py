"""Kiểm tra độc lập kết quả Kaggle, không cần simulator."""
from hashlib import sha256
from pathlib import Path
import io
import json
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from diagnose import PARTS, FIELDS, jobs, tag, check

HERE = Path(__file__).resolve().parent
OLD = (Path(__file__).resolve().parents[2] / "experiments/T11-occupancy-recovery/v6/t11_occupancy_checkpoint.zip")


def compare(folder, recovery_only=False):
    m = json.loads((folder / "t12_manifest.json").read_bytes())
    assert m["files"]["diagnose.py"] == sha256((HERE / "diagnose.py").read_bytes()).hexdigest()
    assert m["checkpoint_sha"] == sha256(OLD.read_bytes()).hexdigest()
    assert m["jobs"] == list(map(list, jobs(m["cases"])))
    if recovery_only:
        from diagnose import summarize
        m["jobs"] = [job for job in m["jobs"] if job[1] == 74112]
        summarize(m["jobs"], folder)
    rows = []
    identities = {}
    with ZipFile(OLD) as old:
        for case, seed, arm in m["jobs"]:
            path = folder / (tag(case, seed, arm) + ".npz")
            with np.load(path) as f:
                n = 2880 if seed == 74112 else 2016
                assert int(f["seed"]) == seed and int(f["steps"]) == n
                data = {k: f[k] for k in (*FIELDS, "lead_scale")}
                check(data, n)
                assert np.all((data["lead_scale"] >= 0.5) & (data["lead_scale"] <= 4))
                ident = tuple(str(f[k]) for k in ("initial_sha", "people_sha", "occupancy_sha"))
                assert identities.setdefault((case, seed), ident) == ident
                if seed == 74112 and arm == "v6":
                    name = case.replace("/", "__") + "_A.npz"
                    raw = old.read(name)
                    assert sha256(raw).hexdigest() == m["traces"][name]
                    with np.load(io.BytesIO(raw)) as cached:
                        for k in (*FIELDS, "commands"):
                            np.testing.assert_array_equal(cached[k], f[k])
                rows.append(pd.DataFrame(data).assign(case=case, seed=seed, arm=arm))
    df = pd.concat(rows, ignore_index=True)
    df["hour"] = df.hour.astype(int)
    keys = ["case", "seed", "arm"]
    cols = [*PARTS, "people", "deviation_people", "lead_scale"]
    cases = df.groupby(keys)[cols].mean()
    recorded = pd.read_csv(folder / "t12_ca.csv").set_index(keys).sort_index()
    np.testing.assert_allclose(cases[list(PARTS)], recorded[list(PARTS)], atol=1e-14)
    hours = df.groupby(keys + ["hour"])[cols].sum()
    recorded = pd.read_csv(folder / "t12_gio.csv").set_index(keys + ["hour"]).sort_index()
    np.testing.assert_allclose(hours[list(PARTS)], recorded[list(PARTS)], atol=1e-13)
    for agg, name in [(cases, "ca"), (hours, "gio")]:
        base = agg.xs("v23c", level="arm")
        other = agg.drop("v23c", level="arm")
        delta = other.rsub(base)[list(PARTS)]
        delta["energy_carbon"] = delta.energy + delta.carbon
        delta.to_csv(HERE / f"chenh_lech_{name}.csv", encoding="utf-8-sig")
    cases.to_csv(HERE / "diem.csv", encoding="utf-8-sig")
    hours[list(PARTS)].to_csv(HERE / "theo_gio.csv", encoding="utf-8-sig")
    print("Đã đối chiếu", len(df), "bước và", len(cases), "lượt.")
    print(cases[list(PARTS)].to_string(float_format=lambda x: f"{x:.9f}"))
    for label, group in df.groupby(df.seed.eq(74112)):
        print("Recovery" if label else "Minneapolis")
        avg = group.groupby("arm")[list(PARTS)].mean()
        print(avg.to_string(float_format=lambda x: f"{x:.10f}"))
        costs = group.groupby(["case", "seed", "hour", "arm"]).comfort.sum().unstack()
        costs["delta"] = costs.v23c - costs.v6
        print(costs.groupby("hour").sum().round(6).to_string())
        print(costs.groupby(["case", "seed"]).sum().round(6).to_string())


if __name__ == "__main__":
    compare(Path(sys.argv[1]), "--recovery" in sys.argv)
