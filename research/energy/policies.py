"""Các nhánh E2–E5. Mỗi policy chỉ dùng quan sát và metadata của lượt hiện tại."""

import math

import numpy as np

from .external.heat_balance_dispatch import HeatBalanceDispatchPolicy
from research.occupancy.base_policy import ColdTankPolicy
from research.occupancy.occupancy_policy import GuardedOccupancyPolicy
from research.occupancy.recovery_policy import GuardedRecoveryPolicy


def morning_steps(obs, hour, day, start, soon_index):
    if not np.isfinite(hour) or day is None or day > 4:
        return 0
    ahead = round((start - hour) * 12)
    if not 1 <= ahead <= 36 or (ahead <= 12 and soon_index is not None and not obs[soon_index] > .5):
        return 0
    return ahead


def latest_targets(temperature, low, high, steps, free, heated, cooled):
    """So dự báo đến giờ làm khi để trôi thêm hai bước và khi chạy từ bây giờ."""
    heat_path = cool_path = temperature.copy()
    for offset in range(steps):
        heat_free, cool_free = free(heat_path), free(cool_path)
        if offset < 2:
            heat_path, cool_path = heat_free, cool_free
        else:
            heat_path = np.maximum(heat_free, np.minimum(heated(heat_path), low))
            cool_path = np.minimum(cool_free, np.maximum(cooled(cool_path), high))
    room_heats = heat_path < low - .02
    room_cools = cool_path > high + .02
    return (np.minimum(heated(temperature), low), np.maximum(cooled(temperature), high),
            room_heats, room_cools)


def live_max_flow(obs, indices):
    flow = np.full(len(indices), 2.0)
    valid = indices >= 0
    sample = obs[indices[valid]]
    flow[valid] = np.where(np.isfinite(sample) & (sample > .01) & (sample < 100.), sample, 2.0)
    return flow


def offer_next_band(low, high, plan):
    target_low, target_high, heating, cooling = plan
    low = np.where(heating, np.maximum(low, target_low), low)
    high = np.where(cooling, np.minimum(high, target_high), high)
    return np.minimum(low, high - .05), high


def cold_day(policy, obs):
    sin = policy.field_index.get("dow_sin_000")
    cos = policy.field_index.get("dow_cos_000")
    if sin is None or cos is None or not np.isfinite(obs[[sin, cos]]).all():
        return None
    return round(math.atan2(obs[sin], obs[cos]) * 7 / (2 * math.pi)) % 7


def cold_outside(policy, obs):
    value = [policy._temperature(obs, i, "outside_air_temperature_sensor", 290.) for i in policy.outside_obs]
    return np.asarray(value)[policy.zone_ahu]


def cold_standby(policy):
    return (np.full(policy.n_zones, policy.parameters["standby_minimum"]),
            np.full(policy.n_zones, policy.parameters["standby_maximum"]))


class ColdLatestStart:
    def _band(self, obs, temperature):
        low, high, now = super()._band(obs, temperature)
        steps = morning_steps(obs, self._hour(obs), cold_day(self, obs), self.start_hour, self.comfort_soon_index)
        if now or not steps or not np.isfinite(temperature).all():
            return low, high, now
        outside = cold_outside(self, obs)
        water = self._temperature(obs, self.water_sensor, "supply_water_temperature_sensor", 310.)
        flow = live_max_flow(obs, self.zone_flow_obs) * self.AIR_CAPACITY
        gain = np.maximum(self.theta[:, 5] / 1000., 0.)
        hot_supply = .7 * self._group_temperature(temperature) + .3 * outside
        coil = np.minimum(self.WATER_VALVE_CAPACITY * math.sqrt(20.) * np.maximum(water - hot_supply, 0.),
                          flow * np.maximum(self.MAX_DISCHARGE_K - hot_supply, 0.))
        cool_supply = np.minimum(285., outside)

        def free(value):
            return value + self._free_drift(value, outside, False)

        def heat(value):
            return (free(value) + gain * (flow * hot_supply + coil)) / (1. + gain * flow)

        def cool(value):
            return (free(value) + gain * flow * cool_supply) / (1. + gain * flow)

        margin = self.parameters["comfort_margin"]
        plan = latest_targets(temperature, self.comfort_band[0] + margin, self.comfort_band[1] - margin,
                              steps, free, heat, cool)
        if not all(np.isfinite(value).all() for value in plan[:2]):
            return low, high, now
        low, high = offer_next_band(*cold_standby(self), plan)
        self.energy_latest_steps = getattr(self, "energy_latest_steps", 0) + int(np.any(plan[2] | plan[3]))
        return low, high, now


