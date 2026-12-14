"""Dữ liệu giả hai phòng cùng AHU. Không khởi tạo simulator."""
import unittest
import numpy as np

if __package__:
    from .policy import Heating, V23c
else:
    from policy import Heating, V23c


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



class TestHeating(unittest.TestCase):
    def test_actions(self):
        ref = V23c(meta())
        for arm, enabled in (("G1", False), ("G2", True)):
            p = Heating(meta(), arm=arm, enabled=enabled)
            ref.reset()
            for i in range(48):
                obs = np.array([293., 300., float(i < 24), float(i < 24), 270.])
                a, b = ref.get_action(obs), p.get_action(obs)
                for key in a:
                    np.testing.assert_array_equal(a[key], b[key])
            p.reset()
            self.assertIsNone(p.last_action)
            self.assertFalse(any(p.history))

    def test_early_and_fallback(self):
        obs = np.array([289., 292., 0., 0., 270.])
        for arm, enabled, change in (("G1", True, 1), ("G2", False, 0), ("v23c", True, 0)):
            p = Heating(meta(), arm=arm, enabled=enabled)
            p._clock = lambda _: (8.2, 1)
            p.get_action(obs)
            self.assertFalse(p.diag["changed"])
            p.reset()
            p.history[0] = [2., 2.]
            action = p.get_action(obs)
            self.assertEqual(p.diag["changed"], change)
            self.assertEqual(action["discrete_action"][-1], change)
            self.assertLessEqual(p.diag["lead_h"] - p.diag["base_h"], p.cap + 1e-9)
            np.testing.assert_allclose(p.debug[2], 298 + p.SETBACK_WARM)

    def test_delay(self):
        p = Heating(meta(), arm="G1")
        p.new_valid = np.ones(2, bool)
        p._observe(np.full(2, 290.))
        heat = (np.ones(2), np.full(2, 288.), np.full(2, 1000.), False, p.mass)
        off = (heat[0], heat[1], np.zeros(2), False, p.mass)
        for i, cmd in enumerate([off, heat, heat, heat, heat]):
            p.applied = [cmd, off]
            p._observe(np.full(2, 290.1 + .1*i))
        np.testing.assert_allclose(p.history, 1.2)
        self.assertEqual(len(p.history[0]), 2)
        p.applied = [off, heat]
        p._observe(np.full(2, 291.))
        self.assertTrue(np.isnan(p.prev_delta).all())
