"""Chỉ dùng quan sát và biên nhận giả."""
import unittest
import numpy as np
import pandas as pd

from .analysis import labels, metrics, paired, aggregate
from .policy import Risk, V23c


def meta(reverse=False):
    zones = ["VAV_1", "VAV_2"]
    actions = {z: dict(supply_air_damper_percentage_command=i, reheat_valve_percentage_command=i+2)
               for i, z in enumerate(zones)}
    if reverse:
        actions = dict(reversed(list(actions.items())))
    return dict(n_continuous_action=8, n_discrete_action=2, morning_start_hour=8,
                observation_field_names=[z + "_zone_air_temperature_sensor" for z in actions] +
                ["ahs_a_outside_air_temperature_sensor", "comfort_mode_now", "num_occupants",
                 "hod_sin_000", "hod_cos_000"], zone_action_indices=actions,
                ahu_zone_assignments={"a": zones}, temp_indices=[4], pressure_indices=[5],
                recirculation_indices=[6], water_indices=[7], comfort_temp_window=[293., 297.])


def obs(minutes, hot=301., outside=308., reverse=False):
    phase = (8 - minutes / 60) * np.pi / 12
    return np.array([*([296., hot] if reverse else [hot, 296.]), outside, minutes <= 0,
                     0., np.sin(phase), np.cos(phase)])