class HbdLatestStart:
    def _targets(self, obs, estimate, hour, day):
        steps = morning_steps(obs, hour, day, self.day_start, self.col.get("comfort_mode_soon"))
        if not steps or (self.now_col is not None and obs[self.now_col] > .5):
            return super()._targets(obs, estimate, hour, day)
        outside = np.array([self._kelvin(obs[i], "outside_air_temperature_sensor", 290.) if i is not None else 290.
                            for i in self.outside_col])[self.zone_ahu]
        water = self._kelvin(obs[self.water_col], "supply_water_temperature_sensor", 310.) if self.water_col is not None else 310.
        flow = self.AIR_WK * live_max_flow(obs, self.flow_col)
        returned = np.zeros(self.nz)
        for group in self.members:
            if group.size:
                returned[group] = np.average(estimate[group], weights=self.last_flow[group])
        hot_supply = .7 * returned + .3 * outside
        coil = np.minimum(self.COIL_WK * math.sqrt(20.) * np.maximum(water - hot_supply, 0.),
                          flow * np.maximum(self.DISCHARGE_LIMIT - hot_supply, 0.))
        zeros = np.zeros(self.nz)
        load = self._mode_load(False)

        def free(value):
            return self._step_model(value, (zeros, outside, zeros, False, self.mass), load)

        def heat(value):
            return self._step_model(value, (flow, hot_supply, coil, False, self.mass), load)

        def cool(value):
            return self._step_model(value, (flow, np.minimum(285., outside), zeros, False, self.mass), load)

        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise, self.BASE_MARGIN, self.MAX_MARGIN)
        plan = latest_targets(estimate, self.comfort[0] + margin, self.comfort[1] - margin,
                              steps, free, heat, cool)
        if not all(np.isfinite(value).all() for value in plan[:2]):
            return super()._targets(obs, estimate, hour, day)
        low, high = offer_next_band(np.full(self.nz, self.comfort[0] - self.SETBACK_COLD),
                                    np.full(self.nz, self.comfort[1] + self.SETBACK_WARM), plan)
        engaged = bool(np.any(plan[2] | plan[3]))
        self.energy_latest_steps = getattr(self, "energy_latest_steps", 0) + int(engaged)
        return low, high, False, engaged


def night_window(policy, hour, comfort, steps, temperature, hi):
    """Ước lượng nhu cầu sáng từ nhiệt độ hiện tại và buổi làm gần nhất trong lượt."""
    warm = getattr(policy, "energy_day_peak", -np.inf)
    if comfort and 9. <= hour < 17.:
        policy.energy_day_peak = max(warm, float(np.median(temperature))) if hour > 9.01 else float(np.median(temperature))
    return 0 < steps <= 36 and not comfort and (warm >= hi - .30 or float(np.max(temperature)) >= hi - .25)


def outdoor_plan(temperature, outside, max_flow, comfort, air_wk, heat_name, weights=None):
    low, high = comfort
    returned = float(np.average(temperature, weights=weights if weights is not None and weights.sum() > 0. else None))
    if outside > min(returned - 3., 303.) or np.any(temperature < low + .35) or returned < high - .9:
        return None
    damper = np.where(temperature >= high - .6, .40, .10)
    conductance = air_wk * max_flow * np.sqrt(200. / 2000.) * damper
    return {"run": 1, "pressure": 200., "recirc": 0., "setpoint": 305., "damper": damper,
            "conductance": conductance, "supply": np.full_like(temperature, outside),
            heat_name: np.zeros_like(temperature), "miss": 0.}


