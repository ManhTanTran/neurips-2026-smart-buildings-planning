import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import benchmark as b


class TestSeeds(unittest.TestCase):
    def test_plan(self):
        jobs = b.jobs()
        self.assertEqual({j["case"] for j in jobs[:4]}, b.SCREEN)
        self.assertEqual({j["seed"] for j in jobs[:4]}, {73001})
        self.assertEqual(len({(j["case"], j["seed"]) for j in jobs[:40]}), 40)
        self.assertEqual(len(set(map(b.checkpoint, jobs))), 44)

    def test_scores(self):
        trace = {k: np.array([-1., 2.]) for k in ("score", "comfort", "energy", "carbon")}
        trace.update(people=np.array([0., 3.]), hour=np.array([6., 10.]))
        result = b.measure(trace, ["a", "a"])
        self.assertEqual(result["first_hour"], 10)
        self.assertEqual(result["morning_score"], -.5)
        self.assertEqual(result["score"], .5)

    def test_sampling(self):
        result = b.resample(np.array([[1., 3.], [3., 1.]]))
        self.assertEqual(result["common"]["sd"], 0)
        self.assertAlmostEqual(result["independent"]["sd"], np.sqrt(.5))

    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(b, "OUT", b.Path(tmp)):
            j = b.jobs()[0]
            path = b.checkpoint(j)
            log = path.with_suffix(".csv.gz")
            log.write_bytes(b"abc")
            b.p.write_json(path, dict(**j, log_sha=b.p.file_sha(log)))
            self.assertEqual(b.read(j)["seed"], 73001)
            log.write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                b.read(j)
