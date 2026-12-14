"""Kiểm tra bộ phân tích A bằng số liệu tạo tại chỗ."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import pandas as pd

from . import dev14 as dev


def fake():
    n = dev.N
    clock = np.arange(n) + 72
    t = dict(hour=clock%288/12, weekday=(6+clock//288)%7, people=np.zeros(n),
             score=np.ones(n), energy=np.ones(n), comfort=np.zeros(n), carbon=np.zeros(n),
             fan_w=np.ones(n)*1000, cooling_w=np.zeros(n), pump_w=np.zeros(n),
             cold=np.zeros(n),hot=np.zeros(n),mean_zone_k=np.ones(n)*296,tmin=np.ones(n)*295)
    row = dict(score=1., energy=1., comfort=0., carbon=0., cold=0., hot=0., tmin=21.85, seed=71004,
               steps=n, initial_sha="a"*64, occupancy_sha="b"*64, zone_sha="c"*64, version="m",
               action_sha="d"*64, seconds=1.,lead_changes=0)
    return row,t


class TestDev14(unittest.TestCase):
    def test_boundaries(self):
        row,t = fake()
        dev.validate_trace(row,t)
        masks = dev.windows(t)
        self.assertEqual(masks["pre"].sum(),22*42)
        self.assertEqual(masks["last_hour"].sum(),22*12)
        self.assertEqual(masks["morning"].sum(),30*48)
        self.assertTrue((masks["pre"].astype(int)+masks["morning"]+masks["rest"]==1).all())
        self.assertEqual(len(list(dev.day_pairs(t))),20)
        t["score"][2] = np.nan
        with self.assertRaises(ValueError):
            dev.validate_trace(row,t)

    def test_next_day(self):
        c = "b/a_1"
        r,b = fake()
        s,a = fake()
        for key in ["energy","score"]:
            a[key][216+30] += 2
            a[key][216+72] -= 1
            a[key][216+288] += 3
            a[key][216+288+30] += 4
        row,days = dev.calculate(c,{(c,"A"):(s,a),(c,"v23c"):(r,b)})
        self.assertAlmostEqual(row["delta_score"],8/8640)
        self.assertAlmostEqual(row["v23c_pre_kwh"],77.)
        for key, expected in dict(pre=2,morning=-1,day=1,overnight=3,next=7).items():
            self.assertAlmostEqual(days[0]["delta_"+key],expected/288)
        self.assertEqual(len(dev.aggregate(pd.DataFrame([row]),pd.DataFrame(days))),4)

    def test_zip(self):
        cases = ["b/a_1","c/a_1"]
        r,t = fake()
        buf = io.BytesIO()
        np.savez_compressed(buf,**t)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            f = Path(tmp)/"test.zip"
            for corrupt in [False,True]:
                with zipfile.ZipFile(f,"w") as z:
                    for c in cases:
                        for m in dev.ARMS:
                            k = c.replace("/","__")+"_"+m
                            rec = dict(r,case=c,arm=m)
                            if m=="A" and corrupt:
                                rec["zone_sha"]="9"*64
                            z.writestr(k+".json",json.dumps(rec))
                            z.writestr(k+".npz",buf.getvalue())
                if corrupt:
                    with self.assertRaises(ValueError):
                        dev.load_batch(f,cases,"m")
                else:
                    self.assertEqual(len(dev.load_batch(f,cases,"m")),4)
            f.write_bytes(f.read_bytes()[:100])
            with self.assertRaises(zipfile.BadZipFile):
                dev.load_batch(f,cases,"m")

    def test_clusters(self):
        df=pd.DataFrame(dict(building=["a","a","b"],v23c_score=[1.,1.,2.],delta_score=[-.1,-.1,.2]))
        ci,drop=dev.uncertainty(df)
        np.testing.assert_allclose(ci,[-10.,10.])
        self.assertAlmostEqual(drop["a"],10.)
