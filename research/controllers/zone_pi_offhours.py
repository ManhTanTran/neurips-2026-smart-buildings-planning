"""Biến thể PI giảm hoạt động khi simulator báo ngoài giờ comfort."""

import math

import numpy as np

from reference_zone_pi import ReferenceZonePIPolicy


def setback_reason(now, soon, temperatures, eco_band, margin):
    if now not in (0.0, 1.0) or soon not in (0.0, 1.0):
        return "missing_schedule"
    if now == 1.0:
        return "comfort"
    if soon == 1.0:
        return "comfort_soon"
    if not temperatures or any(not math.isfinite(t) for t in temperatures):
        return "missing_temperature"
    low, high = eco_band
    if any(t < low - margin or t > high + margin for t in temperatures):
        return "eco_guard"
    return "setback"


class ZonePIOffhoursPolicy(ReferenceZonePIPolicy):
    def __init__(self, building_meta_data, action_spec, *, config=None, eco_margin_k=0.25):
        if not math.isfinite(eco_margin_k) or eco_margin_k < 0:
            raise ValueError("Biên nhiệt độ ngoài giờ phải hữu hạn và không âm.")
        super().__init__(building_meta_data, action_spec, config=config)
        by_name = {name: i for i, name in enumerate(self.field_names)}
        self._comfort_now = by_name.get("comfort_mode_now")
        self._comfort_soon = by_name.get("comfort_mode_soon")
        self._zone_temps = [
            ix for ctrl in self.ahu_controllers for ix in ctrl["zone_obs_indices"]
        ]
        self._known_zone_count = len(self.zone_action_indices)
        self._eco_margin = eco_margin_k
        self._off_action = {
            key: np.asarray(space.low, dtype=space.dtype).copy()
            for key, space in action_spec.items()
        }
        self._off_action["continuous_action"][self.recirculation_indices] = action_spec[
            "continuous_action"
        ].high[self.recirculation_indices]

    @property
    def name(self):
        return "zone_pi_offhours"

    def reset(self):
        super().reset()
        self.last_rule = "reset"

    def get_action(self, obs):
        now = None if self._comfort_now is None else float(obs[self._comfort_now])
        soon = None if self._comfort_soon is None else float(obs[self._comfort_soon])
        temperatures = [
            float(self._denormalize_zone_temp(obs[ix])) for ix in self._zone_temps
        ] if len(self._zone_temps) == self._known_zone_count else []
        reason = setback_reason(now, soon, temperatures, self.eco_temp_window, self._eco_margin)
        if reason == "setback":
            if self.last_rule != "setback":
                self.reset()
            self.last_rule = reason
            return {key: value.copy() for key, value in self._off_action.items()}
        self.last_rule = reason
        return super().get_action(obs)
