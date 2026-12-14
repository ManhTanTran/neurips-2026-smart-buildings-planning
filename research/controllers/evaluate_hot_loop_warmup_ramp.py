"""So sánh ghép cặp ramp sưởi sớm và Hot Loop gốc trên simulator."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys
from tempfile import TemporaryDirectory

from evaluate_hot_loop_flow_return import (
    ROOT, STARTER, digest, load_hot_loop, simulate_case,
)
from hot_loop_warmup_ramp import WarmupRamp


REPORT = ROOT / "reports/controllers/hot_loop_warmup_ramp"
SOURCE = Path(__file__).with_name("hot_loop_warmup_ramp.py").resolve()
STAGES = {
    "pilot_72h": (864, ("building_train_1/fairbanks_1", "building_train_4/denver_2",
                        "building_train_8/phoenix_4", "building_train_2/singapore_1")),
    "confirm_7d": (2016, ("building_train_5/fairbanks_5", "building_train_7/atlanta_8")),
}


def run_episode(case, variant, steps, path):
    sys.path.insert(0, str(STARTER))
    base = load_hot_loop()

    class Candidate(WarmupRamp, base):
        pass

    result, policy = simulate_case(case, variant, steps, base, Candidate,
                                   lambda policy: setattr(policy, "warmup_limit_k", 0.0))
    result["ramp_sha"] = digest(SOURCE.read_bytes())
    result["adjusted_steps"] = getattr(policy, "warmup_adjusted_steps", 0)
    result["adjusted_zone_steps"] = getattr(policy, "warmup_adjusted_zone_steps", 0)
    path.write_text(json.dumps(result), encoding="utf-8")
    print(f"Đã chạy {case}, {variant}, {steps} bước. Điểm {result['score']:.8f}.",
          flush=True)


def compare_case(case, steps):
    with TemporaryDirectory(prefix="hot-loop-ramp-") as temporary:
        pair = {}
        for variant in ("base", "ramp"):
            receipt = Path(temporary) / f"{variant}.json"
            subprocess.run([sys.executable, "-X", "utf8", __file__,
                            "--case", case, "--variant", variant, "--steps", str(steps),
                            "--receipt", str(receipt)], check=True)
            pair[variant] = json.loads(receipt.read_text(encoding="utf-8"))

    base, ramp = pair["base"], pair["ramp"]
    keys = ("case", "steps", "base_sha", "ramp_sha", "config_sha", "initial_sha", "occupancy_sha")
    if any(base[key] != ramp[key] for key in keys):
        raise ValueError(f"Điều kiện chạy lệch nhau ở {case}.")
    row = {key: base[key] for key in keys}
    row.update(adjusted_steps=ramp["adjusted_steps"],
               adjusted_zone_steps=ramp["adjusted_zone_steps"],
               actions_differ=base["action_sha"] != ramp["action_sha"])
    for metric in ("score", "comfort", "energy", "carbon"):
        row[f"base_{metric}"] = base[metric]
        row[f"ramp_{metric}"] = ramp[metric]
        row[f"delta_{metric}"] = ramp[metric] - base[metric]
    return row


def compare_stage(stage, workers):
    steps, cases = STAGES[stage]
    print(f"Đang chạy {len(cases)} cặp, {steps} bước mỗi lượt.", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(compare_case, case, steps) for case in cases]
        rows = [job.result() for job in jobs]
    REPORT.mkdir(parents=True, exist_ok=True)
    with (REPORT / f"{stage}.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    deltas = [row["delta_score"] for row in rows]
    print(f"Chênh lệch trung bình {mean(deltas):+.8f}. "
          f"Thắng {sum(delta < -1e-9 for delta in deltas)}/{len(rows)}.",
          flush=True)
    if stage == "pilot_72h":
        passes = (mean(deltas) <= -1e-5 and sum(delta < -1e-9 for delta in deltas) >= 2
                  and max(deltas) <= 1e-4)
        print(f"Tiêu chí chạy xác nhận {'đạt' if passes else 'chưa đạt'}.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="pilot_72h")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--case")
    parser.add_argument("--variant", choices=("base", "ramp"))
    parser.add_argument("--steps", type=int)
    parser.add_argument("--receipt", type=Path)
    options = parser.parse_args()
    if options.case:
        if not (options.variant and options.steps and options.steps > 0 and options.receipt):
            parser.error("Chạy riêng một lượt cần --variant, --steps dương và --receipt.")
        run_episode(options.case, options.variant, options.steps, options.receipt.resolve())
    else:
        compare_stage(options.stage, options.workers)
