"""Kiểm tra phân tích dev_14 với ZIP giả trong bộ nhớ."""
import io
import json
import unittest
import zipfile

import numpy as np

from . import dev14_D as d


def sample():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for i, arm in enumerate(d.ARMS):
            values = {k: np.zeros(d.STEPS) for k in (*d.METRICS,"weekday","people","deviation_people")}
            values["hour"] = np.arange(d.STEPS)%288/12
            values["energy"][:] = 1.
            values["energy"][values["hour"] < 1] += i
            values["score"] = values["energy"].copy()
            values["tmin"] = np.full(d.STEPS, 291.)
            row = dict(case="c",arm=arm,steps=d.STEPS,seed=71004,version="test",seconds=1.,
                       margin_changes=5,hot=0,cold=0,tmin=17.85,energy=1+i/24,comfort=0,carbon=0,
                       score=1+i/24,action_sha=str(i)*64,**dict.fromkeys(d.SHA,"a"*64))
            buf = io.BytesIO()
            np.savez_compressed(buf,**values)
            z.writestr(f"c_{arm}.json",json.dumps(row))
            z.writestr(f"c_{arm}.npz",buf.getvalue())
    return stream.getvalue()


class TestDevD(unittest.TestCase):
    def test_batch(self):
        blob = sample()
        with self.assertRaises(zipfile.BadZipFile):
            d.batch(blob[:-30],["c"],"test")
        with self.assertRaises(ValueError):
            d.batch(blob,["c"],"other")
        data = d.batch(blob,["c"],"test")
        pairs,hours = d.analyze(data,{"c":{"group":"D2"}})
        self.assertEqual(len(hours),72)
        self.assertAlmostEqual(pairs[-1]["score"],1/24)
        self.assertAlmostEqual(hours[0]["score"],1/24)
        self.assertEqual(hours[1]["score"],0.)
        data["c","AM"][0]["zone_sha"] = "b"*64
        with self.assertRaises(ValueError):
            d.check_pair(data["c","D1"],data["c","AM"])

    def test_threshold(self):
        self.assertFalse(d.violation(dict(comfort=.25,energy=-2,carbon=1)))
        self.assertTrue(d.violation(dict(comfort=.251,energy=-2,carbon=1)))
        self.assertTrue(d.violation(dict(comfort=.001,energy=1,carbon=0)))

    def test_clusters(self):
        rows = [dict(case=c,score=x,base=1,candidate=1+x,violation=0,seconds=0,
                     comfort=0,carbon=0,energy=x)
                for c,x in (("a/1",-.3),("a/2",-.3),("b/1",.3))]
        s = d.summary(rows)
        self.assertAlmostEqual(s["score"],-.1)
        self.assertAlmostEqual(s["without_best"],.3)
        self.assertEqual(s["ci"],[-.3,.3])
