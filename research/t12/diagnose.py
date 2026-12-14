"""Chẩn đoán T12. Chỉ tiến trình con trên Kaggle mới nạp simulator."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from pathlib import Path
import csv
import json
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working")
MINN = "building_1015/minneapolis_2"
PARTS = ("score", "comfort", "energy", "carbon")
FIELDS = (*PARTS, "hour", "weekday", "people", "deviation_people")
GROUPS = {
    "a": ("LEAD_BASE_HOURS", "LEAD_HOURS_PER_K"),
    "b": ("BASE_MARGIN", "MARGIN_SIGMA", "COMFORT_W_PER_K"),
    "c": ("GAIN_RATE", "DISTURBANCE_RATE"),
}


def policies():
    from controller import SubmissionPolicy, SubmissionV6
    result = {"v6": SubmissionV6, "v23c": SubmissionPolicy}
    for key, names in GROUPS.items():
        values = {name: getattr(SubmissionV6, name) for name in names}
        result[key] = type("Restore_" + key, (SubmissionPolicy,), values)
    return result


def jobs(cases):
    for seed in (73001, 73002):
        for arm in ("v6", "v23c", *GROUPS):
            yield MINN, seed, arm
    for case in cases:
        yield case, 74112, "v23c"
    for case in cases:
        yield case, 74112, "v6"


def tag(case, seed, arm):
    return f"{case.replace('/', '__')}_{seed}_{arm}"


def check(data, n):
    for name in FIELDS:
        if data[name].shape != (n,) or not np.isfinite(data[name]).all():
            raise ValueError(f"Dữ liệu lỗi tại {name}")
    np.testing.assert_allclose(data["score"], sum(data[k] for k in PARTS[1:]),
                               atol=1e-8, rtol=1e-6)


def worker(case, seed, arm):
    from breakdown import run
    recovery = seed == 74112
    n = 2880 if recovery else 2016
    scenario = case if recovery else f"{case}_{seed}"
    config = ROOT / "starter-kit/smart_buildings/training_scenarios" / scenario / "config.gin"
    lead, commands = [], []
    people = sha256()

    def record(env, p, stamp, action, info, resp):
        if p.sense_dead or p.stats.get("guarded_steps") or p.k != len(lead) + 1:
            raise ValueError(f"Lỗi policy ở {stamp}")
        zones = info.zone_reward_infos
        counts = np.asarray([zones[z.replace("VAV_", "room_")].average_occupancy
                             for z in p.zones], dtype="<f8")
        if len(zones) != p.nz or not np.isclose(counts.sum(), resp.total_occupancy):
            raise ValueError(f"Sai số người ở {stamp}")
        people.update(counts.tobytes())
        lead.append(p.lead_scale)
        commands.append(sha256(action["continuous_action"].tobytes() +
                               action["discrete_action"].tobytes()).hexdigest())

    policy = policies()[arm]
    if recovery and arm == "v6":
        # Phát lại đúng lớp v6 trong gói T11 để bổ sung lead_scale.
        from hvac.policies.v6_preflush.policy import V6Policy
        policy = V6Policy
    data, meta = run(config, n, seed, policy, record=record)
    data.update(meta, people_sha=people.hexdigest(), commands=commands, lead_scale=lead)
    check(data, n)
    if recovery:
        with np.load(ROOT / "cache" / (tag(case, seed, "v6") + ".npz")) as old:
            for key in ("initial_sha", "people_sha", "occupancy_sha"):
                np.testing.assert_equal(str(data[key]), str(old[key]))
            if arm == "v6":
                np.testing.assert_array_equal(commands, old["commands"])
                for key in FIELDS:
                    np.testing.assert_array_equal(data[key], old[key])
                    data[key] = old[key]
    np.savez_compressed(OUT / (tag(case, seed, arm) + ".npz"), **data)


def export(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(plan, out):
    results, hours, effects = [], [], []
    references, means = {}, {}
    for case, seed, arm in plan:
        with np.load(out / (tag(case, seed, arm) + ".npz")) as f:
            x = {k: f[k] for k in (*FIELDS, "lead_scale")}
            identity = tuple(str(f[k]) for k in ("initial_sha", "people_sha", "occupancy_sha"))
        if references.setdefault((case, seed), identity) != identity:
            raise ValueError(f"Khác điều kiện đầu hoặc số người tại {case}, {seed}")
        n = 2880 if seed == 74112 else 2016
        check(x, n)
        if x["lead_scale"].shape != (n,) or not np.isfinite(x["lead_scale"]).all():
            raise ValueError("Thiếu lead_scale")
        keys = dict(case=case, seed=seed, arm=arm)
        avg = {k: x[k].mean() for k in PARTS}
        means[case, seed, arm] = avg
        results.append(dict(**keys, **avg, steps=n, initial_sha=identity[0], people_sha=identity[1]))
        for h in range(24):
            mask = x["hour"].astype(int) == h
            hours.append(dict(**keys, hour=h, steps=int(mask.sum()),
                              penalized=int((x["comfort"][mask] > 0).sum()),
                              **{k: x[k][mask].sum() for k in (*PARTS, "people", "deviation_people")}))
    for case, seed, arm in plan:
        if arm == "v23c":
            continue
        base, other = means[case, seed, "v23c"], means[case, seed, arm]
        effects.append(dict(case=case, seed=seed, arm=arm,
                            **{k: base[k] - other[k] for k in PARTS}))
    export(out / "t12_ca.csv", results)
    export(out / "t12_gio.csv", hours)
    export(out / "t12_v23c_tru_doi_chung.csv", effects)
    for seed in (73001, 73002):
        rank = sorted((e for e in effects if e["seed"] == seed and e["arm"] in GROUPS),
                      key=lambda e: -e["comfort"])
        print(f"Seed {seed} · mức giảm phạt khi trả nhóm về v6",
              ", ".join(f"{e['arm']} {e['comfort']:+.9f}" for e in rank))


if __name__ == "__main__":
    if sys.platform != "linux" or not OUT.is_dir() or not Path("/kaggle/input").is_dir():
        raise RuntimeError("Chỉ chấm trên Kaggle.")
    plan = list(jobs(json.loads((ROOT / "manifest.json").read_text())["cases"]))
    if len(sys.argv) > 1:
        worker(*plan[int(sys.argv[1])])
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {pool.submit(subprocess.run, [sys.executable, "-B", "-u", __file__, str(i)],
                                   cwd=ROOT, check=True): job for i, job in enumerate(plan)}
            for j, f in enumerate(as_completed(futures), 1):
                f.result()
                print(f"Đã xong {j}/{len(plan)}", *futures[f], flush=True)
        summarize(plan, OUT)
