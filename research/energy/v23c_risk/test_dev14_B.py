"""Kiểm thử trên trace giả, không gọi môi trường mô phỏng."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import numpy as np
import pandas as pd

from . import dev14_B as b


def sample(case, arm):
    t = {k: np.zeros(4) for k in b.FIELDS}
    t["hour"] = np.array([5.99, 6., 9.99, 10.])
    t["tmin"][:] = 294.
    t["energy"][:] = 1.
    t["score"][:] = 1.
    r = dict(case=case, arm=arm, version="v", seed=71004, steps=4, energy=1., carbon=0.,
             comfort=0., score=1., seconds=2., margin_changes=1, lead_changes=2,
             hot=0., cold=0., tmin=20.85, action_sha="a"*64, **{k:"b"*64 for k in b.HASHES})
    return r, t


class TestDev(unittest.TestCase):
    def test_boundary_and_rebound(self):
        l, a = sample("x/y", "AD")
        r, t = sample("x/y", "ADB")
        t["score"] = t["energy"] = np.array([1., .5, .5, 1.25])
        r.update(score=.8125, energy=.8125, action_sha="c"*64)
        b.validate(r, t, 4)
        row = b.pair(l, r, a, t)
        self.assertEqual(row["am_score"], -.25)
        self.assertEqual(row["other_score"], .0625)
        self.assertTrue(row["changed"] and row["win"])
        self.assertEqual(row["pct"], -18.75)

    def test_hash_and_data(self):
        l, a = sample("x/y", "AD")
        r, t = sample("x/y", "ADB")
        self.assertFalse(b.pair(l, r, a, t)["changed"])
        for key in (*b.HASHES, "seed", "steps", "case", "version"):
            with self.assertRaises(ValueError):
                b.pair(l, dict(r, **{key: "sai"}), a, t)
        t["score"][0] += .01
        with self.assertRaises(AssertionError):
            b.validate(r, t, 4)
        with self.assertRaises(AssertionError):
            b.pair(l, r, a, t)

    def test_concentration(self):
        df = pd.DataFrame(dict(building=["x","x","z","y"], score=[-.3,-.2,.1,0.], AD_score=[1.]*4))
        result = b.stats(df)
        self.assertAlmostEqual(result["share"], .6)
        self.assertAlmostEqual(result["without"], .05)
        self.assertEqual(result["best"], "x")
        self.assertIsNone(b.stats(df.assign(score=0.))["share"])

    def test_archive(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as root:
            path = Path(root) / "test_dev14_B.zip"
            cases = ["x/y", "z/y"]
            with zipfile.ZipFile(path, "w") as archive:
                for case in cases:
                    for arm in b.ARMS:
                        r, t = sample(case, arm)
                        key = case.replace("/", "__") + "_" + arm
                        buf = io.BytesIO()
                        np.savez_compressed(buf, **t)
                        archive.writestr(key + ".npz", buf.getvalue())
                        archive.writestr(key + ".json", json.dumps(r))
            with patch.object(b, "N", 4):
                self.assertEqual(len(b.batch(path, cases, "v")), 2)
                with self.assertRaises(ValueError):
                    b.batch(path, cases, "khác")
            path.write_bytes(path.read_bytes()[:-30])
            with self.assertRaises((zipfile.BadZipFile, ValueError)):
                b.batch(path, cases, "v")


if __name__ == "__main__":
    unittest.main()