class ColdNightFlush:
    def _band(self, obs, temperature):
        low, high, now = super()._band(obs, temperature)
        hour = self._hour(obs)
        steps = morning_steps(obs, hour, cold_day(self, obs), self.start_hour, self.comfort_soon_index)
        self.energy_flush = night_window(self, hour, now, steps, temperature, self.comfort_band[1])
        return low, high, now

    def _choose_ahu(self, group, temperature, free, low, high, max_flow, outside, water):
        if self.energy_flush:
            weights = self.history[-1]["conductance"][group] if self.history else None
            plan = outdoor_plan(temperature[group], outside, max_flow[group], self.comfort_band,
                                self.AIR_CAPACITY, "reheat", weights)
            if plan is not None:
                self.energy_flush_ahu_steps = getattr(self, "energy_flush_ahu_steps", 0) + 1
                return plan
        return super()._choose_ahu(group, temperature, free, low, high, max_flow, outside, water)


class HbdNightFlush:
    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        steps = morning_steps(obs, hour, day, self.day_start, self.col.get("comfort_mode_soon"))
        self.energy_flush = night_window(self, hour, now, steps, estimate, self.comfort[1])
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if self.energy_flush:
            plan = outdoor_plan(temp, outside, max_flow, self.comfort, self.AIR_WK, "coil", self.last_flow[group])
            if plan is not None:
                self.energy_flush_ahu_steps = getattr(self, "energy_flush_ahu_steps", 0) + 1
                return plan
        return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)


def log_residual(policy, residual):
    mean = getattr(policy, "energy_error_mean", np.zeros_like(residual))
    variance = getattr(policy, "energy_error_var", np.full_like(residual, .03 ** 2))
    delta = np.clip(residual, -2., 2.) - mean
    policy.energy_error_mean = mean + .05 * delta
    policy.energy_error_var = .95 * (variance + .05 * delta ** 2)


def adaptive_margin(policy, rooms):
    std = np.sqrt(getattr(policy, "energy_error_var", np.full(rooms, .03 ** 2)))
    return np.clip(.06 + 2.5 * std, .06, .50)


class ColdAdaptiveMargin:
    def _learn(self, observed):
        if self.previous_observed is not None and len(self.history) >= 2:
            last = self.history[-2]
            previous = self.previous_observed
            drift = self._free_drift(previous, last["outside"], last["mode"])
            gain = self.theta[:, 5] / 1000.
            predicted = (previous + drift + gain * (last["conductance"] * last["supply"] + last["reheat"])) / (
                1. + gain * last["conductance"])
            if np.isfinite(predicted).all() and np.isfinite(observed).all():
                log_residual(self, observed - predicted)
        return super()._learn(observed)

    def _band(self, obs, temperature):
        previous_empty = self.empty_day_relaxed_steps
        low, high, now = super()._band(obs, temperature)
        if not now or self.empty_day_relaxed_steps != previous_empty:
            return low, high, now
        margin = adaptive_margin(self, self.n_zones)
        protected = ~getattr(self, "relaxed", np.zeros(self.n_zones, dtype=bool))
        heat = np.full(self.n_zones, self.comfort_band[0])
        cool = np.full(self.n_zones, self.comfort_band[1])
        valid = (self.zone_low_obs >= 0) & (self.zone_high_obs >= 0)
        sensor_low, sensor_high = obs[self.zone_low_obs[valid]], obs[self.zone_high_obs[valid]]
        good = (sensor_low > 150.) & (sensor_high < 450.) & (sensor_high > sensor_low)
        active = np.flatnonzero(valid)[good]
        heat[active] = np.maximum(heat[active], sensor_low[good])
        cool[active] = np.minimum(cool[active], sensor_high[good])
        requested_low = heat + margin
        requested_high = cool - margin * (.5 if self._hour(obs) >= 9. else 1.)
        usable = protected & (requested_low + .05 < requested_high)
        self.energy_margin_steps = getattr(self, "energy_margin_steps", 0) + int(usable.any())
        return np.where(usable, requested_low, low), np.where(usable, requested_high, high), now


