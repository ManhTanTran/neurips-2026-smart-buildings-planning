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
from policy import Heating, PARAMS
from scenarios import ROOT, TRAIN, SCREEN, train_config, dev_cases

OUT = Path.cwd() / "v23c_heating"
VERSION = os.environ["HEATING_VERSION"]
DEV = os.environ.get("HEATING_DEV", "")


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
    start = None

    class Timed(Heating):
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
        nonlocal start
        zones = list(info.zone_reward_infos.values())
        cold = [max(0., z.heating_setpoint_temperature - z.zone_air_temperature) for z in zones]
        deficit = max(controller.comfort[0] - z.zone_air_temperature for z in zones)
        d = controller.diag
        on = action["discrete_action"]
        valves = action["continuous_action"][controller.valve_slot]
        heating = bool(on[-1] and any(on[:controller.na]) and valves.max() > -.999
                       and controller.applied[-1][2].max() > 0)
        reached = -1
        if not d["now"] and d["wait_h"] > controller.LEAD_MAX_HOURS:
            start = None
        if start is None and not d["now"] and heating and d["wait_h"] <= controller.LEAD_MAX_HOURS:
            start = len(logs)
        if start is not None and start >= 0 and deficit <= 0:
            reached = (len(logs) - start + 1) * 60 / controller.STEPS_PER_HOUR
            start = -1
        logs.append(dict(time=str(stamp), **d, heat=int(heating), ahu=int(sum(on[:controller.na])),
                         pump=int(on[-1]), valve_max=float(valves.max()), reached_min=reached,
                         actual_gap=deficit, cold_k_min=sum(cold)*60/controller.STEPS_PER_HOUR,
                         occupied_cold=sum(c*z.average_occupancy for c,z in zip(cold,zones))*5))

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
            print("Đã đo", arm, "số lượt", len(data[arm]), "số bước đổi lịch",
                  sum(r["changed"] for r in data[arm]), flush=True)
            if arm == "v23c":
                print("Nền theo ca, điểm cả lượt và tổng K·phút 06–10h",
                      [(r["case"], r["score"], r["morning_cold"]) for r in data[arm]], flush=True)
        return data

    def report(label, results):
        pairs = {}
        for arm, values in results.items():
            if arm != "v23c":
                pairs[arm] = compare(results["v23c"], values, label == "confirm")
                if not sum(v["changed"] for v in values) or pairs[arm]["same_actions"] == len(values):
                    print("Cần kiểm tra eligible, samples, heat và dispatch của", arm)
        if "G1" in results and "G2" in results:
            pairs["G2-G1"] = compare(results["G1"], results["G2"])
        summary[label] = pairs
        print("Chênh lệch điểm", label, {k: v["delta"]["score"] for k, v in pairs.items()})
        p.write_json(OUT / "summary.json", summary)

    arms = ("v23c", "G1", "G2")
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
            print("Sàng không đổi lệnh, xác nhận để kiểm tra seed còn lại")
            viable = list(arms[1:])
        def rank(arm):
            rows = summary["screen"][arm]["pairs"]
            cold = {r["case"].split("/")[1]: r["score"] for r in rows}
            return (cold["fairbanks_1"] > 1e-10, cold["minneapolis_2"],
                    summary["screen"][arm]["delta"]["score"])
        winner = min(viable, key=rank)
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
