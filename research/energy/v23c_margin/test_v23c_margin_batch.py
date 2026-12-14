"""Kiểm tra checkpoint của gói notebook trên các biên nhận giả."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class TestBatch(unittest.TestCase):
    @unittest.skipIf(bool(__package__), "Chỉ chạy trên gói notebook đã giải nén")
    @patch("builtins.print")
    def test_resume(self, _print):
        import benchmark as b
        from metrics import FIELDS

        calls = []

        def fake(args, check):
            job = json.loads(args[2])
            path = Path(args[3])
            calls.append(job["arm"])
            log = path.with_suffix(".csv.gz")
            log.write_bytes(b"abc")
            row = dict.fromkeys(FIELDS, 1.)
            row.update(job, initial_sha="a", occupancy_sha="b", action_sha=job["arm"],
                       changed=2, log_sha=b.p.file_sha(log), morning_hot=1.)
            row["score"] = {"v23c": 1., "D1": .98, "D2": .97}[job["arm"]]
            b.p.write_json(path, row)

        with tempfile.TemporaryDirectory(dir=b.ROOT) as folder, patch.object(
                b, "OUT", Path(folder)), patch.object(b.subprocess, "run", fake):
            b.benchmark("confirm", 5)
            summary = b.OUT / "summary.json"
            self.assertFalse(json.loads(summary.read_text("utf8"))["complete"])
            self.assertEqual(calls, ["v23c"]*4 + ["D1"])
            b.benchmark("confirm", 0)
            result = json.loads(summary.read_text("utf8"))
            self.assertTrue(result["complete"])
            self.assertEqual(result["locked"], "D2")
            self.assertEqual(len(calls), 44)
            self.assertAlmostEqual(result["screen"]["D2-D1"]["delta"]["score"], -.01)
            self.assertEqual(result["unused"]["D2"]["wins"], 16)
            self.assertAlmostEqual(result["confirm"]["D2"]["t6_v23c"]["delta"], -.03)
            next(b.OUT.glob("*.csv.gz")).write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                b.benchmark("confirm", 0)


    @unittest.skipIf(bool(__package__), "Chỉ chạy trên gói notebook đã giải nén")
    def test_record(self):
        from datetime import datetime
        from types import SimpleNamespace
        import gzip
        import numpy as np
        import benchmark as b
        from test_v23c_margin import meta

        def fake(config, steps, seed, factory, record):
            policy = factory(meta(), None)
            z = SimpleNamespace(zone_air_temperature=299., cooling_setpoint_temperature=298.)
            info = SimpleNamespace(zone_reward_infos={"z": z})
            times = [(1, 9), (1, 19), (2, 9)]
            for day, hour in times:
                flag = int(hour == 9)
                action = policy.get_action(np.array([293., 299., flag, 2*flag, 304.]))
                record(None, policy, datetime(2023, 2, day, hour), action, info, None)
            trace = {k: np.ones(3) for k in ("score", "energy", "comfort", "carbon", "fan_w", "cooling_w")}
            trace["hour"] = np.array([9., 19., 9.])
            return trace, dict(initial_sha="a", occupancy_sha="b", action_sha="c", seconds=1.)

        with tempfile.TemporaryDirectory(dir=b.ROOT) as folder, patch.object(
                b, "train_config", return_value=None), patch.object(b.p, "run", fake):
            path = Path(folder) / "fake.json"
            b.run_one(dict(suite="train", arm="D1", case="test", steps=3, seed=1), path)
            r = json.loads(path.read_text("utf8"))
            self.assertEqual((r["hot_k_min"], r["after_steps"], r["next_steps"]), (15., 1, 1))
            with gzip.open(path.with_suffix(".csv.gz"), "rt", encoding="utf8") as f:
                self.assertIn("base_by_zone", f.readline())
                self.assertEqual(len(f.readlines()), 3)