class HbdAdaptiveMargin:
    def _observe(self, reading):
        super()._observe(reading)
        if self.innovation is not None and np.isfinite(self.innovation).all():
            log_residual(self, self.innovation)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        if not (now and engaged):
            return low, high, now, engaged
        margin = adaptive_margin(self, self.nz)
        protected = (low >= self.comfort[0]) & (high <= self.comfort[1])
        self.energy_margin_steps = getattr(self, "energy_margin_steps", 0) + int(protected.any())
        return (np.where(protected, self.comfort[0] + margin, low),
                np.where(protected, self.comfort[1] - margin * (.5 if hour >= 9. else 1.), high), now, engaged)


class HbdP6:
    P6_MODELS = None

    def __init__(self, meta, spec):
        super().__init__(meta, spec)

        class DetectorPolicy(GuardedOccupancyPolicy):
            MODELS = self.P6_MODELS

        self.p6 = DetectorPolicy(meta, spec)
        self.p6_order = np.array([self.p6.zone_ids.index(zone) for zone in self.zones])

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self.p6.probability = None
        if self.p6.disabled_reason is None:
            self.p6.update_relaxation(obs)
        if not (now and engaged and self.p6.probability is not None):
            return low, high, now, engaged
        probability = self.p6.probability[self.p6_order]
        benefit = self.p6.FULL_BENEFIT / self.nz / self.p6.FULL_SETBACK_K
        penalty = .12 / self.p6.previous_total
        select = (probability * benefit > (1. - probability) * penalty) & (estimate > self.p6.MIN_ROOM_K)
        select &= (low >= self.comfort[0]) & (high <= self.comfort[1])
        self.energy_p6_room_steps = getattr(self, "energy_p6_room_steps", 0) + int(select.sum())
        return np.where(select, np.maximum(low - 1.5, self.p6.MIN_ROOM_K), low), np.where(select, high + 1.5, high), now, engaged


class HbdCoolingPressure:
    """Tăng công suất gió khi một phòng nóng vẫn bão hòa van ở nhiệt độ cấp thấp nhất."""

    COOL_PRESSURE_EXCESS_K = .25
    COOL_PRESSURE_FACTOR = 2.0
    COOL_PRESSURE_MIN_STEPS = 1

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        present = self.count_col is None or (np.isfinite(obs[self.count_col]) and obs[self.count_col] > 0.)
        self.cooling_pressure_enabled = now and engaged and present
        threshold = self.comfort[1] + self.COOL_PRESSURE_EXCESS_K
        hot = self.cooling_pressure_enabled & (high <= self.comfort[1]) & (estimate > threshold) & (self.seen > threshold)
        self.cooling_pressure_streak = np.where(hot, getattr(self, "cooling_pressure_streak", 0) + 1, 0)
        return low, high, now, engaged

    def _pressure_trigger(self, group, plan, outside):
        return (self.cooling_pressure_streak[group] >= self.COOL_PRESSURE_MIN_STEPS) & (plan["damper"] >= .995)

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        plan = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        trigger = self._pressure_trigger(group, plan, outside)
        if not self.cooling_pressure_enabled or not plan["run"] or plan["setpoint"] > self.SETPOINTS[0]:
            return plan
        if not trigger.any() or plan["pressure"] >= self.PRESSURES[-1]:
            return plan
        floor = min(self.PRESSURES[-1], plan["pressure"] * self.COOL_PRESSURE_FACTOR)
        keep = self.grid_p >= floor
        original = self.grid_p, self.grid_s, self.grid_r
        self.grid_p, self.grid_s, self.grid_r = (column[keep] for column in original)
        try:
            stronger = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        finally:
            self.grid_p, self.grid_s, self.grid_r = original
        if not stronger["run"]:
            return plan
        cooling = lambda choice: choice["conductance"] * np.maximum(temp - choice["supply"], 0.) - choice["coil"]
        if np.any(cooling(stronger)[trigger] <= cooling(plan)[trigger]):
            return plan
        self.energy_cooling_guard_steps = getattr(self, "energy_cooling_guard_steps", 0) + 1
        return stronger


