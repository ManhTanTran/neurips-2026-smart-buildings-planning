"""Aligned Dispatch controller for Phase 4 (cost-normalized HBD + continuous AHU + demand HWS).

Subclasses HBDRLSRiskPolicy (Phase 3) and aligns dispatch decisions directly with
the simulator's reward, plant limits, and boiler tank energy balance:
  4A. AlignedCostModel      - ToU ELECTRIC_WEIGHT(hour, dow), occupancy-scaled
                              COMFORT_W_PER_K(K, N_occ), and quadratic shortfall tail (> 5 K).
  4B. Continuous AHU        - exact economizer kink r_kink, continuous minimum feasible
                              pressure p*(s, r), local SAT refinement, and 20 m3/s cap.
  4C. Demand-Driven HWS     - eliminates idle 332 K holds and premature 350 K boosts;
                              accounts for 6.27 MJ/K tank storage and pump power.
"""

from __future__ import annotations

import math
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.policies.hbd_rls_policy import HBDRLSRiskPolicy


class AlignedCostModel:
    """Exact marginal reward-to-gas conversion derived from starter-kit reward modules."""

    CARBON_EMISSION_BY_HOUR = np.array([
        88.19666493, 87.79190866, 87.87607686, 87.83054163, 88.00279618, 88.19648183,
        89.70663283, 93.97947901, 98.85868291, 100.7853521, 101.3866866, 101.7795612,
        102.5919168, 103.4403736, 104.1380294, 104.7359292, 102.0714466, 97.04226176,
        93.57895651, 92.46355045, 91.72914657, 90.69209747, 89.76552213, 88.99950995,
    ], dtype=np.float64)

    WEEKDAY_PRICE_BY_HOUR = np.array([
        16.0, 16.0, 16.0, 16.0, 16.0, 16.0,
        18.0, 18.0, 18.0, 18.0, 18.0, 18.0,
        20.0, 20.0, 20.0, 20.0, 20.0, 20.0, 20.0,
        16.0, 16.0, 16.0, 16.0, 16.0,
    ], dtype=np.float64)

    WEEKEND_PRICE_BY_HOUR = np.full(24, 16.0, dtype=np.float64)
    GAS_PRICE_BY_MONTH = np.array([
        9.02, 8.35, 7.77, 7.26, 6.69, 6.86, 6.77, 6.76, 6.99, 7.19, 7.96, 8.98,
    ], dtype=np.float64)
    GAS_PRICE_MEAN = float(np.mean(GAS_PRICE_BY_MONTH))  # 7.5533 $/Mcf

    KWH_PER_KFT3_GAS = 293.07107
    JOULES_PER_KWH = 3.6e6
    GAS_CO2 = 53.12
    C_ELECTRICITY_PER_AHU = 80000.0
    C_NATURAL_GAS_PER_AHU = 205000.0
    GAS_CARBON_J = GAS_CO2 / KWH_PER_KFT3_GAS / JOULES_PER_KWH

    @classmethod
    def marginal_weights(
        cls,
        hour: float,
        day: int | None,
        n_ahus: int,
        gas_price_mcf: float | None = None,
    ) -> tuple[float, float, float, float]:
        """Return (w_elec, w_gas, elec_weight, bldg_comfort_w_per_k) for given clock and K."""
        h_idx = int(hour) % 24
        is_weekday = True if day is None else (int(day) % 7 <= 4)
        e_price_cents = cls.WEEKDAY_PRICE_BY_HOUR[h_idx] if is_weekday else cls.WEEKEND_PRICE_BY_HOUR[h_idx]
        c_e = float(e_price_cents) / 100.0 / 1000.0 / 3600.0
        k_e = float(cls.CARBON_EMISSION_BY_HOUR[h_idx]) / 1.0e6 / 3600.0

        gp = cls.GAS_PRICE_MEAN if gas_price_mcf is None else float(gas_price_mcf)
        c_g = gp / cls.KWH_PER_KFT3_GAS / cls.JOULES_PER_KWH
        k_g = cls.GAS_CARBON_J

        k = max(1, int(n_ahus))
        max_e = cls.C_ELECTRICITY_PER_AHU * k
        max_g = cls.C_NATURAL_GAS_PER_AHU * k
        denom_energy = c_e * max_e + c_g * max_g
        denom_carbon = k_e * max_e + k_g * max_g

        w_elec = 0.2 * c_e / denom_energy + 0.2 * k_e / denom_carbon
        w_gas = 0.2 * c_g / denom_energy + 0.2 * k_g / denom_carbon
        elec_weight = w_elec / w_gas
        # 0.6 productivity weight / 5.0 K linear band = 0.12 reward per person-share K
        bldg_comfort_w_per_k = 0.12 / w_gas
        return float(w_elec), float(w_gas), float(elec_weight), float(bldg_comfort_w_per_k)

    @staticmethod
    def shortfall_equiv_k(miss: np.ndarray) -> np.ndarray:
        """Convert K deviation outside band to reward-equivalent K (quadratic above 5 K)."""
        return np.where(miss <= 5.0, miss, 5.0 * (1.0 + ((miss - 5.0) / 5.0) ** 2))


