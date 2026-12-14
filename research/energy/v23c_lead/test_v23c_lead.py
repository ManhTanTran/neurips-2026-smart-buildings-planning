"""Kiểm tra hoàn toàn bằng dữ liệu giả."""
import unittest

import numpy as np

from .metrics import METRICS, compare
from .policy import LeadPolicy, V23c, Recovery


def meta(n=1):
    rooms = [f"VAV_{i}" for i in range(n)]
    fields = [r + "_zone_air_temperature_sensor" for r in rooms]
    return dict(n_continuous_action=3+2*n, n_discrete_action=2,
                observation_field_names=fields + ["outside_air_temperature_sensor", "comfort_mode_now",
                                                  "num_occupants", "hod_sin_000", "hod_cos_000"],
                zone_action_indices={z: dict(supply_air_damper_percentage_command=3+i,
                                             reheat_valve_percentage_command=3+n+i) for i, z in enumerate(rooms)},
                ahu_zone_assignments={"a": rooms}, temp_indices=[0], pressure_indices=[1],
                recirculation_indices=[2], water_indices=[], comfort_temp_window=[293., 297.],
                morning_start_hour=8)


def sample(hour, temp=300., outside=310., now=0):
    return np.array([temp, outside, now, now, np.sin(hour*np.pi/12), np.cos(hour*np.pi/12)])


def trained(mode, rate=1., n=1):
    p = LeadPolicy(meta(n), mode=mode)
    p.recovery.rates.extend([rate]*16)
    p.recovery.delays.extend([1/6]*3)
    return p


