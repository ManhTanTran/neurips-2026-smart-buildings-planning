"""Kiểm tra điểm giữa, quyền ưu tiên khi hòa và lưới phụ của chốt Phoenix."""

import numpy as np
import pytest

from hvac.policies.v1_modular.dispatch import HbdDispatch
from hvac.policies.v9_fan_pressure.policy import V9Policy


class DispatchProbe(HbdDispatch):
    USE_FAN_PRESSURE_MIDPOINT = True
    PRESSURES = V9Policy.PRESSURES
    SETPOINTS = np.array([285., 295.])
    RECIRCULATIONS = np.array([0.7, 0.5])
    COMFORT_W_PER_K = 100.
    SUPPLY_MAX_K = 305.
    RECIRCULATION_CAP = 0.7
    DAMPER_FLOOR = 0.1
    gain = np.array([1.])
    coupling = np.array([0.])
    last_flow = np.array([1.])

    def __init__(self, grid_cost, midpoint_cost, winner, filtered):
        grid = np.meshgrid(self.PRESSURES, self.SETPOINTS, self.RECIRCULATIONS, indexing="ij")
        self.grid_p, self.grid_s, self.grid_r = (col.ravel() for col in grid)
        if filtered:
            keep = self.grid_p >= 450.
            self.grid_p, self.grid_s, self.grid_r = (col[keep] for col in (self.grid_p, self.grid_s, self.grid_r))
        self.grid_cost = grid_cost
        self.midpoint_cost = midpoint_cost
        self.winner = winner
        self.calls = []

    def _operating_points(self, p, s, r, *inputs):
        self.calls.append(tuple(zip(p, s, r, strict=True)))
        column = np.ones((p.size, 1))
        if p.size == 1:
            return np.array([self.midpoint_cost]), 0.75 * column, column, s[:, None], 12 * column, column
        wins = (p == self.winner) & (s == 295.) & (r == 0.5)
        return np.where(wins, self.grid_cost, self.grid_cost + 1), 0.5 * column, column, s[:, None], column, column


@pytest.mark.parametrize(
    "grid_cost,midpoint_cost,winner,filtered,expected_pa,expected_calls",
    [
        (5., 4., 600., False, 525., 2),
        (5., 5., 600., False, 600., 2),
        (200., 4., 600., False, 0., 1),
        (5., 4., 200., False, 200., 1),
        (5., 4., 600., True, 600., 1),
    ],
)
def test_midpoint_keeps_original_priority(grid_cost, midpoint_cost, winner, filtered, expected_pa, expected_calls):
    policy = DispatchProbe(grid_cost, midpoint_cost, winner, filtered)
    plan = policy._dispatch(np.array([0]), np.array([302.]), np.array([293.]), np.array([300.]),
                            np.zeros(1), np.array([302.]), 303., 330., np.ones(1), True)
    assert plan["pressure"] == expected_pa
    assert len(policy.calls) == expected_calls
    if expected_calls == 2:
        assert policy.calls[1] == ((525., 295., 0.5),)
        assert (plan["setpoint"], plan["recirc"]) == (295., 0.5)
    if expected_pa == 525.:
        assert plan["damper"][0] == 0.75
        assert plan["coil"][0] == 12.
