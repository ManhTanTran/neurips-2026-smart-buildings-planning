"""Kiểm tra bằng điểm giả và chuỗi reward đổi dấu."""
import unittest
import numpy as np

if __package__:
    from .metrics import compare, summarize, FIELDS
else:
    from metrics import compare, summarize, FIELDS


class TestMetrics(unittest.TestCase):
    def test_signed(self):
        trace = {k: np.zeros(2) for k in FIELDS}
        trace.update(score=np.array([3., -1.]), hour=np.array([8., 19.]))
        logs = [dict(hot_k_min=1, after=i, following=1-i, changed=0, ready=0, active=0,
                     events=0, limited=0, slew=0) for i in (0, 1)]
        stats = summarize(trace, logs)
        self.assertEqual((stats["score"], stats["after_cost"], stats["next_cost"]), (1, -1, 3))

    def test_pairing(self):
        a = [dict(dict.fromkeys(FIELDS, 1.), case=f"b{i}/phoenix_3", seed=j, steps=2016,
                  initial_sha="a", occupancy_sha="b", action_sha="c", selected=False)
             for i in range(10) for j in (1, 2)]
        b = [dict(r, score=.9) for r in reversed(a)]
        result = compare(a, b)
        self.assertEqual(result["wins"], 20)
        self.assertAlmostEqual(result["without_best"], -.1)
        np.testing.assert_allclose(result["bootstrap95"], [-.1, -.1])
        for k in ("initial_sha", "occupancy_sha", "steps", "case", "seed"):
            with self.assertRaises(ValueError):
                compare(a, [dict(b[0], **{k: 0 if k in ("steps", "seed") else "x"}), *b[1:]])
        with self.assertRaises(ValueError):
            compare(a, b[:-1])
        with self.assertRaises(ValueError):
            compare(a+a, b+b)
