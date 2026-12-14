"""Trữ lạnh chọn phòng. Đơn vị nội bộ W và kWh nhiệt, bước 300 giây."""
import numpy as np

from hvac.policies.v6_preflush.policy import V6Policy
from hvac.policies.v22_night_planner.policy import V22Policy


class T13Policy(V22Policy):
    """V22 kế thừa V6. Mức 3 chỉ bật cho N1, các nhánh khác dùng nền M0."""
    def reset(self):
        super().reset()
        self.branch = "N0"
        self.last_action = None
        self.forecast = np.zeros(self.nz)
        self.remaining = np.zeros(self.nz)
        self.today = np.zeros(self.nz)
        self.stored = np.zeros(self.nz)
        self.selected = np.zeros(self.nz, dtype=int)
        self.fallbacks = 0
        self._work = self._valid = False
        self._period = None
        self._oracle_ready = False

    @property
    def branch(self):
        return self._branch

    @branch.setter
    def branch(self, name):
        if name not in ("N0", "N1", "N2", "N3", "N4", "N5"):
            raise ValueError("Nhánh T13 không hợp lệ.")
        if getattr(self, "_branch", None) == "N5" and name != "N5":
            self._oracle_ready = False
            self.remaining[:] = self.forecast
        self._branch = name

    def set_oracle(self, thermal_kwh):
        if self.branch != "N5":
            raise PermissionError("Chỉ N5 được nhận tải N0 hôm sau.")
        values = np.asarray(thermal_kwh, dtype=float)
        if values.shape != (self.nz,) or not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("Tải N0 không hợp lệ.")
        self.remaining[:] = values
        self._oracle_ready = True

    def _choose_preflush(self, *args):
        if self.branch == "N1":
            return super()._choose_preflush(*args)
        return V6Policy._choose_preflush(self, *args)

    def _outside_air_plan(self, *args):
        if self.branch == "N1":
            return super()._outside_air_plan(*args)
        return V6Policy._outside_air_plan(self, *args)

    def _targets(self, obs, estimate, hour, day):
        self.level = 3 if self.branch == "N1" else 0
        if self.level:
            targets = super()._targets(obs, estimate, hour, day)
        else:
            # Xóa các ngưỡng M3 trước bước hồi phục đầu tiên.
            for key in ("WINDOW_HOURS", "COLD_BUFFER_K", "OAT_DAILY_MARGIN_K", "OAT_ADVANTAGE_K"):
                self.__dict__.pop(key, None)
            targets = V6Policy._targets(self, obs, estimate, hour, day)
        tick = round(hour * 12) % 288 if np.isfinite(hour) else -1
        self._period = None
        active = self.branch in ("N2", "N3", "N4", "N5")
        cols = [self.count_col, self.now_col, *self.outside_col, *self.temp_col,
                *(self.col.get(k) for k in ("hod_sin_000", "hod_cos_000", "dow_sin_000", "dow_cos_000"))]
        cols.extend(self.flow_col[self.flow_col >= 0])
        if self.water_col is not None:
            cols.append(self.water_col)
        self._valid = (day is not None and tick >= 0 and None not in cols
                       and np.isfinite(obs[cols]).all() and "oat_k" in self.flush_diagnostic
                       and np.isfinite(estimate).all() and np.isfinite(self.remaining).all())
        if not self._valid:
            self.fallbacks += int(active)
            return targets

        # Chốt sau bước làm việc cuối cùng, giữ qua cuối tuần.
        work = day < 5 and 72 <= tick < 228 and targets[2]
        if self._work and not work:
            self.forecast[:] = self.today
            if self.branch != "N5":
                self.remaining[:] = self.forecast
        if work and not self._work:
            self.today.fill(0)
        self._work = work
        if tick == 228:
            if self.branch != "N5":
                self.remaining[:] = self.forecast
            self.selected.fill(0)
            self.stored.fill(0)
        if not active or (self.branch == "N5" and not self._oracle_ready):
            return targets
        if work and tick < 192 and self.branch == "N4":
            self._period = "ngày"
        elif ((tick >= 228 and (day+1) % 7 < 5) or (tick < 72 and day < 5)):
            if not targets[2] and obs[self.count_col] == 0:
                self._period = "đêm"
        return targets

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        base = super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)
        plan = base
        if self.branch in ("N0", "N1") and any(
                entry["ahu"] == self.zone_ahu[group[0]] for entry in self.flush_plans):
            self.stored[group] += base["conductance"] * np.maximum(temp-outside, 0.) / 12000
            self.selected[group] += (base["damper"] > self.DAMPER_FLOOR)
        if self._period and not np.any(base["coil"] > 0):
            if all(np.isfinite(x).all() for x in (temp, load, mass, max_flow, self.gain[group], outside)):
                plan = self._storage(base, group, temp, load, mass, outside, max_flow)
            else:
                self.fallbacks += 1
        if self._valid and self._work and plan["run"]:
            # Chỉ phần chênh nhiệt qua máy lạnh, theo cách tính khí trộn của v6.
            back = np.average(temp, weights=self.last_flow[group])
            mixed = plan["recirc"]*back + (1-plan["recirc"])*outside
            watts = plan["conductance"] * np.maximum(mixed - plan["supply"], 0.)
            self.today[group] += watts / 12000
        return plan

    def _storage(self, base, group, temp, load, mass, outside, max_flow):
        daytime = self._period == "ngày"
        oracle = self.branch == "N5"
        stop = 295.2 if daytime else (293.0 if oracle else 294.25)
        eta = 1.0 if oracle else 0.4
        if daytime:
            if not base["run"] or outside > self.SUPPLY_MAX_K:
                return base
            pressure, floor = base["pressure"], base["damper"]
        else:
            if outside >= self.comfort[1] - self.OAT_UPPER_MARGIN_K:
                return base
            pressure = self.FLUSH_PRESSURE_PA
            floor = np.full(group.size, self.DAMPER_FLOOR)
        budget = self.remaining[group]
        pick = (budget > 0) & (temp > stop) & (temp - outside >= (3 if daytime else 2))
        if not pick.any():
            return base

        full = self.AIR_WK * max_flow * np.sqrt(pressure / self.DESIGN_PRESSURE)
        gain, tie = self.gain[group], self.coupling[group]
        pull = load + tie * mass
        cap = np.full(group.size, .35 if self.branch == "N2" else 1.)
        if outside < stop:
            cap = np.minimum(cap, ((temp-stop)/gain + pull - tie*stop) / ((stop-outside)*full))
        extra = np.where(pick, np.maximum(cap-floor, 0.), 0.)
        spare = 20*self.AIR_WK - full @ floor
        if spare <= 0 or not extra.any():
            return base
        damper = floor + extra * min(1., spare / (full @ extra))
        g = full * damper
        after = (temp + gain*(pull + g*outside)) / (1 + gain*(tie+g))
        chosen = (damper > floor) & (after >= stop-1e-9)
        if not chosen.any() or np.any((damper > floor) & ~chosen):
            return base
        if daytime and ((after < self.comfort[0]) | (after > self.comfort[1])).any():
            return base
        removed = g * np.maximum(temp-outside, 0.)
        useful = removed
        if daytime:
            useful = np.maximum(removed - base["conductance"] * np.maximum(temp-base["supply"], 0.), 0.)
        stored = np.where(chosen, useful, 0.)
        credit = np.minimum(eta * stored, budget * 12000)
        fan = g.sum()/self.AIR_WK * pressure * 2 / self.FAN_EFFICIENCY
        risk = removed[temp < stop].sum() / self.ELECTRIC_WEIGHT
        if credit.sum()/self.COOLING_COP <= fan + risk:
            return base
        self.remaining[group] = np.maximum(0., budget - credit/12000)
        self.stored[group] += stored/12000
        self.selected[group] += chosen
        return dict(run=1, pressure=pressure, setpoint=self.SUPPLY_MAX_K, recirc=0.,
                    damper=damper, conductance=g, supply=np.full(group.size, outside),
                    coil=np.zeros(group.size), miss=0.)

