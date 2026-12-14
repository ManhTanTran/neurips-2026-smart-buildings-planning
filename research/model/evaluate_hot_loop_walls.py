"""Kiểm định phần bù nhiệt qua tường bằng cách lần lượt giữ riêng từng tòa nhà."""

import ast
import csv
import hashlib
import json
import re
import subprocess
from dataclasses import dataclass

import numpy as np

from collect_hot_loop_forecasts import BUILDINGS, CACHE, CLIMATES, POLICY_SHA, ROOT, STEPS, scenarios

WARMUP = 12
N_SHUFFLES = 99
SEED = 1701
RESULTS = ROOT / "reports/model/hot_loop_wall_pilot"
FEATURE_LIMIT_K = 2.0
MAX_GAIN = 0.10


@dataclass
class Case:
    building: int
    weather: str
    temp: np.ndarray
    baseline_error: np.ndarray
    persistence_mae: float
    walls: np.ndarray
    ahu: np.ndarray


def read_cases():
    cases, checksums = [], {}
    for scenario in scenarios():
        building = int(scenario.parent.name.split("_")[-1])
        path = CACHE / f"{scenario.parent.name}-{scenario.name}.npz"
        checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        with np.load(path) as data:
            temp, pred, target = (data[key] for key in ("origin", "forecast", "target"))
            assert str(data["policy_sha"]) == POLICY_SHA
            assert temp.shape == pred.shape == target.shape and temp.shape[0] == STEPS
            assert np.array_equal(temp[1:], target[:-1]) and np.isfinite([temp, pred, target]).all()
            ids = [int(name.split("_")[-1]) for name in data["zone_ids"]]
            walls = data["walls"]
        assignments = {}
        gin = (scenario / "config.gin").read_text(encoding="utf-8")
        for group, rooms in re.findall(r"^ahu_(\d+)_rooms\s*=\s*(\[[^\r\n]*\])", gin, re.M):
            for name in ast.literal_eval(rooms):
                assignments[int(name.split("_")[-1])] = int(group)
        assert set(assignments) == set(ids)
        ahu = np.array([assignments[i] for i in ids])
        assert np.array_equal(walls, walls.T) and not np.diag(walls).any()
        temp, pred, target = (a[WARMUP:] for a in (temp, pred, target))
        cases.append(Case(building, scenario.name, temp, target - pred,
                          float(np.mean(np.abs(target-temp))), walls, ahu))
    return cases, checksums


def features(cases, shuffle_seed=None):
    signals = []
    for c in cases:
        weights = c.walls
        if shuffle_seed is not None:
            # Hai thời tiết của cùng tòa dùng đúng một phép tráo, trong từng AHU.
            rng = np.random.default_rng([shuffle_seed, c.building])
            order = np.arange(len(c.ahu))
            for ahu_id in np.unique(c.ahu):
                idx = np.flatnonzero(c.ahu == ahu_id)
                order[idx] = rng.permutation(idx)
            weights = weights[np.ix_(order, order)]
        weights = weights / weights.sum(axis=1, keepdims=True)
        neighbor_temp = c.temp @ weights.T
        signals.append(np.clip(neighbor_temp - c.temp, -FEATURE_LIMIT_K, FEATURE_LIMIT_K))
    return signals


def score_folds(cases, signals, min_gain=0.0):
    # Với MAE, nghiệm là trung vị có trọng số của (sai số / tín hiệu).
    # Mỗi ca có tổng trọng số như nhau dù số phòng khác nhau.
    ratios, weights, owners = [], [], []
    for case, x in zip(cases, signals):
        active = np.abs(x) > 1e-12
        ratios.append(case.baseline_error[active] / x[active])
        weights.append(np.abs(x[active]) / x.size)
        owners.append(np.full(active.sum(), case.building))
    ratios, weights, owners = map(np.concatenate, (ratios, weights, owners))
    order = np.argsort(ratios)
    ratios, weights, owners = (a[order] for a in (ratios, weights, owners))
    gains = {}
    for test in BUILDINGS:
        train = owners != test
        cumsum = weights[train].cumsum()
        median = ratios[train][np.searchsorted(cumsum, cumsum[-1] / 2)]
        gains[test] = float(np.clip(median, min_gain, MAX_GAIN))
    maes = np.array([np.abs(c.baseline_error - gains[c.building]*x).mean()
                     for c, x in zip(cases, signals)])
    return gains, maes


