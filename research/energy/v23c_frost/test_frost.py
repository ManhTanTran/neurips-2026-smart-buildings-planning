"""Dữ liệu giả hai phòng cùng AHU. Không khởi tạo simulator."""
import unittest
import numpy as np

if __package__:
    from .policy import Frost, V23c
else:
    from policy import Frost, V23c


def meta():
    return dict(n_continuous_action=9, n_discrete_action=2,
                observation_field_names=["VAV_1_zone_air_temperature_sensor",
                                         "VAV_2_zone_air_temperature_sensor",
                                         "comfort_mode_now", "num_occupants",
                                         "outside_air_temperature_sensor"],
                zone_action_indices={f"VAV_{i+1}": dict(supply_air_damper_percentage_command=i,
                                                        reheat_valve_percentage_command=i+2) for i in range(2)},
                ahu_zone_assignments={"a": ["room_1", "room_2"]}, temp_indices=[4],
                pressure_indices=[5, 6], recirculation_indices=[7], water_indices=[8],
                comfort_temp_window=[294., 298.], morning_start_hour=9, evening_start_hour=18)


class TestFrost(unittest.TestCase):
    def run_step(self, arm, temp, count=0, hour=22, enabled=True):
        p = Frost(meta(), arm=arm, enabled=enabled)
        p._clock = lambda obs: (hour, 2)
        action = p.get_action([temp, 294., 0, count, 265.])
        self.assertNotIn("guarded_steps", p.stats)
        return p, action

    def test_idle_floor(self):
        p, a = self.run_step("floor5", 277.)
        self.assertEqual(p.diag["trigger"], 1)
        self.assertEqual(p.diag["heat"], 1)
        self.assertEqual(p.diag["dispatch_on"], 1)
        self.assertGreater(p.diag["target_c"], 8.)
        self.assertTrue(a["discrete_action"].all())
        self.assertEqual(self.run_step("floor5", 279.)[0].diag["trigger"], 0)
        self.assertEqual(self.run_step("floor8", 279.)[0].diag["trigger"], 1)
        self.assertEqual(self.run_step("floor8", 277., 2)[0].diag["trigger"], 0)
        self.assertEqual(self.run_step("floor8", 277., hour=12)[0].diag["trigger"], 0)

    def test_parity(self):
        for arm, enabled in (("floor8", False), ("v23c", True)):
            p = Frost(meta(), arm=arm, enabled=enabled)
            ref = V23c(meta())
            for hour in [22, 3, 7, 9, 17, 19]*4:
                ref._clock = p._clock = lambda obs: (hour, 2)
                obs = [277., 295., int(9 <= hour < 18), 0, 265.]
                x, y = ref.get_action(obs), p.get_action(obs)
                for k in x:
                    np.testing.assert_array_equal(x[k], y[k])
                self.assertNotIn("guarded_steps", p.stats)
            p.reset()
            self.assertFalse(p.diag or p.applied)

    def test_periods(self):
        if __package__:
            from .metrics import summarize, COUNTS
        else:
            from metrics import summarize, COUNTS
        rows = [dict(time=d, hour=h, C_a=-1, C_b=5, gas_w=1200, fan_w=600,
                     pump_w=0, cooling_w=0, score=1, energy=.5, carbon=.25,
                     comfort=.25, **dict.fromkeys(COUNTS, 0))
                for d, h in [("2026-01-01", 20), ("2026-01-02", 7)]]
        a, b = summarize(rows, 19)
        self.assertEqual(a["kh_5"], 1)
        self.assertEqual(a["zh_5"], 1/6)
        self.assertEqual(a["gas_kwh"], .2)
        self.assertEqual([r["n"] for r in b if r["window"] == "combined"], [2])
