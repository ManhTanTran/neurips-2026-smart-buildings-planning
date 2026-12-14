"""Tìm trên thang chuẩn hóa, phát lại ask/tell từ các biên nhận bất biến."""
from math import exp, log
from statistics import mean

from hvac.policies.v6_preflush.policy import V6Policy

COMMON = dict(BASE_MARGIN=(0, .10), MARGIN_SIGMA=(0, 4), ELECTRIC_WEIGHT=(1, 3.5),
              GAIN_RATE=(.003, .06), DISTURBANCE_RATE=(.5, .98), LEAD_BASE_HOURS=(.05, .75),
              LEAD_HOURS_PER_K=(0, .22), MASS_W_PER_M2K=(5, 18))
BOUNDS = {"warm": COMMON | dict(EMPTY_CONFIRM_HOURS=(.25, 1.5)),
          "cold": COMMON | dict(HOT_WATER_ACTIVE=(312, 342))}
TRAIN = {"warm": (1012, 1027, 1007, 1028, 1010, 1025, 1005, 1018),
         "cold": (1014, 1008, 1021, 1015)}


def projected(group, anchor):
    return {k: max(lo, min(hi, anchor.get(k, getattr(V6Policy, k))))
            for k, (lo, hi) in BOUNDS[group].items()}


def transform(group, values, inverse=False):
    result = {}
    for (k, (lo, hi)), value in zip(BOUNDS[group].items(), values, strict=True):
        if k == "GAIN_RATE":
            lo, hi = log(lo), log(hi)
        if inverse:
            value = lo + float(value) * (hi - lo)
            result[k] = exp(value) if k == "GAIN_RATE" else value
        else:
            value = log(value) if k == "GAIN_RATE" else value
            result[k] = (value - lo) / (hi - lo)
    return result


def evaluate(rows, base):
    delta, penalties = [], []
    comfort = saved = 0.
    for r, b in zip(rows, base, strict=True):
        if any(r[k] != b[k] for k in ("case", "initial_sha", "occupancy_sha")):
            raise ValueError(f"Khác trạng thái đầu hoặc số người ở {r['case']}")
        delta.append(r["score"] / b["score"] - 1)
        penalties.append(10 * max(0., r["score"] - 1.01 * b["score"]))
        comfort += r["comfort"] - b["comfort"]
        saved += b["energy"] + b["carbon"] - r["energy"] - r["carbon"]
    score = mean(r["score"] for r in rows)
    return dict(score=score, objective=score + mean(penalties), changes=delta,
                qualified=score < mean(b["score"] for b in base) and max(delta) <= .010000000000001,
                comfort_delta=comfort, energy_carbon_saved=saved,
                comfort_ratio=comfort / saved if saved > 0 else None)


def search(group, anchors, score):
    import cma
    initial = []
    for name in ("v6", "g01-02", "MILD", "COLD"):
        params = projected(group, anchors.get(name, {}))
        initial.append((score(name, params), params))
    best, center = min(initial, key=lambda pair: pair[0])
    x0 = list(transform(group, center.values()).values())
    es = cma.CMAEvolutionStrategy(x0, .15, dict(bounds=[0, 1], popsize=10, seed=74010, verbose=-9))
    stale = 0
    for g in range(1, 9):
        xs = es.ask()
        values = [score(f"cma-g{g:02}-{i:02}", transform(group, x, inverse=True))
                  for i, x in enumerate(xs, 1)]
        es.tell(xs, values)
        previous, best = best, min(best, *values)
        stale = stale + 1 if previous - best < .0005 * previous else 0
        if stale == 2:
            return "Hai thế hệ liên tiếp cải thiện dưới 0,05%."
    return "Đã chấm đủ tám thế hệ."