class TestLead(unittest.TestCase):
    def test_parity_reset(self):
        p, q = LeadPolicy(meta()), V23c(meta())
        for i in range(96):
            x = sample(4+i/12, 300-i/24, 295, int(i >= 48))
            a, b = p.get_action(x), q.get_action(x)
            for k in a:
                np.testing.assert_array_equal(a[k], b[k])
            self.assertTrue(np.isfinite(a["continuous_action"]).all())
            self.assertTrue((np.abs(a["continuous_action"]) <= 1).all())
            self.assertTrue(np.isin(a["discrete_action"], [0, 1]).all())
            self.assertEqual(a["continuous_action"].shape, (5,))
            self.assertEqual(a["discrete_action"].shape, (2,))
        self.assertNotIn("guarded_steps", p.stats)
        p.reset()
        self.assertFalse(p.commands or p.recovery.rates or p.applied)
        self.assertIsNone(p.last_action)

    def test_no_data(self):
        for p in (LeadPolicy(meta(), mode="both"), trained("both", 0)):
            p._decide(sample(7))
            self.assertEqual(p.log["base_min"], p.log["new_min"])

    def test_slow_after_flush(self):
        p, q = trained("early"), trained("v23c")
        a, b = [agent._decide(sample(7.25, 301., 295.)) for agent in (p, q)]
        self.assertTrue(q.log["flush"] and not p.log["flush"])
        self.assertTrue(p.log["changed"] and p.log["cold_command"])
        self.assertFalse(np.array_equal(a["continuous_action"], b["continuous_action"]))
        self.assertLessEqual(p.log["new_min"], 60 * p.LEAD_MAX_HOURS)

    def test_fast(self):
        for mode in ("early", "both"):
            p = trained(mode, 10)
            p.lead_scale = 3
            p._decide(sample(7))
            self.assertEqual(p.log["changed"], mode == "both")
            self.assertGreaterEqual(p.log["new_min"], 30)

    def test_weekend_and_heat(self):
        p = trained("both", n=2)
        for day, temp in ((5, [300., 302.]), (1, [291., 292.]), (1, [291., 302.])):
            p.seen = np.array(temp)
            p._targets(np.zeros(7), p.seen, 7, day)
            self.assertFalse(p.log["changed"])
            self.assertEqual(p.log["base_min"], p.log["new_min"])

    def test_delay_drift_noise(self):
        r = Recovery()
        for d, on in ((.02, False), (.025, True), (2., True), (.12, True)):
            r.update(np.array([d]), np.array([on]), not on, np.array([.03]), 12)
        self.assertAlmostEqual(r.rates[0], 1.2)
        self.assertEqual(list(r.delays), [4/12])

    def test_pairs(self):
        a = [dict.fromkeys(METRICS, 1.) | dict(case=f"b{i}/x", seed=1, steps=2016,
             initial_sha="a", occupancy_sha="b", selected=False, action_sha="c") for i in range(10)]
        b = [dict(r, score=.9) for r in reversed(a)]
        s = compare(a, b)
        self.assertAlmostEqual(s["pct"], -10)
        self.assertAlmostEqual(s["cluster_ci95"][0], -.1)
        self.assertAlmostEqual(s["without_best"], -.1)
        for k in ("initial_sha", "occupancy_sha", "seed", "case", "steps"):
            with self.assertRaises(ValueError):
                compare(a, [dict(b[0], **{k: None}), *b[1:]])

    def test_checkpoint_and_lock(self):
        from pathlib import Path
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from . import benchmark as bench

        def fake(config, case, seed, steps, mode, folder):
            score = {"v23c": 1., "early": .95, "both": .9}[mode]
            log = folder / "steps.csv"
            log.write_text("dữ liệu giả", encoding="utf8")
            row = dict.fromkeys(METRICS, score) | dict(
                mode=mode, params=bench.PARAMS, case=case, seed=seed, steps=steps,
                initial_sha="a", occupancy_sha="b", action_sha=mode,
                selected=case in bench.SCREEN and seed == 73001, on_time=1., changed=1,
                csv_sha=bench.gen.file_sha(log))
            bench.gen.write_json(folder / "receipt.json", row)
            return row

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, (
            patch.dict("sys.modules", {"smart_buildings": SimpleNamespace(__file__=__file__), __package__ + ".meter": SimpleNamespace()})
        ), patch.object(
            bench, "OUT", Path(tmp)
        ), patch.object(bench, "verify_text"), patch.object(bench, "prepare"), patch.object(
            bench, "episode", side_effect=fake
        ) as calls, patch("builtins.print"):
            bench.run("screen", 2)
            self.assertFalse((bench.OUT / "lock.json").exists())
            bench.run("screen")
            self.assertEqual(calls.call_count, 12)
            self.assertEqual(bench.read(bench.OUT / "lock.json")["mode"], "both")
            bench.run("confirm")
            self.assertEqual(calls.call_count, 44)
            result = bench.read(bench.OUT / "confirm.json")["both"]
            self.assertEqual(result["wins"], 20)
            self.assertEqual(sum(p["selected"] for p in result["pairs"]), 4)
            self.assertAlmostEqual(result["t6"]["pct"], -10)


    def test_log_csv(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from . import benchmark as bench

        def fake(config, steps, seed, factory, record):
            p = factory(meta(), None)
            for i in range(steps):
                a = p.get_action(sample(7.75 + i / 12, 296., 310., int(i >= 3)))
                record(None, p, i, a, None, None)
            trace = {key: np.ones(steps) for key in
                     ("fan_w", "pump_w", "cooling_w", "energy", "carbon", "comfort", "hour", "score")}
            trace["score"] *= -1
            return trace, dict(seconds=5., action_sha="a", initial_sha="b", occupancy_sha="c")

        import sys
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp, patch.object(
            sys.modules[__package__], "meter", SimpleNamespace(run=fake), create=True
        ):
            r = bench.episode(None, "giả", 1, 6, "v23c", Path(tmp))
            self.assertEqual(r["score"], 1)
            self.assertEqual(r["on_time"], 1)
            self.assertEqual(r["first2"], 3)
            self.assertAlmostEqual(r["pre_kwh"], 9/12000)
            self.assertEqual(len((Path(tmp) / "steps.csv").read_text().splitlines()), 7)
