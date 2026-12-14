"""Dữ liệu giả hai phòng cùng AHU. Không khởi tạo simulator."""
import unittest
import numpy as np

if __package__:
    from .policy import Margin, V23c
else:
    from policy import Margin, V23c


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


class TestMargin(unittest.TestCase):
    def setUp(self):
        self.obs = np.array([293., 300., 1., 2., 304.])

    def call(self, p, hour=10, day=1):
        p.seen = self.obs[:2].copy()
        return p._targets(self.obs, p.seen, hour, day)[:2]

    def test_parity_mixed_reset(self):
        a = V23c(meta())
        b = Margin(meta(), arm="D2", enabled=False)
        c = Margin(meta(), arm="D2")
        for i in range(48):
            self.obs[2:4] = (1, 2) if i < 25 else (0, 0)
            expected = a.get_action(self.obs)
            for p in (b, c):
                actual = p.get_action(self.obs)
                for k in expected:
                    np.testing.assert_array_equal(actual[k], expected[k])
            self.assertNotIn("guarded_steps", a.stats)
        b.reset()
        self.assertIsNone(b.last_action)
        self.assertFalse(b.events.any() or b.offset.any() or b.duration.any())

    def test_schedule_slew_noise(self):
        p = Margin(meta(), arm="D1")
        p.noise[:] = [.03, 1.]
        low, high = self.call(p, 12.9)
        ref = V23c(meta())
        ref.noise[:] = p.noise
        l0, h0 = self.call(ref, 12.9)
        np.testing.assert_array_equal(low, l0)
        self.assertAlmostEqual(h0[0] - high[0], .01)
        self.assertEqual(high[1], h0[1])
        self.assertEqual(p.diag["limited"], 1)
        for hour in [12.99, 13., 13.1, 13.2, 13.3, 13.4]:
            old = high
            low, high = self.call(p, hour)
            self.assertLessEqual(abs(high-old).max(), .01000001)
            self.assertTrue(np.all(high > low))
        self.assertGreater(high[0], h0[0])

    def test_released_empty_holiday_lead(self):
        p = Margin(meta(), arm="D1")
        p.leaving = True
        p.released[0] = True
        self.assertEqual(self.call(p)[1][0], 298 + p.OCC_RELEASE_WARM)
        p.released[:] = False
        p.day_off = True
        self.call(p)
        self.assertFalse(p.offset.any())
        p.day_off = False
        self.call(p, day=6)
        self.assertFalse(p.offset.any())
        for flag, hour in [(1, 12), (1, 9), (0, 8.8), (0, 7)]:
            self.obs[2:4] = flag, 0
            np.testing.assert_array_equal(self.call(p, hour), self.call(V23c(meta()), hour))

    def test_recovery(self):
        p = Margin(meta(), arm="D2")
        for event in range(2):
            for step in range(6):
                self.obs[:2] = [298.1 if not step else 297., 299.]
                self.call(p)
                self.assertEqual(p.events[1], event)
                self.assertEqual(p.offset[1], 0.)
            self.obs[:2] = 297.
            self.call(p)
        np.testing.assert_array_equal(p.minutes, [5., 30.])
        self.assertLess(p.offset[0], 0)
        self.assertGreater(p.offset[1], 0)
        p.reset()
        self.assertFalse(p.events.any())
        self.obs[:2] = 300
        self.call(p)
        self.obs[3] = 0
        self.call(p)
        self.obs[:2], self.obs[3] = 297, 2
        self.call(p)
        self.assertFalse(p.events.any())

    def test_mixed_active(self):
        p = Margin(meta(), arm="D1")
        p.get_action(self.obs)
        self.assertEqual(p.diag["changed"], 2)
        for _ in range(15):
            p.get_action(self.obs)
            self.assertTrue((p.debug[1] < p.debug[2]).all())
        self.assertEqual(p.diag["active"], 2)


if __name__ == "__main__":
    unittest.main()