class TestRisk(unittest.TestCase):
    def test_off_and_reset(self):
        ref, arm = V23c(meta()), Risk(meta())
        for m in range(100, -66, -5):
            a, b = ref.get_action(obs(m)), arm.get_action(obs(m))
            for key in a:
                np.testing.assert_array_equal(a[key], b[key])
        self.assertFalse(arm.stats.get("guarded_steps"))
        arm.reset()
        self.assertFalse(arm.history.any() or arm.events or arm.recent or arm.counts)
        self.assertIsNone(arm.last_action)

    def test_missing(self):
        arm = Risk(meta())
        arm.enabled = True
        for t, outside in [(np.nan, np.nan), (296., np.nan)]:
            a = arm.get_action(obs(25, t, outside))
            for key, size, low in [("continuous_action", 8, -1), ("discrete_action", 2, 0)]:
                value = a[key]
                self.assertEqual(value.shape, (size,))
                self.assertTrue(((value >= low) & (value <= 1)).all())
            self.assertFalse(arm.selected.any())
        self.assertFalse(arm.stats.get("guarded_steps"))

    def test_shared_and_order(self):
        ref = V23c(meta())
        ref.get_action(obs(25))
        arms = []
        for reverse in (False, True):
            p = Risk(meta(reverse))
            p.enabled = True
            a = p.get_action(obs(25, reverse=reverse))
            self.assertEqual(p.counts["treated"], 1)
            self.assertEqual(len(p.events), 1)
            self.assertLess(p.debug[2][0], ref.debug[2][0])
            self.assertEqual(p.debug[2][1], ref.debug[2][1])
            self.assertGreaterEqual(p.debug[2][0], 297 - p.MAX_MARGIN)
            self.assertFalse(p.stats.get("guarded_steps"))
            arms.append(a)
        for key in arms[0]:
            np.testing.assert_array_equal(arms[0][key], arms[1][key])

    def test_empty_and_limits(self):
        for m in (180, 15, 0, -120):
            arm = Risk(meta())
            arm.enabled = True
            a = arm.get_action(obs(m))
            b = V23c(meta()).get_action(obs(m))
            self.assertFalse(arm.events)
            for key in a:
                np.testing.assert_array_equal(a[key], b[key])

    def test_maturity(self):
        p = Risk(meta())
        for m in (5, 0, -5, -10, -15, -20):
            p.get_action(obs(m))
            self.assertFalse(p.history.any())
        p.get_action(obs(-25))
        self.assertGreater(p.history[0], 0)

    def test_offline(self):
        x = pd.DataFrame(dict(now=[False]*12+[True]*6, minutes=np.arange(60, -30, -5),
                              date=["d"]*18, people=[0]*18))
        g = np.zeros((18, 2))
        rows = labels(x, g, g, ["a", "b"])
        self.assertEqual(len(rows), 6)
        self.assertIsNone(metrics(rows, "risk", .25)["pr_auc"])
        x.loc[14, "people"] = 1
        g[14, 0] = 2
        rows = labels(x, g, g, ["a", "b"])
        result = metrics(rows, "risk", .25)
        self.assertEqual(result["missed_kmin"], 60)
        self.assertEqual(result["pr_auc"], .5)
        self.assertEqual(result["missed_fraction"], 1)
        x.loc[2, "people"] = 1
        self.assertEqual(len(labels(x, g, g, ["a", "b"])), 8)

    def test_pairs(self):
        a = dict(case="a/b", seed=1, steps=2016, initial_sha="a", occupancy_sha="b",
                 action_sha="c", score=1., selected=True, diagnostics={}, seconds=1., policy_seconds=.2,
                 energy=1., comfort=0., carbon=0., comfort_06_10=0., rest=1., morning=0.)
        for key in ("case", "seed", "steps", "initial_sha", "occupancy_sha"):
            with self.assertRaises(ValueError):
                paired(a, {**a, key: None})
        pair = paired(a, dict(a, score=.9))
        group = aggregate([dict(pair, case=str(i)) for i in range(4)])
        self.assertAlmostEqual(group["pct"], -10.)
        self.assertEqual(group["wins"], 4)
        self.assertAlmostEqual(group["ci95_delta"][0], -.1)


    def test_receipts(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from . import benchmark as b

        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            root = Path(tmp)
            b.t6.write_json(root / "candidates/g01-02.json", dict(base="hvac:v20", params=b.PARAMS))
            rows = []
            for case in b.SCREEN:
                row = dict(case=case, initial_sha="i", occupancy_sha="o", action_sha="a",
                           steps=2016, seed=73001, score=1.)
                rows.append(row)
                for arm in ("base", "g01-02"):
                    name = case.replace("/", "__") + "-73001.json"
                    b.t6.write_json(root / "train" / arm / name, row)
            pairs = [dict(base_score=1., risk_score=.9)] * len(rows)
            self.assertAlmostEqual(b.original_weights(root, rows, pairs)["pct"], -10.)
            rows[0]["action_sha"] = "khác"
            with self.assertRaises(ValueError):
                b.original_weights(root, rows, pairs)

    def test_resume(self):
        import json
        import io
        import os
        from contextlib import redirect_stdout
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from . import benchmark as b

        def mock_run(config, steps, seed, enabled, folder):
            (folder / "trace.csv").write_text("score\n1\n", encoding="utf8")
            return dict(initial_sha="a", occupancy_sha="b", action_sha="c", score=1.,
                        diagnostics={}, seconds=1., policy_seconds=.2, energy=1., carbon=0.,
                        comfort=0., comfort_06_10=0., rest=1., morning=0., detector=[])

        with patch.dict(os.environ, V23C_T6=""), TemporaryDirectory(dir=Path.cwd()) as tmp, patch.object(b, "prepare"), \
                patch.object(b, "rollout", side_effect=mock_run) as mocked, redirect_stdout(io.StringIO()):
            root = Path(tmp)
            out = root / "v23c_risk"
            args = out, root, root, "mã"
            b.run("screen", 2, *args)
            self.assertFalse(json.loads((out / "screen.json").read_text(encoding="utf8"))["complete"])
            b.run("screen", 0, *args)
            b.run("confirm", 0, *args)
            result = json.loads((out / "confirm.json").read_text(encoding="utf8"))
            self.assertEqual(mocked.call_count, 40)
            self.assertEqual(result["comparison"]["n"], 20)
            self.assertEqual(result["outside_screen"]["n"], 16)
            self.assertAlmostEqual(result["t6_v23c_weights"]["score"], 1.)
            next(out.rglob("trace.csv")).write_text("sai", encoding="utf8")
            with self.assertRaises(AssertionError):
                b.run("confirm", 0, *args)


if __name__ == "__main__":
    unittest.main()
