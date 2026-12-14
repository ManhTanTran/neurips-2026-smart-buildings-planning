"""Đo cả lượt, không cắt bỏ chi phí sau khi đổi biên."""
from collections import defaultdict
import numpy as np

FIELDS = ("score", "energy", "carbon", "comfort", "fan_w", "cooling_w", "hot_k_min",
          "after_cost", "next_cost", "morning_cost", "morning_hot", "morning_comfort",
          "seconds", "policy_ms")


def summarize(trace, logs):
    mean = lambda k: float(np.mean(trace[k]))
    count = lambda k: sum(row[k] for row in logs)
    hot = np.array([r["hot_k_min"] for r in logs])
    morning = (trace["hour"] >= 6) & (trace["hour"] < 10)
    after = np.array([r["after"] for r in logs], bool)
    following = np.array([r["following"] for r in logs], bool)
    return dict(score=abs(mean("score")), **{k: mean(k) for k in FIELDS[1:6]},
                hot_k_min=float(hot.sum()), morning_hot=float(hot[morning].sum()),
                morning_comfort=float(trace["comfort"][morning].sum()),
                morning_cost=float(trace["score"][morning].sum()),
                after_cost=float(trace["score"][after].sum()), after_steps=int(after.sum()),
                next_cost=float(trace["score"][following].sum()), next_steps=int(following.sum()),
                changed=count("changed"), ready=count("ready"), active=count("active"),
                events=logs[-1]["events"], limit_rate=count("limited") / max(1, count("ready")),
                slew_rate=count("slew") / max(1, count("ready")))


def compare(left, right, weighted=False):
    from project import winter_weights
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
    if weighted:
        weights = winter_weights(a)
        d = sum(w * r["score"] for w, r in zip(weights, pairs))
        result["t6_v23c"] = dict(reference=base, candidate=base + d, delta=d, pct=100*d/base,
            violations=sum(r["comfort"] > .25 * max(0., -r["energy"] - r["carbon"]) + 1e-12
                           for r in pairs))
    return result
