"""Mỗi lượt chạy trong tiến trình riêng để cô lập trạng thái simulator."""
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import project as p
from metrics import compare, summarize
from policy import Frost, PARAMS
from scenarios import ROOT, TRAIN, SCREEN, train_config

OUT = Path(os.environ["FROST_OUT"]).resolve()
VERSION = os.environ["FROST_VERSION"]



def save_csv(path, rows):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=dict.fromkeys(k for row in rows for k in row))
        writer.writeheader()
        writer.writerows(rows)


def run_one(job, path):
    arm, case = job["arm"], job["case"]
    config = train_config(case)
    logs = []
    class Timed(Frost):
        seconds = 0.

        def get_action(self, obs):
            start = perf_counter()
            action = super().get_action(obs)
            self.seconds += perf_counter() - start
            return action

    policy = None

    def factory(meta, spec):
        nonlocal policy
        policy = Timed(meta, spec, arm)
        return policy

    def record(env, controller, stamp, action, info, resp):
        if controller.stats.get("guarded_steps"):
            raise RuntimeError("Bộ điều khiển đã dùng hành động dự phòng")
        temps = {"C_" + key: z.zone_air_temperature - 273.15
                 for key, z in sorted(info.zone_reward_infos.items())}
        assert len(temps) == controller.nz
        logs.append(dict(time=str(stamp), **controller.diag, **temps))

    trace, meta = p.run(config, job["steps"], job["seed"], factory, record=record)
    if len(logs) != job["steps"]:
        raise ValueError("Thiếu bước mô phỏng")
    for i, row in enumerate(logs):
        row.update({k: float(v[i]) for k, v in trace.items()})
    log = path.with_suffix(".csv.gz")
    save_csv(log, logs)
    totals, periods = summarize(logs, policy.day_end)
    p.write_json(path.with_suffix(".periods.json"), periods)
    result = dict(**job, **totals, periods_sha=p.file_sha(path.with_suffix(".periods.json")), policy_ms=1000*policy.seconds/len(logs),
                  log_sha=p.file_sha(log), **{k: meta[k] for k in
                  ("initial_sha", "occupancy_sha", "action_sha", "seconds")})
    p.write_json(path, result)


def benchmark(stage, budget):
    if stage not in ("smoke", "screen", "confirm") or budget < 0:
        raise ValueError("Sai cấu hình")
    OUT.mkdir(exist_ok=True)
    summary = dict(version=VERSION, params=PARAMS, stage=stage, complete=False)
    p.write_json(OUT / "summary.json", summary)
    rows = []
    used = 0
    periods = []

    def batch(suite, arms, cases, seeds, steps):
        nonlocal used
        data = {}
        for arm in arms:
            data[arm] = []
            for seed in seeds:
                pending = []
                stop = False
                # Mỗi tiến trình sinh một tòa riêng, không ghi đồng thời lên cùng ca.
                with ThreadPoolExecutor(max_workers=3) as pool:
                    for case in sorted(cases):
                        name = f"{suite}_{arm}_{case.replace('/', '_')}_{seed}_{steps}"
                        path = OUT / (name + ".json")
                        job = dict(suite=suite, case=case, arm=arm, seed=seed, steps=steps,
                                   version=VERSION, selected=suite == "train" and case in SCREEN and seed == 73001)
                        task = None
                        if not path.exists():
                            if budget and used >= budget:
                                stop = True
                                break
                            print("Đang xếp lượt", name, flush=True)
                            task = pool.submit(subprocess.run, [sys.executable, __file__,
                                               json.dumps(job), str(path)], check=True)
                            used += 1
                        pending.append((path, job, task))
                for path, job, task in pending:
                    if task:
                        task.result()
                    name = path.stem
                    r = json.loads(path.read_text("utf8"))
                    if (any(r[k] != v for k, v in job.items()) or
                            p.file_sha(path.with_suffix(".csv.gz")) != r["log_sha"] or
                            p.file_sha(path.with_suffix(".periods.json")) != r["periods_sha"]):
                        raise ValueError(f"Checkpoint khác nguồn tại {name}")
                    data[arm].append(r)
                    if r not in rows:
                        rows.append(r)
                        save_csv(OUT / "cases.csv", rows)
                        for period in json.loads(path.with_suffix(".periods.json").read_text("utf8")):
                            periods.append(dict(**job, **period))
                        save_csv(OUT / "periods.csv", periods)
                if stop:
                    print("Hết ngân sách lô, đã lưu checkpoint")
                    return None
            print("Đã đo", arm, "số lượt", len(data[arm]), "bước kích hoạt",
                  sum(r["trigger"] for r in data[arm]), flush=True)
        return data

    def report(label, results):
        pairs = {}
        for arm, values in results.items():
            if arm != "v23c":
                pairs[arm] = compare(results["v23c"], values, label == "confirm")
        summary[label] = pairs
        print("Chênh lệch điểm", label, {k: v["delta"]["score"] for k, v in pairs.items()})
        p.write_json(OUT / "summary.json", summary)

    arms = ("v23c", "floor5", "floor8")
    if stage == "smoke":
        data = batch("smoke", arms, [sorted(SCREEN)[0]], [73001], 96)
        if data is None:
            return
        report("smoke", data)
    else:
        data = batch("train", arms, SCREEN, [73001], 2016)
        if data is None:
            return
        report("screen", data)
        fixed_arm = "floor5"  # Chỉ định trước khi sàng.
        if stage == "confirm":
            data = batch("train", ("v23c", fixed_arm), TRAIN, [73001, 73002], 2016)
            if data is None:
                return
            report("confirm", data)
            report("unused", {a: [r for r in group if not r["selected"]] for a, group in data.items()})
    summary["complete"] = True
    p.write_json(OUT / "summary.json", summary)


if __name__ == "__main__":
    if sys.argv[1].startswith("{"):
        run_one(json.loads(sys.argv[1]), Path(sys.argv[2]))
    else:
        benchmark(sys.argv[1], int(sys.argv[2]))
