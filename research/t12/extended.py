"""T12 · Bốn ca thử ngắn phải hoàn tất trước khi chạy dài."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
import diagnose as dx

dx.GROUPS["d"] = ("ELECTRIC_WEIGHT",)
CASES = [(dx.MINN, 73001), (dx.MINN, 73002),
         ("building_1028/singapore_4", 74112), ("building_1015/phoenix_5", 74112)]
PLAN = [(case, seed, arm) for case, seed in CASES
        for arm in (tuple(dx.GROUPS) if seed == 74112 else ("v6", "v23c", *dx.GROUPS))]
TESTS = [(case, seed, "d") for case, seed in CASES]
HASHES = ("initial_sha", "occupancy_sha", "people_sha")


def validate_policies():
    arms = dx.policies()
    keys = set().union(*dx.GROUPS.values())
    assert len(keys) == 8
    for arm, group in dx.GROUPS.items():
        for key in keys:
            baseline = "v6" if key in group else "v23c"
            assert getattr(arms[arm], key) == getattr(arms[baseline], key)
            assert getattr(arms["v6"], key) != getattr(arms["v23c"], key)


def run_job(job, short, manifest):
    case, seed, arm = job
    dx.worker(case, seed, arm, short)
    name = dx.tag(*job) + ".npz"
    folder = dx.OUT / "thu" if short else dx.OUT
    with np.load(folder / name) as data:
        n = 4 if short else (2880 if seed == 74112 else 2016)
        dx.check(data, n)
        assert data["lead_scale"].shape == (n,) and np.isfinite(data["lead_scale"]).all()
        if seed == 74112:
            ref = manifest["controls"][case]
            for k in HASHES[:1] if short else HASHES:
                assert str(data[k]) == ref[k], (case, k)
            np.testing.assert_array_equal(data["people"][:4], ref["first_four"])
        if not short:
            with np.load(dx.OUT / "thu" / (dx.tag(case, seed, "d") + ".npz")) as sample:
                assert str(sample["initial_sha"]) == str(data["initial_sha"])
                np.testing.assert_array_equal(data["people"][:4], sample["people"])
                if arm == "d":
                    for key in (*dx.FIELDS, "lead_scale", "commands"):
                        np.testing.assert_array_equal(data[key][:4], sample[key])


if __name__ == "__main__":
    if sys.platform != "linux" or not dx.OUT.is_dir() or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chấm trên Kaggle.")
    manifest = json.loads((dx.ROOT / "manifest.json").read_text())
    validate_policies()
    if len(sys.argv) > 1:
        short = sys.argv[1] == "thu"
        run_job((TESTS if short else PLAN)[int(sys.argv[2])], short, manifest)
    else:
        (dx.OUT / "thu").mkdir(exist_ok=True)
        for mode, tasks in [("thu", TESTS), ("dai", PLAN)]:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = {pool.submit(subprocess.run, [sys.executable, "-B", "-u", __file__, mode, str(i)],
                                       cwd=dx.ROOT, check=True): job for i, job in enumerate(tasks)}
                for j, f in enumerate(as_completed(futures), 1):
                    f.result()
                    print(f"Đã xong {mode} {j}/{len(tasks)}", *futures[f], flush=True)
        rows = []
        identities = {}
        for case, seed, arm in PLAN:
            with np.load(dx.OUT / (dx.tag(case, seed, arm) + ".npz")) as data:
                ids = tuple(str(data[k]) for k in HASHES)
                assert identities.setdefault((case, seed), ids) == ids
                for start, end in [(0, 24), (4, 6), (6, 9), (9, 19)]:
                    use = (data["hour"] >= start) & (data["hour"] < end)
                    rows.append(dict(case=case, seed=seed, arm=arm, start=start, end=end,
                                     steps=int(use.sum()), **{k: data[k][use].mean() for k in dx.PARTS}))
        dx.export(dx.OUT / "t12_khung.csv", rows)
