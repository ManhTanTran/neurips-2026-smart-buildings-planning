"""Mỗi lượt chạy trong tiến trình riêng để cô lập trạng thái simulator."""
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
from policy import Oat, PARAMS
from scenarios import ROOT, TRAIN, SCREEN, train_config

OUT = ROOT.parent / "v23c_oat"
VERSION = os.environ["OAT_VERSION"]



def save_csv(path, rows):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def run_one(job, path):
    arm, case = job["arm"], job["case"]
    config = train_config(case)
    logs = []
    class Timed(Oat):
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
        from hashlib import sha256
        assert not controller.stats.get("guarded_steps")
        digest = sha256(b"".join(v.tobytes() for v in action.values())).hexdigest()
        logs.append(dict(time=str(stamp), action=digest, flush=int(bool(controller.flush_plans)),
                         reason=controller.flush_diagnostic["lý_do"], **controller.diag))

    trace, meta = p.run(config, job["steps"], job["seed"], factory, record=record)
    if len(logs) != job["steps"]:
        raise ValueError("Thiếu bước mô phỏng")
    for i, row in enumerate(logs):
        row.update({k: float(v[i]) for k, v in trace.items()})
    if arm != "v23c":
        base = path.with_name(path.name.replace("_H_", "_v23c_")).with_suffix(".csv.gz")
        with gzip.open(base, "rt", encoding="utf8") as f:
            for r, b in zip(logs, csv.DictReader(f), strict=True):
                r["diff"] = int(r["action"] != b["action"])
                r["flush_diff"] = int(r["flush"] != int(b["flush"]))
    log = path.with_suffix(".csv.gz")
    save_csv(log, logs)
    result = dict(**job, **summarize(trace, logs), policy_ms=1000*policy.seconds/len(logs),
                  log_sha=p.file_sha(log), **{k: meta[k] for k in
                  ("initial_sha", "occupancy_sha", "action_sha", "seconds")})
    p.write_json(path, result)


def benchmark(stage, budget):
    if stage not in ("smoke", "screen", "confirm",) or budget < 0:
        raise ValueError("Sai cấu hình")
    OUT.mkdir(exist_ok=True)
    summary = dict(version=VERSION, params=PARAMS, stage=stage, complete=False)
    p.write_json(OUT / "summary.json", summary)
    rows = []
    used = 0

    def batch(suite, arms, cases, seeds, steps):
        nonlocal used
        data = {}
        for arm in arms:
            data[arm] = []
            for case in sorted(cases):
                for seed in seeds:
                    name = f"{suite}_{arm}_{case.replace('/', '_')}_{seed}_{steps}"
                    path = OUT / (name + ".json")
                    job = dict(suite=suite, case=case, arm=arm, seed=seed, steps=steps,
                               version=VERSION, selected=suite == "train" and case in SCREEN and seed == 73001)
                    if not path.exists():
                        if budget and used >= budget:
                            print("Đã hết số lượt của lô. Chạy tiếp từ", name)
                            return None
                        print("Đang chạy", name, flush=True)
                        subprocess.run([sys.executable, __file__, json.dumps(job), str(path)], check=True)
                        used += 1
                    r = json.loads(path.read_text("utf8"))
                    if (any(r[k] != v for k, v in job.items()) or
                            p.file_sha(path.with_suffix(".csv.gz")) != r["log_sha"]):
                        raise ValueError(f"Checkpoint khác nguồn tại {name}")
                    data[arm].append(r)
                    if r not in rows:
                        rows.append(r)
                        save_csv(OUT / "cases.csv", rows)
            print("Đã đo", arm, "số lượt", len(data[arm]), "số bước đổi quyết định",
                  sum(r["changed"] for r in data[arm]), flush=True)
            if arm == "v23c":
                print("Nền theo ca, điểm cả lượt và tổng phạt tiện nghi 06–10h",
                      [(r["case"], r["score"], r["morning_comfort"]) for r in data[arm]], flush=True)
        return data

    def report(label, results):
        pairs = {}
        for arm, values in results.items():
            if arm != "v23c":
                pairs[arm] = compare(results["v23c"], values)
                if not sum(v["changed"] for v in values) or pairs[arm]["same_actions"] == len(values):
                    print("Không đổi lệnh, kiểm tra eligible, trusted và flush của", arm)
        summary[label] = pairs
        print("Chênh lệch điểm", label, {k: v["delta"]["score"] for k, v in pairs.items()})
        p.write_json(OUT / "summary.json", summary)

    arms = ("v23c", "H")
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
        winner = "H"  # Khóa trước xác nhận, kể cả khi không đổi lệnh.
        lock = dict(version=VERSION, arm=winner, params=PARAMS,
                    traces=[r["log_sha"] for group in data.values() for r in group])
        path = OUT / "lock.json"
        if path.exists() and json.loads(path.read_text("utf8")) != lock:
            raise ValueError("Khóa khác lần sàng trước")
        p.write_json(path, lock)
        summary["locked"] = winner
        p.write_json(OUT / "summary.json", summary)
        if stage in ("confirm",):
            data = batch("train", ("v23c", winner), TRAIN, [73001, 73002], 2016)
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
