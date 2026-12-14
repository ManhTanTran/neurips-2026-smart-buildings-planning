"""Đối chiếu ghép cặp. Các khoảng tin cậy lấy lại mẫu theo tòa."""
import numpy as np

from .cases import META

PARTS = ("comfort", "energy", "carbon")
KEY = ("case", "seed", "steps", "initial_sha", "occupancy_sha")


def forecasts(rows):
    out = {}
    for label in ("all", "06_10", "startup", "occupied", "eligible"):
        for h in (1, 6):
            key = f"{label}_{h}_"
            n = sum(r["mae_sums"].get(key+"n", 0) for r in rows)
            out[key[:-1]] = dict(n=n, **{
                name: sum(r["mae_sums"].get(key+name, 0) for r in rows) / n if n else None
                for name in ("observer", "rls", "persistence")})
    return out


def paired(left, right, t6=False):
    def index(rows):
        table = {tuple(r[k] for k in KEY): r for r in rows}
        if len(table) != len(rows) or not rows:
            raise ValueError("Lượt trùng hoặc thiếu.")
        return table
    a, b = index(left), index(right)
    if a.keys() != b.keys():
        raise ValueError("Không khớp ca, seed, thời lượng hoặc SHA quan sát và người.")
    keys = sorted(a)
    buildings = np.array([key[0].split("/")[0] for key in keys])
    unique = np.unique(buildings)

    def values(table, name):
        return np.array([table[k][name] for k in keys], float)

    base, trial = values(a, "score"), values(b, "score")
    delta = trial - base
    worst = keys[delta.argmax()]
    groups = np.array([[base[buildings == u].sum(), delta[buildings == u].sum(),
                        np.sum(buildings == u)] for u in unique])
    best = unique[np.argmin(groups[:, 1] / groups[:, 2])]
    keep = buildings != best
    out = dict(n=len(keys), buildings=len(unique), wins=int(sum(delta < 0)),
               wins_building=int(sum(groups[:, 1] < 0)), worst=[*worst[:2], float(delta.max())],
               best_removed=str(best), without_best=float(delta[keep].mean()) if keep.any() else None,
               changed_runs=sum(a[k]["action_sha"] != b[k]["action_sha"] for k in keys))
    for name in ("score", *PARTS, "morning", "rest", "policy_ms", "step_ms"):
        x, y = values(a, name).mean(), values(b, name).mean()
        out[name] = dict(v23c=float(x), rls=float(y), delta=float(y-x),
                         pct=float(100*(y-x)/x) if x else None)
    if len(unique) >= 4:
        ids = np.random.default_rng(42).integers(len(unique), size=(5000, len(unique)))
        ref, diff, count = groups[ids].sum(1).T
        out["ci95_delta"] = np.quantile(diff/count, [.025, .975]).tolist()
        if np.all(ref > 0):
            out["ci95_pct"] = np.quantile(100*diff/ref, [.025, .975]).tolist()
    if t6:
        winter = np.array([k[0].split("/")[1] in META["winter_strips"] for k in keys])
        w = base.mean() * np.where(winter, .4/base[winter].sum(), .6/base[~winter].sum())
        parts = [values(b, k)-values(a, k) for k in PARTS]
        excess = parts[0] - .25 * np.maximum(0., -parts[1]-parts[2])
        penalty = np.where(excess > 1e-12, np.maximum(base, 1e-6)+10*excess, 0.)
        out["T6_rebased_v23c"] = dict(v23c=float(w@base), rls=float(w@trial), delta=float(w@delta),
                                      pct=float(100*(w@delta)/(w@base)), violations=int(sum(excess > 1e-12)),
                                      penalized=float(w@(trial+penalty)))
    return out
