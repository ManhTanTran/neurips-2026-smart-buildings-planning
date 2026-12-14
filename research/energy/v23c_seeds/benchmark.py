"""Đo 10 ca T6 và một đối chứng thời tiết, mỗi lượt một tiến trình."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import project as p
from policy import PARAMS, factory
from scenarios import ROOT, SCREEN, TRAIN, train_config

OUT = Path(os.environ["SEEDS_OUT"])
VERSION = os.environ["SEEDS_VERSION"]
SEEDS = (73001, 73002, 74111, 74112)
PAIR = "building_1010/phoenix_3"
REF = {(r["case"], r["seed"]): r for r in json.loads((ROOT / "t6_reference.json").read_text("utf8"))}
assert set(REF) == {(c, s) for c in TRAIN for s in SEEDS[:2]}


def save_csv(path, rows):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def measure(trace, dates, measured_hours=None):
    people = trace["people"]
    hours = trace["hour"]
    morning = (hours >= 6) & (hours < 10)
    first = {}
    for day, hour, n in zip(dates, hours if measured_hours is None else measured_hours, people, strict=True):
        if n > 0:
            first.setdefault(day, float(hour))
    return dict(score=abs(float(trace["score"].mean())),
                **{k: float(trace[k].mean()) for k in ("comfort", "energy", "carbon")},
                morning_score=float(trace["score"][morning].sum()/len(hours)),
                morning_comfort=float(trace["comfort"][morning].sum()/len(hours)),
                mean_people=float(people.mean()), peak=float(people.max()),
                first_hour=float(np.mean(list(first.values()))) if first else None,
                first_by_date=json.dumps(first))


def simulate(job, path, config):
    zones = hashlib.sha256()
    logs = []

    def record(env, policy, stamp, action, info, resp):
        occ = env.building._occupancy
        if not logs:
            assert type(occ).__name__ == "RandomizedArrivalDepartureOccupancy"
            assert all(person._random_state is occ._random_state
                       for group in occ._zone_occupants.values() for person in group)
        counts = {k: float(v.average_occupancy) for k, v in info.zone_reward_infos.items()}
        encoded = json.dumps(counts, sort_keys=True, separators=(",", ":"))
        zones.update(encoded.encode())
        logs.append(dict(time=str(stamp), measured=str(env.building.current_timestamp), total=float(resp.total_occupancy), zones=encoded))

    trace, meta = p.run(config, job["steps"], job["seed"], factory, record=record)
    assert len(logs) == job["steps"]
    for i, row in enumerate(logs):
        row.update({k: float(v[i]) for k, v in trace.items()})
    log = path.with_suffix(".csv.gz")
    save_csv(log, logs)
    measured = [r["measured"] for r in logs]
    arrival_hours = [int(t[11:13]) + int(t[14:16])/60 for t in measured]
    row = dict(**job, **measure(trace, [t[:10] for t in measured], arrival_hours),
               zone_sha=zones.hexdigest(), log_sha=p.file_sha(log),
               **{k: meta[k] for k in ("initial_sha", "occupancy_sha", "action_sha", "seconds")})
    p.write_json(path, row)


def jobs():
    return [dict(case=c, seed=s, suite=suite, steps=2016, version=VERSION, arm="v23c")
            for suite, cases, seeds in (("screen", sorted(SCREEN), SEEDS[:1]),
                                        ("rest", sorted(TRAIN), SEEDS),
                                        ("atlanta_csv", [PAIR], SEEDS))
            for c in cases for s in seeds
            if not (suite == "rest" and c in SCREEN and s == SEEDS[0])]


def checkpoint(job):
    return OUT / ("{suite}_{case}_{seed}".format(**job).replace("/", "_") + ".json")


def read(job):
    path = checkpoint(job)
    if path.exists():
        r = json.loads(path.read_text("utf8"))
        if any(r[k] != v for k, v in job.items()) or p.file_sha(path.with_suffix(".csv.gz")) != r["log_sha"]:
            raise ValueError(f"Checkpoint khác nguồn tại {path}")
        return r


def spread(x):
    return dict(mean=float(x.mean()), sd=float(x.std()), low=float(x.min()), high=float(x.max()),
                q025=float(np.quantile(x, .025)), q975=float(np.quantile(x, .975)))


def resample(matrix):
    # Liệt kê chính xác 4^10 tổ hợp có hoàn lại, mỗi ca rút một seed.
    x = np.zeros(1)
    for row in matrix:
        x = (x[:, None] + row).ravel()
    return dict(independent=spread(x/len(matrix)), common=spread(matrix.mean(axis=0)))


def publish():
    rows = [r for j in jobs() if (r := read(j))]
    if not rows:
        return
    save_csv(OUT / "cases.csv", rows)
    main = [r for r in rows if r["suite"] != "atlanta_csv"]
    summary = dict(version=VERSION, complete=len(rows)==44, params=PARAMS, runs=len(main),
                   controls=len(rows)-len(main))
    if len(main) == 40:
        index = {(r["case"], r["seed"]): r for r in main}
        summary["by_case"] = {}
        for c in TRAIN:
            group = [index[c, s] for s in SEEDS]
            summary["by_case"][c] = {k: len({r[k] for r in group})
                                     for k in ("initial_sha", "occupancy_sha", "zone_sha")}
        summary["receipt_matches"] = {k: sum(index[key][k] == r[k] for key, r in REF.items())
                                      for k in ("initial_sha", "occupancy_sha", "action_sha")}
        summary.update(resample(np.array([[index[c,s]["score"] for s in SEEDS] for c in TRAIN])))
    p.write_json(OUT / "summary.json", summary)
    print("Số lượt đã ghi", len(rows), flush=True)


def benchmark(budget, workers):
    OUT.mkdir(exist_ok=True)
    pending = [j for j in jobs() if read(j) is None]
    if budget:
        pending = pending[:budget]
    configs = {}
    publish()
    for suite in ("screen", "rest", "atlanta_csv"):
        batch = [j for j in pending if j["suite"] == suite]
        for j in batch:
            c = j["case"]
            if c not in configs:
                configs[c] = train_config(c)
        if batch and suite == "atlanta_csv":
            gin = configs[PAIR]
            data = gin.read_text("utf8")
            assert data.count("weather/csv/phoenix.csv") == 1
            configs[PAIR] = gin.with_name("atlanta.gin")
            configs[PAIR].write_text(data.replace("weather/csv/phoenix.csv", "weather/csv/atlanta.csv"), "utf8")
        with ThreadPoolExecutor(workers) as pool:
            futures = {pool.submit(subprocess.run, [sys.executable, __file__, json.dumps(j),
                        str(checkpoint(j)), str(configs[j["case"]])], check=True): j for j in batch}
            for f in as_completed(futures):
                f.result()
                print("Hoàn thành", checkpoint(futures[f]).stem)
                publish()


if __name__ == "__main__":
    if sys.argv[1].startswith("{"):
        simulate(json.loads(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        benchmark(int(sys.argv[1]), int(sys.argv[2]))
