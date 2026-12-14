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
from policy import Margin, PARAMS
from scenarios import ROOT, TRAIN, SCREEN, train_config, dev_cases

OUT = ROOT.parent / "v23c_margin"
VERSION = os.environ["MARGIN_VERSION"]
DEV = os.environ.get("MARGIN_DEV", "")


def save_csv(path, rows):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def run_one(job, path):
    arm, case = job["arm"], job["case"]
    config = dev_cases(DEV)[case] if job["suite"] == "dev" else train_config(case)
    logs = []
    last_work = None
    following_date = None

    class Timed(Margin):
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
        nonlocal last_work, following_date
        d = controller.diag
        zone_log = {key: json.dumps(values.round(5).tolist(), separators=(",", ":"))
                    for key, values in controller.zone_diag.items()}
        date = stamp.date()
        if d["now"] and date != last_work:
            if last_work is not None:
                following_date = date
            last_work = date
        after = last_work is not None and not d["now"]
        following = d["now"] and following_date == date and d["elapsed"] < 4
        hot = sum(max(0., z.zone_air_temperature - z.cooling_setpoint_temperature)
                  for z in info.zone_reward_infos.values())
        logs.append(dict(time=str(stamp), **d, **zone_log, after=int(after), following=int(following),
                         hot_k_min=hot * 60 / controller.STEPS_PER_HOUR))

    trace, meta = p.run(config, job["steps"], job["seed"], factory, record=record)
    if len(logs) != job["steps"]:
        raise ValueError("Thiếu bước mô phỏng")
    for i, row in enumerate(logs):
        row.update({k: float(v[i]) for k, v in trace.items()})
    log = path.with_suffix(".csv.gz")
    save_csv(log, logs)
    result = dict(**job, **summarize(trace, logs), policy_ms=1000*policy.seconds/len(logs),
                  log_sha=p.file_sha(log), **{k: meta[k] for k in
                  ("initial_sha", "occupancy_sha", "action_sha", "seconds")})
    p.write_json(path, result)


def benchmark(stage, budget):
    if stage not in ("smoke", "screen", "confirm", "dev") or budget < 0:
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
            print("Đã đo", arm, "số lượt", len(data[arm]), "số phòng-bước đổi biên",
                  sum(r["changed"] for r in data[arm]), flush=True)
            if arm == "v23c":
                print("Nền theo ca, điểm cả lượt và tổng K·phút 06–10h",
                      [(r["case"], r["score"], r["morning_hot"]) for r in data[arm]], flush=True)
        return data

    def report(label, results):
        pairs = {}
        for arm, values in results.items():
            if arm != "v23c":
                pairs[arm] = compare(results["v23c"], values, label == "confirm")
                if not sum(v["changed"] for v in values) or pairs[arm]["same_actions"] == len(values):
                    print("Cần kiểm tra now, active, events, ready, limited và dispatch của", arm)
        if "D1" in results and "D2" in results:
            pairs["D2-D1"] = compare(results["D1"], results["D2"])
        summary[label] = pairs
        print("Chênh lệch điểm", label, {k: v["delta"]["score"] for k, v in pairs.items()})
        p.write_json(OUT / "summary.json", summary)

    arms = ("v23c", "D1", "D2")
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
        viable = [arm for arm in arms[1:] if summary["screen"][arm]["same_actions"] < len(SCREEN)]
        if not viable:
            raise ValueError("Không đổi lệnh trên tập sàng. Kiểm tra chẩn đoán trước khi khóa")
        winner = min(viable, key=lambda arm: summary["screen"][arm]["delta"]["score"])
        lock = dict(version=VERSION, arm=winner, params=PARAMS,
                    traces=[r["log_sha"] for group in data.values() for r in group])
        path = OUT / "lock.json"
        if path.exists() and json.loads(path.read_text("utf8")) != lock:
            raise ValueError("Khóa khác lần sàng trước")
        p.write_json(path, lock)
        summary["locked"] = winner
        p.write_json(OUT / "summary.json", summary)
        if stage in ("confirm", "dev"):
            data = batch("train", ("v23c", winner), TRAIN, [73001, 73002], 2016)
            if data is None:
                return
            report("confirm", data)
            report("unused", {a: [r for r in group if not r["selected"]] for a, group in data.items()})
        if stage == "dev":
            if not DEV:
                raise ValueError("Cần thư mục dữ liệu dev_14")
            data = batch("dev", ("v23c", winner), dev_cases(DEV), [71004], 8640)
            if data is None:
                return
            report("dev", data)
    summary["complete"] = True
    p.write_json(OUT / "summary.json", summary)


if __name__ == "__main__":
    if sys.argv[1].startswith("{"):
        run_one(json.loads(sys.argv[1]), Path(sys.argv[2]))
    else:
        benchmark(sys.argv[1], int(sys.argv[2]))
