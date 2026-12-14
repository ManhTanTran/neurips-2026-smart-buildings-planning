"""Chuyển sang comfort band sớm theo cờ lịch của simulator."""

from collections import Counter

from schedule_precondition_hybrid import band_from_metadata, precondition_reason


def make_pid_schedule_precondition(parent):
    class SchedulePreconditionPID(parent):
        def __init__(self, meta, spec):
            self._precondition_band = band_from_metadata(meta)
            indices = {name: i for i, name in enumerate(meta["observation_field_names"])}
            self._precondition_now = indices.get("comfort_mode_now")
            self._precondition_soon = indices.get("comfort_mode_soon")
            super().__init__(meta, spec)

        def reset(self):
            super().reset()
            self.precondition_step_count = 0
            self.precondition_reason_counts = Counter()

        def get_action(self, obs):
            now = None if self._precondition_now is None else float(obs[self._precondition_now])
            soon = None if self._precondition_soon is None else float(obs[self._precondition_soon])
            reason = precondition_reason(now, soon, self._precondition_band)
            if reason != "precondition":
                action = super().get_action(obs)
            else:
                eco_band = self.eco_temp_window
                self.eco_temp_window = self._precondition_band
                try:
                    action = super().get_action(obs)
                finally:
                    self.eco_temp_window = eco_band
                self.precondition_step_count += 1
            self.precondition_reason_counts[reason] += 1
            return action

    return SchedulePreconditionPID
