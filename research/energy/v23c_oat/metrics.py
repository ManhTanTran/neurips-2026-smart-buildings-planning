"""Điểm toàn lượt và sai số dự báo tại thời điểm nhận nhãn."""
from collections import defaultdict
import numpy as np

FIELDS = ("score", "energy", "carbon", "comfort", "fan_w", "cooling_w", "gas_w",
          "morning_cost", "morning_comfort", "recovery_cost", "recovery_comfort",
          "recovery_energy", "recovery_carbon", "post_cost", "post_comfort",
          "changed", "diff", "flush_diff", "flush", "eligible", "trusted")


def summarize(trace, logs):
    result = {k: float(np.mean(trace[k])) for k in FIELDS[:7]}
    result["score"] = abs(result["score"])
    for k in FIELDS[-6:]:
        result[k] = sum(r.get(k, 0) for r in logs)
    for label, start, stop in (("morning", 6, 10), ("recovery", 6, 12), ("post", 12, 18)):
        mask = (trace["hour"] >= start) & (trace["hour"] < stop)
        for k in ("score", "comfort", "energy", "carbon"):
            result[label+"_"+("cost" if k == "score" else k)] = float(trace[k][mask].sum())
    for h in (3, 6, 12):
        for flag in (0, 1):
            for model in ("persist", "trend"):
                values = [r[f"{model}{h}"] for r in logs if r[f"near{h}"] == flag]
                prefix = f"{model}_{5*h}_{flag}_"
                result[prefix+"n"] = len(values)
                result[prefix+"mae"] = float(np.mean(np.abs(values))) if values else None
                result[prefix+"bias"] = float(np.mean(values)) if values else None
    return result


def compare(left, right):
    key = lambda r: tuple(r[k] for k in ("case", "seed", "steps", "initial_sha", "occupancy_sha"))
    a, b = sorted(left, key=key), sorted(right, key=key)
    keys = list(map(key, a))
    if not a or keys != list(map(key, b)) or len({k[:3] for k in keys}) != len(a):
        raise ValueError("Không thể ghép đủ cặp duy nhất cùng nguồn")
    pairs, groups = [], defaultdict(list)
    for x, y in zip(a, b, strict=True):
        delta = {k: y[k] - x[k] for k in FIELDS}
        groups[x["case"].split("/")[0]].append(delta["score"])
        pairs.append(dict(case=x["case"], seed=x["seed"], selected=x["selected"],
                          pct=100 * delta["score"] / x["score"], **delta))
    buildings = {k: float(np.mean(v)) for k, v in groups.items()}
    best = min(buildings, key=buildings.get)
    rest = [v for k, vs in groups.items() if k != best for v in vs]
    base = float(np.mean([x["score"] for x in a]))
    means = {k: float(np.mean([row[k] for row in pairs])) for k in FIELDS}
    result = dict(reference=base, candidate=base + means["score"], delta=means,
                  pct=100 * means["score"] / base, wins=sum(r["score"] < 0 for r in pairs),
                  worst=max(pairs, key=lambda r: r["score"]), buildings=buildings,
                  removed=best, without_best=float(np.mean(rest)) if rest else None, pairs=pairs,
                  same_actions=sum(x["action_sha"] == y["action_sha"] for x, y in zip(a, b)))
    if len(groups) >= 8:
        sums = np.array([sum(v) for v in groups.values()])
        sizes = np.array([len(v) for v in groups.values()])
        idx = np.random.default_rng(42).integers(len(groups), size=(5000, len(groups)))
        sample = sums[idx].sum(axis=1) / sizes[idx].sum(axis=1)
        result["bootstrap95"] = np.quantile(sample, [.025, .975]).tolist()
    return result
