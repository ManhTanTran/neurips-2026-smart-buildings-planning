"""Dữ liệu giả hai phòng cùng AHU. Không khởi tạo simulator."""
import unittest
import numpy as np

if __package__:
    from .policy import Oat, V23c, Forecast
else:
    from policy import Oat, V23c, Forecast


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

class TestOat(unittest.TestCase):
    def test_forecast(self):
        f = Forecast()
        for i in range(40):
            d = f.update(290+i*.1, i == 33)
            for h in (3, 6, 12):
                if i < h:
                    self.assertIsNone(d[f"trend{h}"])
                else:
                    self.assertAlmostEqual(d[f"persist{h}"], -h*.1)
        self.assertEqual(d["trusted"], 1)
        self.assertEqual(d["near6"], 1)
        self.assertAlmostEqual(d["trend6"], 1-.9**6-.6)
        self.assertFalse(f.update(298, True)["trusted"])
        f.update(np.nan, False)
        self.assertIsNone(f.update(290, False)["trend3"])

    def test_parity(self):
        a, b = V23c(meta()), Oat(meta(), arm="H", enabled=False)
        for p in (a, b):
            p._clock = lambda obs: (7., 2)
        for i in range(60):
            obs = np.array([297.6, 297.3, 0, 0, 295.-.07*i])
            x, y = a.get_action(obs), b.get_action(obs)
            for key in x:
                np.testing.assert_array_equal(x[key], y[key])
            self.assertNotIn("guarded_steps", b.stats)
        b.reset()
        self.assertFalse(b.forecast.history)
        self.assertIsNone(b.last_action)

    def test_gate(self):
        p = Oat(meta(), arm="H")
        p.seen = np.array([297., 297.])
        for i in range(40):
            p._targets(np.array([297., 297., 0, 0, 292+.08*i]), p.seen, 7., 2)
        self.assertTrue(p.diag["changed"])
        p._targets(np.array([297., 297., 0, 1, 295.2]), p.seen, 7., 2)
        self.assertFalse(p.diag["eligible"])
