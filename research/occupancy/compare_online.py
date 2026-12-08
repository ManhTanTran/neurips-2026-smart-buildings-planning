"""Chấm theo cặp ColdTank, bộ nhận biết phòng trống và trần biết đúng phòng trống."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys

import numpy as np

from .base_policy import ColdTankPolicy, ROOT
from .benchmark_p0 import SCENARIOS, write_json
from .make_dataset import GENERATED_SCENARIOS
from .online import AFTERNOON, OccupancyPolicy
from .rollout import run_rollout
from .train_online import OUTPUT

# Ba tòa này không có trong dữ liệu huấn luyện. Seed người cũng là seed mới.
CASES = {"singapore": ("building_train_8/singapore_7", "building_0855/singapore_1", "building_0855/singapore_8"),
         "atlanta": ("building_train_8/atlanta_1", "building_0855/atlanta_1", "building_0855/atlanta_2"),
         "denver": ("building_train_8/denver_6", "building_0850/denver_5", "building_0855/denver_2"),
         "phoenix": ("building_train_8/phoenix_4", "building_0850/phoenix_3", "building_0855/phoenix_1"),
         "fairbanks": ("building_train_8/fairbanks_8", "building_0850/fairbanks_4", "building_0855/fairbanks_1")}
SEED = 71001
RESULTS = OUTPUT / "paired"


def result_path(case, arm, steps, seed):
    return RESULTS / f"{case.replace('/', '__')}-{arm.replace(':', '_')}-{steps}-{seed}.json"


def run_arm(case, arm, steps, seed):
    root = SCENARIOS if case.startswith("building_train_") else GENERATED_SCENARIOS
    kind, _, depth = arm.partition(":")
    created = []
    if kind == "base":
        policy = ColdTankPolicy
    elif kind == "detect":
        from joblib import load

        class policy(OccupancyPolicy):
            MODELS = load(OUTPUT / "models.joblib")
            SETBACK_K = float(depth)

            def __init__(self, meta, spec):
                super().__init__(meta, spec)
                created.append(self)
    else:
        labels = np.load(result_path(case, "base", steps, seed).with_suffix(".npz"))["labels"]

        class policy(ColdTankPolicy):
            step = -1

            def get_action(self, obs):
                self.step += 1
                minute = round(self._hour(np.asarray(obs).reshape(-1)) * 60)
                inside = AFTERNOON[0] <= minute < AFTERNOON[1]
                self.relaxed = (labels[self.step] == 0) & inside
                return super().get_action(obs)

            def _band(self, obs, temperature):
                low, high, comfort = super()._band(obs, temperature)
                return low - self.relaxed * float(depth), high + self.relaxed * float(depth), comfort

    data = run_rollout(root / case / "config.gin", seed, steps, policy_type=policy)
    row = dict(case=case, arm=arm, steps=steps, seed=seed, score=abs(data["total_reward"] / steps))
    path = result_path(case, arm, steps, seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    extra = {}
    if created:
        p, relaxed = (np.array(v) for v in zip(*created[0].log))
        active = (data["minute_of_day"] >= AFTERNOON[0]) & (data["minute_of_day"] < AFTERNOON[1]) & (
            data["num_occupants"] > 0)
        empty = data["labels"] == 0
        chosen = relaxed & active[:, None]
        row.update(coverage=float((chosen & empty).sum() / max(1, empty[active].sum())),
                   false_rate=float((chosen & ~empty).sum() / max(1, chosen.sum())))
        extra = dict(p=p, relaxed=relaxed)
    np.savez_compressed(path.with_suffix(".npz"), labels=data["labels"], reward=data["reward"],
                        minute=data["minute_of_day"], total=data["num_occupants"], **extra)
    write_json(path, row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--climates", nargs="+", default=["singapore", "atlanta"], choices=tuple(CASES))
    parser.add_argument("--arms", nargs="+", default=["base", "detect:1.5"])
    parser.add_argument("--steps", type=int, default=2016)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--one", nargs=2, metavar=("CASE", "ARM"))
    args = parser.parse_args()
    if args.one:
        run_arm(*args.one, args.steps, args.seed)
        return

    def job(item):
        if not result_path(*item, args.steps, args.seed).is_file():
            subprocess.run([sys.executable, "-X", "utf8", "-m", __spec__.name, "--one", *item, "--steps",
                            str(args.steps), "--seed", str(args.seed)], cwd=ROOT, check=True)

    cases = [c for climate in args.climates for c in CASES[climate]]
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(job, [(c, "base") for c in cases]))
        list(pool.map(job, [(c, a) for a in args.arms if a != "base" for c in cases]))
    for arm in (a for a in args.arms if a != "base"):
        changes = []
        for case in cases:
            base, new = (json.loads(result_path(case, a, args.steps, args.seed).read_text(encoding="utf-8"))
                         for a in ("base", arm))
            changes.append(new["score"] / base["score"] - 1)
            note = f", phủ {new['coverage']:.1%}, nhầm {new['false_rate']:.2%}" if "coverage" in new else ""
            print(f"{arm:12} {case:32} {base['score']:.6f} -> {new['score']:.6f} ({changes[-1]:+.2%}){note}")
        print(f"{arm:12} trung bình {np.mean(changes):+.2%}\n", flush=True)


if __name__ == "__main__":
    main()
