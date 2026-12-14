"""Tổng hợp sau khi chấm đủ lượt."""
from collections import defaultdict
import numpy as np

FIELDS = ("score", "energy", "carbon", "comfort", "fan_w", "cooling_w", "pump_w", "gas_w",
          "cold_k_min", "occupied_cold", "occupied_penalty", "night_cost", "next_cost",
          "morning_cost", "morning_cold", "morning_comfort", "mixed_steps", "mixed_need",
          "changed", "changed_heat", "heat_steps", "seconds", "policy_ms")


def summarize(trace, logs):
    hour = trace["hour"]
    morning = (hour >= 6) & (hour < 10)
    night = (hour >= 18) | (hour < 6)
    cold = np.array([r["cold_k_min"] for r in logs])
    heat = np.array([r["heat"] for r in logs], bool)
    total = lambda key, mask: float(trace[key][mask].sum())
    reached = [r["reached_min"] for r in logs if r["reached_min"] >= 0]
    return dict(score=abs(float(trace["score"].mean())),
                **{k: float(trace[k].mean()) for k in FIELDS[1:8]},
                cold_k_min=float(cold.sum()), morning_cold=float(cold[morning].sum()),
                occupied_cold=sum(r["occupied_cold"] for r in logs),
                occupied_penalty=total("comfort", trace["people"] > 0),
                night_cost=total("score", night), next_cost=total("score", (hour>=6)&(hour<12)),
                morning_cost=total("score", morning), morning_comfort=total("comfort", morning),
                mixed_steps=int((heat & (trace["cooling_w"] > 1)).sum()),
                mixed_need=sum(r["mixed_need"] for r in logs),
                changed=sum(r["changed"] for r in logs),
                changed_heat=sum(r["changed"]*r["heat"] for r in logs),
                heat_steps=int(heat.sum()), recoveries=len(reached),
                reached_min=float(np.mean(reached)) if reached else None)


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
