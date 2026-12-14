"""Đánh giá ngoại tuyến. Không nhập mô-đun này từ policy."""
from collections import defaultdict

import numpy as np
import pandas as pd

PARTS = ["energy", "carbon", "comfort"]
KEY = ["case", "seed", "steps", "initial_sha", "occupancy_sha"]


def labels(trace, gaps, forecasts, zones):
    """Nhãn từ nhiệt kế v23c, cùng trục bước với cờ tiện nghi quan sát được."""
    rows = []
    now = trace.now.to_numpy(bool)
    for start in np.flatnonzero(now & ~np.r_[True, now[:-1]]):
        day = trace.date.iloc[start]
        daily = trace[trace.date == day]
        present = daily.index[daily.people > 0]
        for kind, first, length in (("lịch", start, 6),
                                    ("có người", present[0] if len(present) else None, 1)):
            if first is None or first + length > len(trace):
                continue
            if kind == "lịch" and not now[first:first + length].all():
                continue
            burden = np.maximum(gaps[first:first + length], 0).sum(axis=0) * 5
            for minutes in (60, 30, 15):
                t = start - minutes // 5
                if t < 0 or t >= first or trace.minutes.iloc[t] != minutes:
                    continue
                for j, zone in enumerate(zones):
                    values = [gaps[t, j], forecasts[t, j], burden[j]]
                    if np.isfinite(values).all():
                        rows.append([kind, minutes, day, t, first, zone, *values])
    return pd.DataFrame(rows, columns=["label", "minutes", "date", "step", "target", "zone",
                                       "temperature", "risk", "kmin"])


def metrics(frame, method, threshold):
    from sklearn.metrics import average_precision_score

    y = frame.kmin > 0
    pred = frame[method] >= threshold
    tp, fp = int((pred & y).sum()), int((pred & ~y).sum())
    total = float(frame.kmin.sum())
    missed = float(frame.kmin[~pred].sum())
    return dict(method=method, n=len(y), prevalence=float(y.mean()) if len(y) else None,
                precision=tp / (tp + fp) if tp + fp else None,
                recall=tp / int(y.sum()) if y.any() else None, false_alarms=fp,
                fpr=fp / int((~y).sum()) if (~y).any() else None,
                pr_auc=float(average_precision_score(y, frame[method])) if y.nunique() == 2 else None,
                kmin=total, missed_kmin=missed, missed_fraction=missed / total if total else None)


def paired(left, right):
    if any(left[k] != right[k] for k in KEY):
        raise ValueError("Khác nguồn, seed hoặc thời lượng")
    out = {k: left[k] for k in KEY}
    for key in ["score", *PARTS, "seconds", "policy_seconds", "comfort_06_10", "rest", "morning"]:
        out["base_" + key] = left[key]
        out["risk_" + key] = right[key]
        out[key] = right[key] - left[key]
    out["pct"] = 100 * out["score"] / left["score"] if left["score"] else None
    out["selected"] = left["selected"]
    out["same_actions"] = left["action_sha"] == right["action_sha"]
    out["diagnostics"] = right["diagnostics"]
    return out


def aggregate(rows):
    buildings = defaultdict(list)
    for r in rows:
        buildings[r["case"].split("/")[0]].append(r)
    values = np.array([[sum(r["score"] for r in group), len(group)] for group in buildings.values()])
    best = list(buildings)[np.argmin(values[:, 0] / values[:, 1])]
    rest = [r["score"] for r in rows if r["case"].split("/")[0] != best]
    ci = None
    if len(values) >= 4:
        idx = np.random.default_rng(2303).integers(len(values), size=(5000, len(values)))
        sums = values[idx].sum(axis=1)
        ci = np.quantile(sums[:, 0] / sums[:, 1], [.025, .975]).tolist()
    means = {k: float(np.mean([r[k] for r in rows])) for k in rows[0]
             if k.startswith(("base_", "risk_")) or k in PARTS + ["score", "rest", "morning", "comfort_06_10"]}
    return dict(n=len(rows), wins=sum(r["score"] < 0 for r in rows), means=means,
                pct=100 * means["score"] / means["base_score"] if means["base_score"] else None,
                worst=max(rows, key=lambda r: r["score"]), removed=best,
                without_best=float(np.mean(rest)) if rest else None, ci95_delta=ci)
