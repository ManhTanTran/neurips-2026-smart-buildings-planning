"""Đối chiếu các lượt Kaggle, xuất chênh lệch theo từng khung giờ."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
import pandas as pd

from extended import dx, PLAN, TESTS, HASHES

HERE = Path(__file__).resolve().parent
base = (Path(__file__).resolve().parents[2] / "experiments/T12-step1")
old = base / "results"
new = base / "abcd-results"
windows = [(0, 24), (4, 6), (6, 9), (9, 19)]
parts = list(dx.PARTS)
keys = ["case", "seed", "arm", "start", "end"]


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def main():
    m = json.loads((new / "t12_manifest.json").read_bytes())
    assert m["jobs"] == list(map(list, PLAN)) and m["tests"] == list(map(list, TESTS))
    prev = json.loads((old / "t12_manifest.json").read_bytes())
    for name in ("controller.py", "breakdown.py"):
        assert m["files"][name] == prev["files"][name]
    assert m["files"]["extended.py"] == sha(HERE / "extended.py")
    rows, hashes, measured = [], [], []
    references = {}
    for case, seed, arm in [job for job in prev["jobs"] if job[1] == 74112] + PLAN:
        cached = seed == 74112 and arm in ("v6", "v23c")
        path = (old if cached else new) / (dx.tag(case, seed, arm) + ".npz")
        digest = sha(path)
        if cached and case in m["controls"]:
            assert digest == m["controls"][case][arm]
        n = 2880 if seed == 74112 else 2016
        with np.load(path) as f:
            assert int(f["seed"]) == seed and int(f["steps"]) == n
            data = {k: f[k] for k in (*dx.FIELDS, "lead_scale")}
            dx.check(data, n)
            assert np.all((data["lead_scale"] >= 0.5) & (data["lead_scale"] <= 4))
            ident = tuple(str(f[k]) for k in HASHES)
            ref, people = references.setdefault((case, seed), (ident, f["people"]))
            assert ident == ref
            np.testing.assert_array_equal(people, f["people"])
            if arm == "d":
                sample = new / "thu" / path.name
                with np.load(sample) as s:
                    assert int(s["steps"]) == 4 and str(s["initial_sha"]) == ident[0]
                    for key in (*dx.FIELDS, "lead_scale", "commands"):
                        np.testing.assert_array_equal(s[key], f[key][:4])
            hashes.append(dict(case=case, seed=seed, arm=arm, sha256=digest,
                               **dict(zip(HASHES, ident)), source="recovery" if cached else "abcd"))
        for start, end in windows:
            mask = (data["hour"] >= start) & (data["hour"] < end)
            count = int(mask.sum())
            assert count == n * (end-start) // 24
            rows.append(dict(case=case, seed=seed, arm=arm, start=start, end=end, steps=count,
                             **{k: data[k][mask].mean() for k in (*parts, "people", "deviation_people", "lead_scale")}))
        minute = (np.rint(data["hour"] * 60).astype(int) + 5) % 1440
        for start, end in windows + [(6, 6.5), (6.5, 7), (7, 8), (6, 8), (8, 10), (6, 10), (17, 19)]:
            use = (minute >= start * 60) & (minute < end * 60)
            assert use.sum() == n * (end - start) / 24
            measured.append(dict(case=case, seed=seed, arm=arm, start=start, end=end, steps=int(use.sum()),
                                 **{k: data[k][use].sum() / n * 1e6 for k in parts}))
    means = pd.DataFrame(rows).set_index(keys).sort_index()
    actual = pd.read_csv(new / "t12_khung.csv").set_index(keys).sort_index()
    assert len(actual) == 80 and len(means) == 144
    np.testing.assert_allclose(actual[parts], means.loc[actual.index, parts], atol=1e-14, rtol=1e-11)
    delta = []
    for (case, seed, arm, start, end), x in means.iterrows():
        if arm == "v23c":
            continue
        v = means.loc[(case, seed, "v23c", start, end)]
        effects = {k: v[k] - x[k] for k in parts}
        delta.append(dict(case=case, seed=seed, arm=arm, start=start, end=end,
                          steps=int(x.steps), **effects, energy_carbon=effects["energy"] + effects["carbon"],
                          **{"sum_" + k: value * int(x.steps) for k, value in effects.items()}))
    effects = pd.DataFrame(delta)
    assert len(effects) == 104
    for name, frame in [("kiem_tra_abcd", pd.DataFrame(hashes)), ("diem_khung", means.reset_index()),
                        ("hieu_khung", effects)]:
        frame.to_csv(HERE / (name + ".csv"), index=False, encoding="utf-8-sig")
    reward = pd.DataFrame(measured).set_index(keys).sort_index()
    delta = []
    for (case, seed, arm, start, end), x in reward.iterrows():
        if arm == "v23c":
            continue
        diff = reward.loc[(case, seed, "v23c", start, end)] - x
        delta.append(dict(case=case, seed=seed, arm=arm, start=start, end=end,
                          steps=int(x.steps), **{k: diff[k] for k in parts}))
    reward.to_csv(HERE / "diem_reward_micro.csv", encoding="utf-8-sig")
    pd.DataFrame(delta).to_csv(HERE / "hieu_reward_micro.csv", index=False, encoding="utf-8-sig")
    print("Đã đối chiếu đủ", len(hashes), "lượt và", int(means.query("start == 0").steps.sum()), "bước.")
    print(effects[effects.case.isin([c for c, _ in TESTS_CASES])].iloc[:, :10].to_string(index=False, float_format=lambda x: f"{x:.8f}"))


TESTS_CASES = [(c, s) for c, s, _ in TESTS]
if __name__ == "__main__":
    main()
