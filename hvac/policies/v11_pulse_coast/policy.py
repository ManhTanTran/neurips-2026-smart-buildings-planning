"""Xung sưởi và cho nhiệt độ trôi riêng theo từng AHU."""

import numpy as np


class PulseCoast:
    PULSE_ENABLED = True
    PULSE_HEAT_K = (0.30, 0.65, 1.0)
    PULSE_DT_TRIGGER = 12.0
    PULSE_MIN_OCC = 5.0
    PULSE_RESERVE_K = 0.10
    PULSE_MAX_COAST = 9
    PULSE_MIN_COAST = 4

    def reset(self):
        super().reset()
        self.pulse_remaining = {}
        self.pulse_phase = {}
        self.pulse_allowed = False
        self.pulse_steps_to_end = 0

    def _targets(self, obs, estimate, hour, day):
        targets = super()._targets(obs, estimate, hour, day)
        self.pulse_phase.clear()
        count = float(obs[self.count_col]) if self.count_col is not None else np.nan
        if 0 < count < 1:
            count *= 125
        self.pulse_allowed = (
            self.PULSE_ENABLED and targets[2] and targets[3]
            and np.isfinite(count) and count >= self.PULSE_MIN_OCC
            and hour < 17.5
        )
        self.pulse_steps_to_end = round((17.5 - hour) * 12)
        if not self.pulse_allowed:
            self.pulse_remaining.clear()
        return targets

    def _pulse_prediction(self, temp, gain, coupling, load, mass, plan=None):
        source = load + coupling * mass
        if plan is None:
            return (temp + gain * source) / (1 + gain * coupling)
        air = plan["conductance"]
        return (temp + gain * (source + plan["coil"] + air * plan["supply"])) / (
            1 + gain * (coupling + air)
        )

    def _pulse_cost(self, plan, temp, outside, group):
        flow = self.last_flow[group]
        back = float(np.dot(flow, temp) / max(flow.sum(), 1e-9))
        recirc = plan["recirc"]
        air = plan["conductance"]
        fan = air.sum() / self.AIR_WK * plan["pressure"] * (2 - recirc) / self.FAN_EFFICIENCY
        mixed = back * recirc + outside * (1 - recirc)
        cooling = np.dot(air, np.maximum(mixed - plan["supply"], 0)) / self.COOLING_COP
        return float(plan["coil"].sum() + self.ELECTRIC_WEIGHT * (fan + cooling))

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        dispatch = super()._dispatch
        plan = dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        if not self.pulse_allowed or not engaged:
            return plan
        ahu = int(self.zone_ahu[group[0]])
        gain, coupling = self.gain[group], self.coupling[group]
        margin = self.BASE_MARGIN + self.PULSE_RESERVE_K
        low_bound = np.maximum(low, self.comfort[0] + margin)
        high_bound = np.minimum(high, self.comfort[1] - margin)
        floating = self._pulse_prediction(temp, gain, coupling, load, mass)
        remaining = self.pulse_remaining.pop(ahu, 0)
        if remaining:
            safe = ((temp > low_bound) & (temp < high_bound)
                    & (floating > low_bound) & (floating < high_bound))
            if np.all(safe):
                self.pulse_remaining[ahu] = remaining - 1
                self.pulse_phase[ahu] = "trôi"
                if not plan["run"]:
                    return plan
                return {"run": 0, "pressure": 0.0, "setpoint": 305.0,
                        "recirc": self.RECIRCULATION_CAP, "miss": 0.0,
                        "damper": np.full(group.size, self.DAMPER_FLOOR),
                        "conductance": np.zeros(group.size),
                        "supply": np.full(group.size, outside), "coil": np.zeros(group.size)}
            return plan

        coast_limit = min(self.PULSE_MAX_COAST, self.pulse_steps_to_end - 1)
        if (coast_limit < self.PULSE_MIN_COAST
                or not plan["run"] or plan["pressure"] >= self.PRESSURES[-1]
                or outside >= float(np.mean(self.comfort)) - self.PULSE_DT_TRIGGER
                or not np.any(plan["coil"] > 0)):
            return plan

        # Dự báo phòng nào sẽ chạm mép dưới trong khoảng trôi tối thiểu.
        drift = temp
        for _ in range(1 + self.PULSE_MIN_COAST):
            drift = self._pulse_prediction(drift, gain, coupling, load, mass)
        heating = drift < low_bound
        best_cost = self._pulse_cost(plan, temp, outside, group)
        best, best_steps = plan, 0
        for depth in self.PULSE_HEAT_K:
            target = np.where(heating, np.maximum(low, low_bound + depth), low)
            if np.any(target >= high_bound):
                continue
            pulse = dispatch(group, temp, target, high, load, mass, outside, water, max_flow, engaged)
            if not pulse["run"] or pulse["pressure"] >= self.PRESSURES[-1]:
                continue
            future = self._pulse_prediction(temp, gain, coupling, load, mass, pulse)
            thermal_mass = mass.copy()
            steps = 0
            for _ in range(coast_limit):
                thermal_mass += self.MASS_RATE * (future - thermal_mass)
                future = self._pulse_prediction(future, gain, coupling, load, thermal_mass)
                if not np.all((future > low_bound) & (future < high_bound)):
                    break
                steps += 1
            unit_cost = self._pulse_cost(pulse, temp, outside, group) / (1 + steps)
            if steps >= self.PULSE_MIN_COAST and unit_cost < best_cost:
                best, best_steps, best_cost = pulse, steps, unit_cost
        if best_steps:
            self.pulse_remaining[ahu] = best_steps
            self.pulse_phase[ahu] = "xung"
        return best
