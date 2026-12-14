"""Đánh giá ngoài controller, lấy trung bình đều trên các lượt đầy đủ."""
from collections import defaultdict
import numpy as np

from .cases import MANIFEST

FIELDS = ("case", "seed", "steps", "initial_sha", "occupancy_sha")
METRICS = ("score", "energy", "carbon", "comfort", "pre_kwh", "first2", "score_06_10", "seconds")


def compare(left, right, train=False, original=None):
    def index(rows):
        data = {tuple(r[k] for k in FIELDS): r for r in rows}
        if len({key[:3] for key in data}) != len(rows):
            raise ValueError("Trùng lượt")
        return data
    a, b = index(left), index(right)
    if not a or a.keys() != b.keys():
        raise ValueError("Cặp khác nguồn hoặc thiếu lượt")
    pairs = []
    groups = defaultdict(list)
    for key, ref in a.items():
        new = b[key]
        delta = {m: new[m] - ref[m] for m in METRICS}
        pairs.append(dict(zip(FIELDS, key), delta=delta, pct=100 * delta["score"] / ref["score"],
                          selected=ref["selected"], action_changed=ref["action_sha"] != new["action_sha"]))
        groups[ref["case"].split("/")[0]].append(delta["score"])
    base = {m: float(np.mean([r[m] for r in left])) for m in METRICS}
    cand = {m: float(np.mean([r[m] for r in right])) for m in METRICS}
    delta = {m: cand[m] - base[m] for m in METRICS}
    best = min(groups, key=lambda g: np.mean(groups[g]))
    rest = [d for g in groups if g != best for d in groups[g]]
    out = dict(n=len(a), baseline=base, candidate=cand, delta=delta, pct=100 * delta["score"] / base["score"],
               wins=sum(p["delta"]["score"] < 0 for p in pairs),
               buildings_won=sum(int(np.mean(v) < 0) for v in groups.values()),
               worst=max(pairs, key=lambda p: p["delta"]["score"]), best_building=best,
               without_best=float(np.mean(rest)) if rest else None, pairs=pairs)
    if len(groups) >= 8:
        totals, sizes = np.array([(sum(v), len(v)) for v in groups.values()]).T
        ix = np.random.default_rng(42).integers(len(groups), size=(10000, len(groups)))
        out["cluster_ci95"] = np.quantile(totals[ix].sum(1) / sizes[ix].sum(1), [.025, .975]).tolist()
    if train:
        winter = np.array([k[0].split("/")[1] in MANIFEST["winter_strips"] for k in a])
        x, y = (np.array([data[k]["score"] for k in a]) for data in (a, b))
        if original is not None:
            reference = index(original)
            if reference.keys() != a.keys():
                raise ValueError("Biên nhận T6 không khớp")
            ref = np.array([reference[k]["score"] for k in a])
        else:
            ref = x
        weights = ref.mean() * np.where(winter, .4 / ref[winter].sum(), .6 / ref[~winter].sum())
        out["t6"] = dict(reference="v23c" if original is None else "v20",
                         baseline=float(weights @ x), candidate=float(weights @ y),
                         delta=float(weights @ (y-x)), pct=float(100 * (weights @ (y-x)) / (weights @ x)))
    return out
