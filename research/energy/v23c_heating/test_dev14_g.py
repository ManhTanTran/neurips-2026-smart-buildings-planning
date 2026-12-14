"""Kiểm thử số liệu giả cho dev14 G, không mô phỏng."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np

if __package__:
    from . import dev14_g as g
else:
    import dev14_g as g


def fake():
    h = np.arange(g.N)/12 % 24
    wd = np.arange(g.N)//288 % 7
    gas = np.zeros(g.N)
    gas[36:48] = 1000
    cold = np.zeros(g.N)
    cold[72] = 2
    people = cold.copy()
    a = dict(hour=h, weekday=wd, gas_w=gas, cold=cold, people=people, deviation_people=cold,
             hot=cold*0, score=cold*.5, comfort=cold*.5, energy=cold*0, carbon=cold*0)
    r = dict(steps=g.N, seed=71004, version="test", cold=2, hot=0, energy=0, carbon=0,
             comfort=1/g.N, score=1/g.N, initial_sha="a", occupancy_sha="b", zone_sha="c")
    return r, a


class TestDev14(unittest.TestCase):
    def test_units(self):
        _, a = fake()
        w = dict(g.windows(a))
        v = g.metrics(a, w["03-10_gas"])
        self.assertEqual(v["gas_kwh"], 1)
        self.assertEqual(v["cold_person_kmin"], 10)
        self.assertEqual(v["score"], 1/g.N)
        self.assertEqual(v["steps"], 84)
        self.assertEqual(w["03-06_work"].sum(), 22*36)
        self.assertEqual(w["06-10_work"].sum(), 22*48)
        np.testing.assert_array_equal(w["03-10_work"], w["03-06_work"] | w["06-10_work"])
        self.assertEqual(sum(w[f"h{i:02}"].sum() for i in range(24)),g.N)

    def test_pairs(self):
        r, a = fake()
        cases = ["x/denver_1","y/atlanta_4"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"data.zip"
            path.write_bytes(b"PK")
            with self.assertRaises(zipfile.BadZipFile):
                g.load_batch(path, cases, "test")
            for bad in (False, True):
                with zipfile.ZipFile(path, "w") as z:
                    for case in cases:
                        for arm in g.ARMS:
                            name = case.replace("/","__")+"_"+arm
                            meta = dict(r, case=case, arm=arm)
                            if bad and arm=="AD":
                                meta["zone_sha"]="d"
                            z.writestr(name+".json",json.dumps(meta))
                            buf = io.BytesIO()
                            np.savez_compressed(buf,**dict(a,gas_w=a["gas_w"]*(2 if arm=="A" else 1)))
                            z.writestr(name+".npz",buf.getvalue())
                if bad:
                    with self.assertRaisesRegex(ValueError,"zone_sha"):
                        g.load_batch(path,cases,"test")
                else:
                    result = g.aggregate(g.table(g.load_batch(path,cases,"test")))
                    row = result.query("group=='dev14' and arm=='A' and window=='03-10_gas'").iloc[0]
                    self.assertEqual(row.d_gas_kwh,1.)
                    self.assertEqual(row.worse_gas,2)
                    self.assertEqual(row.d_cold_person_kmin,0)

    def test_wrong_total(self):
        r, a = fake()
        with self.assertRaisesRegex(ValueError,"Sai tổng cold"):
            g.validate(dict(r, case="x", arm="A", cold=3), a, "test","x","A")