class HBDAlignedPolicy(HBDRLSRiskPolicy):
    """Phase 4 controller: Phase 3 RLS + Reward/Plant-Aligned Dispatch & Demand HWS."""

    name = "hbd_aligned"
    USE_ALIGNED_WEIGHTS: bool = True
    USE_CONTINUOUS_DISPATCH: bool = True
    USE_DEMAND_HWS: bool = True

    AHU_MAX_FLOW_M3S: float = 20.0
    TANK_CAPACITY_J_PER_K: float = 4180.0 * 1000.0 * 1.5
    PUMP_EFFICIENCY: float = 0.98
    HWS_PREF_BAR: float = 12.0
    HWS_HEADROOM_K: float = 4.0

    def reset(self):
        super().reset()
        self._step_hour: float = self.day_start
        self._step_day: int | None = None
        self._step_now: bool = False
        self._step_water: float = 330.0
        self._step_elec_weight: float = self.ELECTRIC_WEIGHT
        self._step_comfort_w: float = self.COMFORT_W_PER_K
        self._oat_ema: float | None = None

    def _compute_step_cost_weights(self, hour: float, day: int | None, now_flag: bool) -> tuple[float, float]:
        if not self.USE_ALIGNED_WEIGHTS:
            return float(self.ELECTRIC_WEIGHT), float(self.COMFORT_W_PER_K)

        _, _, elec_weight, bldg_comfort_w = AlignedCostModel.marginal_weights(hour, day, self.na)
        if now_flag:
            if not self.sense_dead and self._current_occ >= 1.0:
                cap_per_zone = max(2.0, float(self._capacity()))
                comfort_w = float(
                    np.clip(bldg_comfort_w * min(1.0, cap_per_zone / self._current_occ), self.COMFORT_W_PER_K, 200000.0)
                )
            else:
                comfort_w = float(np.clip(bldg_comfort_w / max(1, self.nz), self.COMFORT_W_PER_K, 60000.0))
        else:
            comfort_w = float(self.COMFORT_W_PER_K)
        return elec_weight, comfort_w

    def _eval_candidates(
        self,
        p: np.ndarray,
        s: np.ndarray,
        r: np.ndarray,
        temp: np.ndarray,
        low: np.ndarray,
        high: np.ndarray,
        need_low: np.ndarray,
        need_high: np.ndarray,
        gain: np.ndarray,
        tie: np.ndarray,
        pull: np.ndarray,
        outside: float,
        water: float,
        max_flow: np.ndarray,
        back: float,
        elec_weight: float,
        comfort_w: float,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized evaluation of AHU candidate points respecting 20 m3/s cap & pump cost."""
        mixed = r * back + (1.0 - r) * outside
        supply = np.minimum(s, mixed)[:, None]
        full = self.AIR_WK * max_flow[None, :] * np.sqrt(p / self.DESIGN_PRESSURE)[:, None]
        least = self.DAMPER_FLOOR * full
        hot = min(self.DISCHARGE_LIMIT, water)
        lo, hi = low[None, :], high[None, :]
        nl, nh = need_low[None, :], need_high[None, :]

        heat = least * (supply - lo) < nl
        span = np.maximum(hot - lo, 0.5)
        water_cap = self.COIL_WK * math.sqrt(20.0) * np.maximum(water - supply, 0.0)
        useful = np.maximum(least, water_cap / np.maximum(hot - supply, 0.5))
        g_heat = np.clip(np.maximum(least, nl / span), least, np.minimum(full, useful))
        warm_air = supply > lo + 0.5
        g_warm = np.clip(nl / np.maximum(supply - lo, 0.5), least, full)
        g_heat = np.where(warm_air, g_warm, g_heat)
        coil = np.clip(
            nl + g_heat * (lo - supply),
            0.0,
            np.minimum(g_heat * np.maximum(hot - supply, 0.0), water_cap),
        )

        cool = least * (supply - hi) > nh
        g_cool = np.where(
            supply < hi - 0.3,
            np.clip(-nh / np.maximum(hi - supply, 0.3), least, full),
            np.where(supply < temp[None, :], full, least),
        )
        conductance = np.where(heat, g_heat, np.where(cool, g_cool, least))

        # Enforce simulator's 20.0 m3/s per-AHU airflow ceiling when continuous dispatch is active.
        if self.USE_CONTINUOUS_DISPATCH:
            max_ahu_g = self.AIR_WK * self.AHU_MAX_FLOW_M3S
            air_raw = conductance.sum(axis=1)
            over = air_raw > max_ahu_g
            if np.any(over):
                scale = np.where(over, max_ahu_g / np.maximum(air_raw, 1e-9), 1.0)[:, None]
                conductance = conductance * scale
                coil = np.clip(
                    coil,
                    0.0,
                    np.minimum(conductance * np.maximum(hot - supply, 0.0), water_cap),
                )
        coil = np.where(heat, coil, 0.0)

        after = (temp[None, :] + gain[None, :] * (coil + conductance * supply + pull[None, :])) / (
            1.0 + gain[None, :] * (conductance + tie[None, :])
        )
        miss = np.maximum(lo - after, 0.0) + np.maximum(after - hi, 0.0)
        if self.USE_ALIGNED_WEIGHTS:
            miss_pen = AlignedCostModel.shortfall_equiv_k(miss).sum(axis=1)
        else:
            miss_pen = miss.sum(axis=1)

        air = conductance.sum(axis=1)
        fan = air / self.AIR_WK * np.maximum(p, self.PRESSURE_FLOOR) / self.FAN_EFFICIENCY * (2.0 - r)
        chiller = air * np.maximum(mixed - supply[:, 0], 0.0) / self.COOLING_COP

        pump_elec = 0.0
        if self.USE_DEMAND_HWS:
            lift_c = np.maximum(water - supply, 1.0)
            want_c = coil / (self.COIL_WK * lift_c)
            p_bar_est = np.clip(np.max(want_c, axis=1) ** 2 * 1.03, 0.0, 20.0)
            q_water_m3s = (want_c.sum(axis=1) * 0.108) / 3600.0
            pump_elec = q_water_m3s * (p_bar_est * 1.0e5) / self.PUMP_EFFICIENCY

        cost = elec_weight * (fan + chiller + pump_elec) + coil.sum(axis=1) + comfort_w * miss_pen
        return cost, conductance, supply, coil, miss

    def _continuous_p_star(
        self,
        s_val: float,
        r_val: float,
        temp: np.ndarray,
        low: np.ndarray,
        high: np.ndarray,
        need_low: np.ndarray,
        need_high: np.ndarray,
        back: float,
        outside: float,
        water: float,
        max_flow: np.ndarray,
    ) -> float:
        """Compute exact continuous minimum duct pressure needed at (s_val, r_val)."""
        mixed = r_val * back + (1.0 - r_val) * outside
        sup = min(s_val, mixed)
        hot = min(self.DISCHARGE_LIMIT, water)
        p_req = np.full(temp.size, self.PRESSURE_FLOOR, dtype=np.float64)

        for z in range(temp.size):
            g_req = 0.0
            if need_low[z] > 0.0:
                if sup > low[z] + 0.5:
                    g_req = need_low[z] / max(sup - low[z], 0.5)
                else:
                    g_req = need_low[z] / max(hot - low[z], 0.5)
            elif need_high[z] < 0.0 and sup < high[z] - 0.3:
                g_req = -need_high[z] / max(high[z] - sup, 0.3)
            if g_req > 0.0:
                ratio = g_req / max(self.AIR_WK * max_flow[z], 1e-6)
                p_req[z] = self.DESIGN_PRESSURE * (ratio ** 2)
        return float(np.clip(np.max(p_req), self.PRESSURE_FLOOR, self.DESIGN_PRESSURE))

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if not self._rls_ready or self._current_estimate is None:
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)

        elec_weight = self._step_elec_weight
        comfort_w = self._step_comfort_w

        gain = self.observer.gain[group]
        u_ext, k_mass, u_int = self.observer.conductances()
        tie = u_ext[group] + k_mass[group] + u_int[group]
        t_nbr = (self._nbr_weights @ self._current_estimate)[group]
        pull = load + k_mass[group] * mass + u_ext[group] * outside + u_int[group] * t_nbr

        need_low = (low - temp) / gain + tie * low - pull
        need_high = (high - temp) / gain + tie * high - pull
        floating = (temp + gain * pull) / (1.0 + gain * tie)
        miss_off = np.maximum(low - floating, 0.0) + np.maximum(floating - high, 0.0)
        if self.USE_ALIGNED_WEIGHTS:
            miss_off_pen = float(AlignedCostModel.shortfall_equiv_k(miss_off).sum())
        else:
            miss_off_pen = float(miss_off.sum())
        cost_off = comfort_w * miss_off_pen
        off = {
            "run": 0,
            "pressure": 0.0,
            "setpoint": 305.0,
            "recirc": self.RECIRCULATION_CAP,
            "damper": np.full(group.size, self.DAMPER_FLOOR),
            "conductance": np.zeros(group.size),
            "supply": np.full(group.size, outside),
            "coil": np.zeros(group.size),
            "miss": float(miss_off.sum()),
        }
        if cost_off <= 0.0 or not engaged:
            return off

        weights = self.last_flow[group]
        back = float(np.sum(weights * temp) / max(np.sum(weights), 1e-9))

        if not self.USE_CONTINUOUS_DISPATCH:
            p, s, r = self.grid_p, self.grid_s, self.grid_r
            cost, conductance, supply, coil, miss = self._eval_candidates(
                p, s, r, temp, low, high, need_low, need_high,
                gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
            )
        else:
            # Stage 1: anchor pressures x SETPOINTS x (fixed recirc + exact economizer kink)
            p_anchors = np.array([200.0, 340.0, 600.0, 1100.0, 2000.0], dtype=np.float64)
            s_list, r_list = [], []
            denom_bo = back - outside
            for s_val in self.SETPOINTS:
                rs = [0.70, 0.50, 0.25, 0.0]
                if abs(denom_bo) > 0.2:
                    r_kink = float(np.clip((s_val - outside) / denom_bo, 0.0, self.RECIRCULATION_CAP))
                    rs.append(r_kink)
                for r_val in rs:
                    s_list.append(float(s_val))
                    r_list.append(r_val)
            s_sr = np.array(s_list, dtype=np.float64)
            r_sr = np.array(r_list, dtype=np.float64)
            n_sr = s_sr.size
            p_s1 = np.repeat(p_anchors, n_sr)
            s_s1 = np.tile(s_sr, p_anchors.size)
            r_s1 = np.tile(r_sr, p_anchors.size)

            cost_1, cond_1, sup_1, coil_1, miss_1 = self._eval_candidates(
                p_s1, s_s1, r_s1, temp, low, high, need_low, need_high,
                gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
            )
            best_1 = int(np.argmin(cost_1))
            p0, s0, r0 = float(p_s1[best_1]), float(s_s1[best_1]), float(r_s1[best_1])

            # Stage 2: refine SAT around s0 and solve continuous minimum pressure p*(s, r)
            s_fine = np.unique(np.clip(s0 + np.array([-0.75, -0.35, 0.0, 0.35, 0.75]), 285.0, 305.0))
            p_f_list, s_f_list, r_f_list = [], [], []
            for sf in s_fine:
                rf_opts = [r0, self.RECIRCULATION_CAP]
                if abs(denom_bo) > 0.2:
                    rf_opts.append(float(np.clip((sf - outside) / denom_bo, 0.0, self.RECIRCULATION_CAP)))
                for rf in np.unique(np.round(rf_opts, 4)):
                    p_star = self._continuous_p_star(
                        float(sf), float(rf), temp, low, high, need_low, need_high,
                        back, outside, water, max_flow,
                    )
                    for pv in (p_star, min(self.DESIGN_PRESSURE, p_star * 1.03), 200.0):
                        p_f_list.append(float(pv))
                        s_f_list.append(float(sf))
                        r_f_list.append(float(rf))

            p_s2 = np.array(p_f_list, dtype=np.float64)
            s_s2 = np.array(s_f_list, dtype=np.float64)
            r_s2 = np.array(r_f_list, dtype=np.float64)
            cost_2, cond_2, sup_2, coil_2, miss_2 = self._eval_candidates(
                p_s2, s_s2, r_s2, temp, low, high, need_low, need_high,
                gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
            )

            p = np.concatenate([p_s1, p_s2])
            s = np.concatenate([s_s1, s_s2])
            r = np.concatenate([r_s1, r_s2])
            cost = np.concatenate([cost_1, cost_2])
            conductance = np.vstack([cond_1, cond_2])
            supply = np.vstack([sup_1, sup_2])
            coil = np.vstack([coil_1, coil_2])
            miss = np.vstack([miss_1, miss_2])

        best = int(np.argmin(cost))
        if cost_off <= cost[best]:
            return off
        full_best = self.AIR_WK * max_flow * math.sqrt(float(p[best]) / self.DESIGN_PRESSURE)
        return {
            "run": 1,
            "pressure": float(p[best]),
            "setpoint": float(s[best]),
            "recirc": float(r[best]),
            "damper": np.clip(conductance[best] / np.maximum(full_best, 1e-9), self.DAMPER_FLOOR, 1.0),
            "conductance": conductance[best],
            "supply": np.full(group.size, float(supply[best, 0])),
            "coil": coil[best],
            "miss": float(miss[best].sum()),
        }

    def _compute_water_setpoint(
        self,
        water: float,
        supply: np.ndarray,
        delivered: np.ndarray,
        pressure: float,
    ) -> float:
        """Demand-driven boiler target with reactive boost if pump pressure nears saturation."""
        active = delivered > 1.0
        if not np.any(active):
            return float(self.HOT_WATER_IDLE)

        total_coil = float(np.sum(delivered[active]))
        drop_est = total_coil * self.STEP_SECONDS / self.TANK_CAPACITY_J_PER_K
        t_req = float(
            np.max(supply[active] + delivered[active] / (self.COIL_WK * math.sqrt(self.HWS_PREF_BAR)))
        ) + self.HWS_HEADROOM_K + drop_est

        if pressure > 14.0:
            t_req = max(t_req, water + 4.0)

        if water >= t_req + 1.5:
            return float(self.HOT_WATER_IDLE)
        return float(np.clip(t_req, self.HOT_WATER_IDLE, self.HOT_WATER_BOOST))

    def _decide(self, obs):
        obs_arr = np.asarray(obs, dtype=float).reshape(-1)
        hour, day = self._clock(obs_arr)
        now_flag = bool(obs_arr[self.now_col] > 0.5) if self.now_col is not None else (self.day_start <= hour < self.day_end)
        water = (
            self._kelvin(obs_arr[self.water_col], "supply_water_temperature_sensor", 330.0)
            if self.water_col is not None
            else 330.0
        )
        raw_occ = float(obs_arr[self.count_col]) if (self.count_col is not None and not self.sense_dead) else 0.0
        self._current_occ = raw_occ if (np.isfinite(raw_occ) and raw_occ >= 0.0) else 0.0
        outside_mean = float(np.mean(self._outside_per_zone(obs_arr)))
        self._oat_ema = outside_mean if self._oat_ema is None else self._oat_ema + (outside_mean - self._oat_ema) / 288.0
        self._step_hour = hour
        self._step_day = day
        self._step_now = now_flag
        self._step_water = water
        self._step_elec_weight, self._step_comfort_w = self._compute_step_cost_weights(hour, day, now_flag)

        action = super()._decide(obs_arr)

        if self.USE_DEMAND_HWS and self.water_slot and self.applied and self._oat_ema >= 273.15:
            _, supply, delivered, _, _ = self.applied[-1]
            lift = np.maximum(water - supply, 1.0)
            want = delivered / (self.COIL_WK * lift)
            pressure = float(np.clip(np.max(want) ** 2 * 1.03, 0.0, 20.0)) if np.any(delivered > 1.0) else 0.0
            target = self._compute_water_setpoint(water, supply, delivered, pressure)
            enc = float(self._encode("supply_water_temperature_setpoint", target, 310.0, 350.0))
            action["continuous_action"][self.water_slot[0]] = np.float32(np.clip(enc, -1.0, 1.0))
        return action


class HBDAlignedFoldB8Base(HBDAlignedPolicy):
    """Strict anti-leakage base class for building_train_8 (dev_fast_5 / dev_full_5)."""

    PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"


class HBDAlignedWeightsFoldB8Policy(HBDAlignedFoldB8Base):
    """Ablation 4A: aligned reward weights only."""

    name = "hbd_aligned_weights"
    USE_ALIGNED_WEIGHTS = True
    USE_CONTINUOUS_DISPATCH = False
    USE_DEMAND_HWS = False


class HBDAlignedContFoldB8Policy(HBDAlignedFoldB8Base):
    """Ablation 4A+4B: aligned weights + continuous AHU dispatch."""

    name = "hbd_aligned_cont"
    USE_ALIGNED_WEIGHTS = True
    USE_CONTINUOUS_DISPATCH = True
    USE_DEMAND_HWS = False


class HBDAlignedHWSOnlyFoldB8Policy(HBDAlignedFoldB8Base):
    """Ablation 4C: demand-driven HWS boiler tank only."""

    name = "hbd_aligned_hws"
    USE_ALIGNED_WEIGHTS = False
    USE_CONTINUOUS_DISPATCH = False
    USE_DEMAND_HWS = True


class HBDAlignedFullFoldB8Policy(HBDAlignedFoldB8Base):
    """Ablation 4A+4B+4C: full Phase 4 aligned controller (FoldB8)."""

    name = "hbd_aligned_full"
    USE_ALIGNED_WEIGHTS = True
    USE_CONTINUOUS_DISPATCH = True
    USE_DEMAND_HWS = True


class HBDAlignedDeployPolicy(HBDAlignedPolicy):
    """Deployment Phase 4 policy with full 6-building geometry_prior_v1.json."""

    name = "hbd_aligned_v2"
    PRIOR_PATH = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    USE_ALIGNED_WEIGHTS = True
    USE_CONTINUOUS_DISPATCH = True
    USE_DEMAND_HWS = True