def main():
    cases, checksums = read_cases()
    base = np.array([np.abs(c.baseline_error).mean() for c in cases])
    wall_signals = features(cases)
    gain, actual = score_folds(cases, wall_signals)
    signed_gain, signed_actual = score_folds(cases, wall_signals, min_gain=-MAX_GAIN)
    positive_null, signed_null = [], []
    for i in range(N_SHUFFLES):
        signals = features(cases, SEED+i)
        positive_null.append(score_folds(cases, signals)[1])
        signed_null.append(score_folds(cases, signals, min_gain=-MAX_GAIN)[1])
    permutations = np.stack(positive_null)
    signed_null = np.stack(signed_null)
    null_maes = permutations.mean(axis=1)
    rows = []
    for i, c in enumerate(cases):
        rows.append(dict(building=c.building, weather=c.weather, zones=c.temp.shape[1],
                         forecasts=c.temp.size, wall_pairs=int(np.count_nonzero(c.walls)//2),
                         gain=gain[c.building], persistence_mae=c.persistence_mae,
                         hot_loop_mae=base[i], wall_mae=actual[i],
                         delta_mae=actual[i]-base[i], shuffled_mae_median=np.median(permutations[:, i]),
                         exploratory_signed_gain=signed_gain[c.building], signed_wall_mae=signed_actual[i],
                         signed_shuffled_mae_median=np.median(signed_null[:, i])))
    by_building = []
    for b in BUILDINGS:
        mask = np.array([c.building == b for c in cases])
        by_building.append(dict(building=b, hot_loop_mae=float(base[mask].mean()),
                                wall_mae=float(actual[mask].mean()),
                                delta_mae=float((actual[mask]-base[mask]).mean()), gain=gain[b]))
    wins = sum(row['delta_mae'] < -1e-12 for row in by_building)
    commit = subprocess.check_output(['git', '-C', str(ROOT / 'starter-kit'), 'rev-parse', 'HEAD'],
                                     text=True).strip()
    summary = dict(policy_sha256=POLICY_SHA, starter_commit=commit,
                   buildings=BUILDINGS, climates=CLIMATES, steps_per_case=STEPS,
                   discarded_steps=WARMUP, num_shuffles=N_SHUFFLES, first_shuffle_seed=SEED,
                   forecasts=sum(c.temp.size for c in cases), fit="MAE, các ca cùng trọng số",
                   gain_limit=MAX_GAIN, feature_limit_k=FEATURE_LIMIT_K,
                   hot_loop_mae=float(base.mean()), wall_mae=float(actual.mean()),
                   persistence_mae=float(np.mean([c.persistence_mae for c in cases])),
                   diff_mae=float((actual-base).mean()), improvement_pct=float(100*(1-actual.mean()/base.mean())),
                   shuffled_mae_median=float(np.median(null_maes)),
                   shuffled_q05_q95=np.quantile(null_maes,[.05,.95]).tolist(),
                   shuffles_tied_or_better=int(np.sum(null_maes<=actual.mean()+1e-12)),
                   buildings_improved=int(wins), scenarios_improved=int((actual<base-1e-12).sum()),
                   exploratory_signed=dict(wall_mae=float(signed_actual.mean()),
                       improvement_pct=float(100*(1-signed_actual.mean()/base.mean())),
                       shuffled_mae_median=float(np.median(signed_null.mean(axis=1))),
                       shuffles_tied_or_better=int(np.sum(signed_null.mean(axis=1)<=signed_actual.mean()+1e-12)),
                       gain_by_building=signed_gain),
                   per_building=by_building, trace_sha256=checksums)
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "scenarios.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (RESULTS / "summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Đã chấm {summary['forecasts']:,} dự báo. MAE Hot Loop {base.mean():.8f} K, "
          f"chung tường {actual.mean():.8f} K, tráo trung vị {np.median(null_maes):.8f} K.")


if __name__ == "__main__":
    main()

