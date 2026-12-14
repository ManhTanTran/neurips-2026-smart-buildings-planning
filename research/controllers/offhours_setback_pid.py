"""Giảm hoạt động ngoài giờ với guard nhiệt độ trên họ PID Water."""

from offhours_setback_hybrid import OffhoursSetbackMixin


def make_pid_offhours_setback(parent, *, eco_margin_k=.25):
    class OffhoursSetbackPID(OffhoursSetbackMixin, parent):
        def __init__(self, meta, spec):
            super().__init__(meta, spec, eco_margin_k=eco_margin_k)
            slots = {
                vav: ix for ctrl in self.ahu_controllers for vav, ix, _ in ctrl["zones"]
            }
            self._setback_pid_slots = tuple(slots.values()) if slots.keys() == self.zone_action_indices.keys() else ()

        def _setback_recirculation_slots(self):
            return self.recirculation_indices

        def _setback_temperatures(self, obs):
            return [float(self._denormalize_zone_temp(obs[ix])) for ix in self._setback_pid_slots]

    return OffhoursSetbackPID
