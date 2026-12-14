"""Tích phân các bước 5 phút. Đánh dấu riêng các cửa sổ bị cắt."""
from collections import defaultdict
from datetime import date, timedelta
import numpy as np

COUNTS = ("eligible", "scheduled", "engaged", "trigger", "requested", "raised",
          "dispatch_on", "coil_zones", "heat")
EXPOSURE = tuple(f"{k}_{t}" for k in ("kh", "zh") for t in (0, 5, 8))
FIELDS = ("score", "energy", "carbon", "comfort", "gas_kwh", "electric_kwh",
          "tmin", "morning_cost", *COUNTS, *EXPOSURE)


def aggregate(rows):
    zones = [k for k in rows[0] if k.startswith("C_")]
    temps = np.array([[r[k] for k in zones] for r in rows])
    assert np.isfinite(temps).all()
    stats = {k: sum(r[k] for r in rows) for k in COUNTS}
    for k in ("score", "energy", "carbon", "comfort"):
        stats[k+"_sum"] = total = sum(r[k] for r in rows)
        stats[k] = (abs(total) if k == "score" else total) / len(rows)
    stats.update(gas_kwh=sum(r["gas_w"] for r in rows)/12000,
                 electric_kwh=sum(r["fan_w"]+r["pump_w"]+r["cooling_w"] for r in rows)/12000,
                 morning_cost=sum(r["score"] for r in rows if 6 <= r["hour"] < 10),
                 tmin=float(temps.min()))
    for t in (0, 5, 8):
        stats[f"kh_{t}"] = float(np.maximum(t-temps, 0).sum()/12)
        stats[f"zh_{t}"] = float((temps < t).sum()/12)
    stats.update(zip(zones, temps.min(axis=0).tolist()))
    return stats


def summarize(rows, end):
    groups = defaultdict(list)
    for r in rows:
        d, h = date.fromisoformat(r["time"][:10]), r["hour"]
        groups["day", d].append(r)
        if h >= end or h < 10:
            key = d + timedelta(days=int(h >= end))
            groups["combined", key].append(r)
            groups["morning" if 6 <= h < 10 else "night", key].append(r)
    hours = dict(day=24, night=30-end, morning=4, combined=34-end)
    periods = [dict(window=w, date=str(d), n=len(rs), full=len(rs) == hours[w]*12,
                    **aggregate(rs)) for (w, d), rs in groups.items()]
    return aggregate(rows), periods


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
