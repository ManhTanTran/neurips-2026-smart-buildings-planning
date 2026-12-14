"""Kiểm thử bộ ghép cặp và tiếp tục, chỉ dùng số liệu giả."""
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch
import benchmark as b
from metrics import FIELDS, compare


class TestBatch(unittest.TestCase):
    def test_resume(self):
        jobs = set()

        def fake(cmd, **kwargs):
            job = json.loads(cmd[-2])
            path = Path(cmd[-1])
            self.assertNotIn(path, jobs)
            jobs.add(path)
            log = path.with_suffix(".csv.gz")
            log.write_bytes(b"test")
            result = dict.fromkeys(FIELDS, 0.)
            result.update(job)
            result.update(score={"v23c":1., "G1":.9, "G2":.95}[job["arm"]],
                          initial_sha="a", occupancy_sha="b", action_sha=job["arm"],
                          log_sha=b.p.file_sha(log))
            b.p.write_json(path, result)

        with patch("builtins.print"), TemporaryDirectory() as folder, patch.object(b,"OUT",Path(folder)), patch.object(
                b.subprocess,"run",fake):
            b.benchmark("confirm",13)
            b.benchmark("confirm",0)
            summary = json.loads((b.OUT/"summary.json").read_text("utf8"))
            self.assertEqual(len(jobs),44)
            self.assertTrue(summary["complete"])
            self.assertEqual(summary["locked"],"G1")
            self.assertEqual(len(summary["unused"]["G1"]["pairs"]),16)
            self.assertEqual(len(summary["confirm"]["G1"]["pairs"]),20)
            row = json.loads(next(b.OUT.glob("train_*.json")).read_text("utf8"))
            for field in ("initial_sha","occupancy_sha","seed","case","steps"):
                with self.assertRaises(ValueError):
                    compare([row],[dict(row, **{field:None})])
