"""Kiểm tra số liệu bằng Python với pandas và numpy."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent


def table(name, mode, n):
    d = pd.read_csv(ROOT / (name + ".csv"))
    np.testing.assert_allclose(d.score, d.comfort + d.energy + d.carbon, atol=1e-8)
    x = d.pivot(index=["case", "seed"], columns=mode, values="score")
    assert x.shape == (6, n) and x.notna().all().all()
    print(name, pd.DataFrame({"điểm": x.mean(), "giảm %": 100*(1-x.sum()/x.base.sum())}), sep="\n")
    return x


margin = table("margin", "arm", 5)
lead = table("lead", "arm", 4)
np.testing.assert_array_equal(margin.base, lead.base)
live = table("week2", "mode", 2)
for case, group in live.groupby(level="case"):
    other = live.drop(case, level="case")
    print(case, f"{100*(1-group.live.sum()/group.base.sum()):+.4f}%",
          "khi bỏ tòa này", f"{100*(1-other.live.sum()/other.base.sum()):+.4f}%")

den = pd.read_csv(ROOT/"baseline.csv").pivot(index=["case","seed"], columns="week", values="cost")
assert den.shape == (6,2) and den.notna().all().all()
np.testing.assert_allclose(den[1], 2016*lead.base)
np.testing.assert_allclose(den[2], 2016*live.base)
d = pd.read_csv(ROOT/"paired.csv")
keys = ["case","seed","week","weekday"]
assert not d.duplicated(keys+["arm"]).any()
assert set(d.arm) == {-15,0,15,30,60}
g = d.groupby(keys)
assert len(g)==60 and g.size().eq(5).all()
for k,delta in [("score","delta24"),("next_cost","delta_next")]:
    base = d[k].where(d.arm==0).groupby([d[key] for key in keys]).transform("sum")
    np.testing.assert_allclose(d[k]-base, d[delta], atol=1e-8)
np.testing.assert_allclose(d.delta24+d.delta_next, d.delta48, atol=1e-8)
cols = ["delta24","delta_next","delta48"]
s = d.groupby("arm")[cols].sum()
for col in ("delta24","delta48"):
    s.loc["min_"+col] = d.loc[g[col].idxmin(),cols].sum()
print("Tác động từng nhánh, điểm phần trăm")
print((-100*s/den.to_numpy().sum()).round(4))
