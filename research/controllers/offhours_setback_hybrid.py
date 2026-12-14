"""Setback Hybrid dùng cờ lịch, có guard nhiệt độ eco và khởi động."""

from collections import Counter
from math import isfinite

import numpy as np
from smart_buildings.baselines.hybrid_policy import HybridHVACPolicy
from smart_buildings.baselines.policy_features import ObservationFieldMap

from schedule_precondition_hybrid import band_from_metadata
from zone_pi_offhours import setback_reason


class OffhoursSetbackMixin:
    def __init__(self, building_meta_data, action_spec, *, eco_margin_k=.25, **kwargs):
        if not isfinite(eco_margin_k) or eco_margin_k < 0:
            raise ValueError("Biên setback phải hữu hạn và không âm.")
        self._setback_fields = ObservationFieldMap(building_meta_data)
        self._setback_eco_band = band_from_metadata({
            "comfort_temp_window": building_meta_data.get("eco_temp_window")
        })
        self._setback_margin = eco_margin_k
        super().__init__(building_meta_data, action_spec, **kwargs)
        self._setback_command = {
            key: np.asarray(space.low).copy() for key, space in action_spec.items()
        }
        recirculation = list(self._setback_recirculation_slots())
        self._setback_command["continuous_action"][recirculation] = np.asarray(
            action_spec["continuous_action"].high
        )[recirculation]

    def _setback_recirculation_slots(self):
        return self._recirculation_indices

    def _setback_temperatures(self, obs):
        return [zone.zone_temperature_kelvin for zone in self._zone_extractor.extract(obs).zones]

    def reset(self):
        super().reset()
        self._during_setback = False
        self.setback_reason_counts = Counter()
        self.occupancy_unavailable_steps = 0

    def get_action(self, obs):
        fields = self._setback_fields
        def scalar_or_missing(name):
            index = fields.index(name, required=False)
            if index is None:
                return None
            value = float(obs[index])
            return value if isfinite(value) else None

        now = scalar_or_missing("comfort_mode_now")
        soon = scalar_or_missing("comfort_mode_soon")
        # Diagnostic only: normalized occupancy has no stable inversion at runtime.
        occupancy_missing = scalar_or_missing("num_occupants") is None
        temperatures = []
        if now == soon == 0.0 and self._setback_eco_band is not None:
            temperatures = self._setback_temperatures(obs)
        reason = setback_reason(now, soon, temperatures, self._setback_eco_band, self._setback_margin)
        if reason == "missing_temperature" and self._setback_eco_band is None:
            reason = "missing_eco_band"
        if reason == "setback":
            if not self._during_setback:
                # Reset only the inherited controller state, retaining telemetry.
                super().reset()
            self._during_setback = True
            action = {key: value.copy() for key, value in self._setback_command.items()}
        else:
            self._during_setback = False
            action = super().get_action(obs)
        self.setback_reason_counts[reason] += 1
        self.occupancy_unavailable_steps += int(occupancy_missing)
        return action


class OffhoursSetbackHybridPolicy(OffhoursSetbackMixin, HybridHVACPolicy):
    pass
