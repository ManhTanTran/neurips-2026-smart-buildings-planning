"""Thêm trung điểm SAT vào bộ chọn v6 trong cửa sổ sau preflush."""

import numpy as np


class SatAfterPreflush:
    SAT_MIDPOINT_ENABLED = True
    SAT_POST_OPEN_STEPS = 36

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sat_midpoints = (self.SETPOINTS[:-1] + self.SETPOINTS[1:]) / 2
        extra = np.meshgrid(self.PRESSURES, self.sat_midpoints, self.RECIRCULATIONS, indexing="ij")
        self.sat_extended_grid = tuple(
            np.concatenate((old, new.ravel()))
            for old, new in zip((self.grid_p, self.grid_s, self.grid_r), extra, strict=True)
        )

    def reset(self):
        super().reset()
        self.sat_until = np.zeros(self.na, dtype=int)
        self.sat_window = np.zeros(self.na, dtype=bool)

    def _dispatch(self, group, *args):
        index = self.zone_ahu[group[0]]
        if not self.sat_window[index]:
            return super()._dispatch(group, *args)
        original = self.grid_p, self.grid_s, self.grid_r
        self.grid_p, self.grid_s, self.grid_r = self.sat_extended_grid
        try:
            return super()._dispatch(group, *args)
        finally:
            self.grid_p, self.grid_s, self.grid_r = original

    def get_action(self, obs):
        step = self.k
        self.sat_window = self.SAT_MIDPOINT_ENABLED & (step < self.sat_until)
        action = super().get_action(obs)
        if self.SAT_MIDPOINT_ENABLED and not self.stats.get("guarded_steps", 0):
            for index in issued_preflush(self, action):
                # V6 đã xác nhận lịch bằng đồng hồ công khai và chốt preflush.
                wait_steps = round(self.flush_diagnostic["chờ_giờ"] * 3600 / self.STEP_SECONDS)
                self.sat_until[index] = step + wait_steps + self.SAT_POST_OPEN_STEPS
                self.sat_window[index] = False
        return action


def issued_preflush(policy, action):
    """Xác nhận kế hoạch preflush theo lệnh cuối sau giới hạn và chuẩn hóa."""
    continuous = action["continuous_action"]
    for plan in policy.flush_plans:
        index = plan["ahu"]
        name = policy.ahus[index]
        group = policy.members[index]
        if action["discrete_action"][index] != 1:
            continue
        fields = (
            (policy.sat_slot[index], f"{name}_supply_air_temperature_setpoint", 305., 285., 305.),
            (policy.pressure_slot[index], f"{name}_supply_air_static_pressure_setpoint",
             policy.FLUSH_PRESSURE_PA, 0., 2000.),
            (policy.recirc_slot[index], f"{name}_recirculation_percentage_command", 0., 0., 1.),
            (policy.valve_slot[group], "reheat_valve_percentage_command", 0., 0., 1.),
        )
        if all(np.all(continuous[slot] == np.float32(policy._encode(key, value, low, high)))
               for slot, key, value, low, high in fields):
            yield index