class HbdPersistentCoolingPressure(HbdCoolingPressure):
    COOL_PRESSURE_EXCESS_K = .75
    COOL_PRESSURE_MIN_STEPS = 3


class HbdSustainedCoolingPressure(HbdCoolingPressure):
    COOL_PRESSURE_EXCESS_K = 1.0
    COOL_PRESSURE_MIN_STEPS = 6

    def _pressure_trigger(self, group, plan, outside):
        if not hasattr(self, "cooling_pressure_saturation"):
            self.cooling_pressure_saturation = np.zeros(self.nz, dtype=np.int32)
        limited = (plan["run"] and plan["setpoint"] <= self.SETPOINTS[0]) & (plan["damper"] >= .995)
        hot_and_limited = limited & (self.cooling_pressure_streak[group] > 0)
        streak = self.cooling_pressure_saturation[group]
        streak = np.where(hot_and_limited, streak + 1, 0)
        self.cooling_pressure_saturation[group] = streak
        return streak >= self.COOL_PRESSURE_MIN_STEPS


class HbdHotWeatherCoolingPressure(HbdSustainedCoolingPressure):
    COOL_OUTSIDE_EXCESS_K = 2.0

    def _pressure_trigger(self, group, plan, outside):
        if outside < self.comfort[1] + self.COOL_OUTSIDE_EXCESS_K:
            if hasattr(self, "cooling_pressure_saturation"):
                self.cooling_pressure_saturation[group] = 0
            return np.zeros(group.size, dtype=bool)
        return super()._pressure_trigger(group, plan, outside)


MIXINS = {"cold": {"e2": ColdLatestStart, "e3": ColdNightFlush, "e4": ColdAdaptiveMargin},
          "hbd": {"e2": HbdLatestStart, "e3": HbdNightFlush, "e4": HbdAdaptiveMargin,
                  "coolguard": HbdCoolingPressure, "stableguard": HbdPersistentCoolingPressure,
                  "sustainedguard": HbdSustainedCoolingPressure, "hotguard": HbdHotWeatherCoolingPressure}}


def build_policy(arm):
    base, *features = arm.split("-")
    attributes = {}
    if "hbdnoocc" in features:
        attributes["OCC_ENABLED"] = False
        features.remove("hbdnoocc")
    p6 = "p6" in features
    if p6:
        from joblib import load
        from research.occupancy.benchmark_recovery import MODEL

        attributes["MODELS" if base == "cold" else "P6_MODELS"] = load(MODEL)
        features.remove("p6")
    mixins = tuple(MIXINS[base][feature] for feature in sorted(features, reverse=True))
    if base == "cold":
        parent = GuardedRecoveryPolicy if p6 else ColdTankPolicy
    else:
        parent = HeatBalanceDispatchPolicy
        if p6:
            mixins = (*mixins, HbdP6)

    def diagnostics(self):
        extra = {name: getattr(self, name, 0) for name in
                 ("energy_latest_steps", "energy_flush_ahu_steps", "energy_margin_steps", "energy_p6_room_steps",
                  "energy_cooling_guard_steps")}
        if p6 and base == "cold":
            extra.update(energy_p6_room_steps=self.chosen_steps, energy_p6_disabled=self.disabled_reason)
        elif p6:
            extra["energy_p6_disabled"] = self.p6.disabled_reason
        return {**parent.experiment_diagnostics(self), **extra}

    attributes["experiment_diagnostics"] = diagnostics
    return type(arm.replace("-", "_"), (*mixins, parent), attributes)
