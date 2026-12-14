"""Chạy từng lượt trên Kaggle CPU, ghi biên nhận sau khi hoàn thành đủ bước."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys

import numpy as np

from .cases import SCREEN, TRAIN, MANIFEST, dev_cases, gen, prepare, verify_text
from .metrics import compare
from .policy import LeadPolicy, PARAMS

OUT = gen.ROOT / "v23c_lead"
BASE = "v23c"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def episode(config, case, seed, steps, mode, folder):
    from . import meter
    logs = []

    def record(env, policy, stamp, action, info, response):
        if policy.stats.get("guarded_steps"):
            raise RuntimeError("Policy rơi vào nhánh dự phòng")
        c, d = action["continuous_action"], action["discrete_action"]
        if (c.shape != (policy.n_continuous,) or d.shape != (policy.n_discrete,)
                or not np.all(np.abs(c) <= 1) or not np.isin(d, [0, 1]).all()):
            raise ValueError("Lệnh không hợp lệ")
        data = policy.log.copy()
        data.update(timestamp=str(stamp), start=policy.day_start,
                    action=sha256(c.tobytes() + d.tobytes()).hexdigest())
        logs.append(data)

    trace, meta = meter.run(config, steps, seed, lambda m, s: LeadPolicy(m, s, mode), record=record)
    if len(logs) != steps:
        raise ValueError("Chưa đủ bước")
    ontime, first2, pre, early = [], 0., 0., 0.
    for i, row in enumerate(logs):
        row.update({k: float(v[i]) for k, v in trace.items() if k != "hour"})
        row["pre"] = 0 < row["wait"] <= LeadPolicy.WINDOW_HOURS and not row["now"]
        row["first2"] = row["now"] and (row["hour"] - row["start"]) % 24 < 2
        row["command_start"] = row["pre"] and row["cold_command"] and (
            not i or not logs[i-1]["pre"] or not logs[i-1]["cold_command"])
        row["on_time"] = None
        if i and row["now"] and not logs[i-1]["now"]:
            row["on_time"] = row["max_seen"] <= row["upper"]
            ontime.append(row["on_time"])
        if row["pre"]:
            pre += (row["fan_w"] + row["cooling_w"] + row["pump_w"]) / 12000
        if row["first2"]:
            first2 += row["comfort"]
        if 6 <= trace["hour"][i] < 10:
            early += row["score"]
    with (folder / "steps.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(logs[0]))
        writer.writeheader()
        writer.writerows(logs)
    result = dict(case=case, seed=seed, steps=steps, mode=mode, params=PARAMS, csv_sha=gen.file_sha(folder / "steps.csv"),
                  selected=case in SCREEN and seed == 73001 and steps == 2016,
                  score=abs(float(trace["score"].mean())), pre_kwh=pre, first2=first2,
                  score_06_10=early / steps, mornings=len(ontime),
                  on_time=float(np.mean(ontime)) if ontime else None,
                  changed=sum(r["changed"] for r in logs),
                  loaded=sum(r["loaded"] for r in logs),
                  pre_commands=[r["timestamp"] for r in logs if r["command_start"]],
                  **{k: float(trace[k].mean()) for k in ("energy", "carbon", "comfort")},
                  **{k: meta[k] for k in ("seconds", "action_sha", "initial_sha", "occupancy_sha")})
    gen.write_json(folder / "receipt.json", result)
    return result


def run(stage, limit=0, dev="", weights=""):
    import smart_buildings
    from . import meter
    meter.STARTER = Path(smart_buildings.__file__).resolve().parents[1]
    for name, digest in MANIFEST["weather_inputs"].items():
        verify_text(meter.STARTER / "smart_buildings" / name, digest)
    lock = OUT / "lock.json"
    if stage in ("confirm", "dev"):
        if (not lock.exists() or read(lock)["params"] != PARAMS
                or read(lock)["screen_sha"] != gen.file_sha(OUT / "screen.json")):
            raise ValueError("Cần hoàn tất sàng trước khi xác nhận")
        modes = [BASE, read(lock)["mode"]]
    else:
        modes = [BASE, "early", "both"]
    configs = {}
    if stage == "dev":
        if not dev or not (OUT / "confirm.json").exists():
            raise ValueError("Cần kết quả xác nhận train và thư mục dữ liệu dev_14")
        configs = dev_cases(Path(dev))
        cases, seeds, steps = list(configs), [71004], 8640
    elif stage == "confirm":
        cases, seeds, steps = TRAIN, [73001, 73002], 2016
    elif stage == "screen":
        cases, seeds, steps = SCREEN, [73001], 2016
    elif stage == "smoke":
        cases, seeds, steps = SCREEN[:1], [73001], 48
    else:
        raise ValueError("Sai giai đoạn")
    results = {mode: [] for mode in modes}
    count = 0
    for mode in modes:
        for case in cases:
            for seed in seeds:
                folder = OUT / mode / case / f"{seed}-{steps}"
                receipt = folder / "receipt.json"
                if receipt.exists() and (folder / "steps.csv").exists():
                    row = read(receipt)
                    if row["csv_sha"] != gen.file_sha(folder / "steps.csv"):
                        raise ValueError("Sai SHA log từng bước")
                    if (row["mode"], row["case"], row["seed"], row["steps"], row["params"]) != (
                            mode, case, seed, steps, PARAMS):
                        raise ValueError("Sai biên nhận cũ")
                else:
                    if limit and count >= limit:
                        print("Hết lô, chạy lại cùng giai đoạn để tiếp tục", flush=True)
                        return
                    if case not in configs:
                        configs[case] = prepare(case, meter.STARTER)
                    folder.mkdir(parents=True, exist_ok=True)
                    print("Đang chạy", stage, mode, case, seed, steps, flush=True)
                    row = episode(configs[case], case, seed, steps, mode, folder)
                    count += 1
                    if os.environ.get("V23C_LEAD_ZIP"):
                        target = Path(os.environ["V23C_LEAD_ZIP"])
                        partial = target.with_suffix(".partial")
                        shutil.copyfile(shutil.make_archive(str(OUT), "zip", OUT), partial)
                        partial.replace(target)
                results[mode].append(row)
        gen.write_json(OUT / f"{stage}_{mode}.json", results[mode])
        print("Đã đo", mode, "điểm, đóng góp 06–10h, đúng giờ, bước đổi lịch",
              [(r["score"], r["score_06_10"], r["on_time"], r["changed"]) for r in results[mode]], flush=True)
    original = read(Path(weights)) if weights and stage == "confirm" else None
    summary = {m: compare(results[BASE], results[m], stage == "confirm", original) for m in modes[1:]}
    gen.write_json(OUT / f"{stage}.json", summary)
    for m, s in summary.items():
        print("Chênh lệch", m, s["delta"], "tỷ lệ %", s["pct"], "số lượt thắng", s["wins"])
    if stage == "screen":
        if not any(p["action_changed"] for s in summary.values() for p in s["pairs"]):
            print("Lệnh không đổi. Kiểm tra tải, độ tin cậy, giới hạn lịch và preflush trước khi xác nhận.")
            return
        chosen = min(summary, key=lambda m: (summary[m]["delta"]["score"], summary[m]["worst"]["delta"]["score"]))
        frozen = dict(mode=chosen, params=PARAMS, screen_sha=gen.file_sha(OUT / "screen.json"))
        if lock.exists() and read(lock) != frozen:
            raise ValueError("Khóa sàng đã thay đổi")
        gen.write_json(lock, frozen)
        print("Đã khóa", chosen, "để kiểm tra trên train")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    try:
        run(*json.loads(sys.argv[1]))
    finally:
        shutil.make_archive(str(OUT), "zip", OUT)
