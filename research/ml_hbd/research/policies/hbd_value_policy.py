"""Value-Guided Heat-Balance Dispatch (Phase 5 ADP Controller).

Subclasses HBDAlignedPolicy (Phase 4) and incorporates learned multi-step shadow
prices lambda_z = dV_theta / dT_z into online AHU dispatch and morning/evening
supervisory scheduling:
  5A. USE_VALUE_ECONOMIZER - exact closed-form Bellman economizer damper solver g*_vg
                             inside _eval_candidates + Bellman terminal shift lambda_z * dT'.
  5B. USE_VALUE_PREFLUSH   - value-triggered pre-occupancy free-economizer thermal slab
                             charging when morning wait <= 4h and net Bellman cost < 0.
  5C. USE_VALUE_COASTING   - smooth end-of-day precautionary sigma buffer taper in final hour.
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

from research.policies.hbd_aligned_policy import AlignedCostModel, HBDAlignedPolicy
from research.value.features import (
    OATRollingTracker,
    build_zone_value_features,
    extract_geom_context,
)
from research.value.models import ZoneValueModel


class HBDValuePolicy(HBDAlignedPolicy):
    """Phase 5 controller: Phase 4 Aligned Dispatch + Learned Value-Guided Bellman Control."""

    name = "hbd_value"
    VALUE_MODEL_PATH: Path | None = None
    USE_VALUE_ECONOMIZER: bool = True
    USE_VALUE_PREFLUSH: bool = True
    USE_VALUE_COASTING: bool = False
    VALUE_GAIN_SCALE: float = 2.0

    def __init__(self, building_meta_data, action_spec=None):
        self.value_model: ZoneValueModel | None = None
        if self.VALUE_MODEL_PATH is not None and Path(self.VALUE_MODEL_PATH).exists():
            self.value_model = ZoneValueModel.from_json(self.VALUE_MODEL_PATH)
        elif "VALUE_MODEL_V1_SPEC" in globals():
            self.value_model = ZoneValueModel(globals()["VALUE_MODEL_V1_SPEC"])
        super().__init__(building_meta_data, action_spec=action_spec)

    def reset(self):
        super().reset()
        self._oat_tracker = OATRollingTracker()
        self._ext_perim_ratio, self._is_corner = extract_geom_context(getattr(self, "geom", None), self.nz)
        self._step_lambda_cool = np.zeros(self.nz, dtype=np.float64)
        self._step_lambda_heat = np.zeros(self.nz, dtype=np.float64)
        self._step_value_m2 = np.zeros(self.nz, dtype=np.float64)
        self._step_mean_lambda_m2: float = 0.0
        self._step_margin_rls = np.full(self.nz, 0.06, dtype=np.float64)
        self._step_oat_z = np.full(self.nz, 290.0, dtype=np.float64)
        self._step_oat_stats: tuple[float, float, float] = (290.0, 0.0, 0.0)
        self._dispatch_group: np.ndarray | None = None
        self._dispatch_floating: np.ndarray | None = None

    def _update_shadow_prices(self, estimate: np.ndarray, hour: float, day: int | None, now_flag: bool) -> None:
        if self.value_model is None or not self._rls_ready:
            self._step_lambda_cool.fill(0.0)
            self._step_lambda_heat.fill(0.0)
            self._step_value_m2.fill(0.0)
            self._step_mean_lambda_m2 = 0.0
            return

        ema24, trend6, swing24 = self._step_oat_stats
        mass_vec = self.mass if self.mass is not None else estimate
        gain = self.observer.gain
        u_ext, k_mass, u_int = self.observer.conductances()
        wait = self._hours_to_start(hour, day)

        X = build_zone_value_features(
            temp=estimate,
            mass=mass_vec,
            comfort=self.comfort,
            oat_z=self._step_oat_z,
            oat_ema24=ema24,
            oat_trend6=trend6,
            oat_swing24=swing24,
            now_flag=now_flag,
            wait_hours=wait,
            hour=hour,
            day=day,
            day_end=self.day_end,
            n_ahus=self.na,
            gain=gain,
            u_ext=u_ext,
            k_mass=k_mass,
            u_int=u_int,
            area=self.area,
            ext_perim_ratio=self._ext_perim_ratio,
            is_corner=self._is_corner,
            released=self.released,
            current_occ=self._current_occ,
            peak_occ=self.peak,
            elec_weight_now=self._step_elec_weight,
        )
        val_m2, lam_m2 = self.value_model.predict_value_and_lambda(X)
        mean_lam = float(np.mean(lam_m2))
        self._step_mean_lambda_m2 = mean_lam
        cap_rate = 300.0 / np.maximum(gain, 1e-9)
        net_cooling_regime = float(ema24) > (float(self.comfort[0]) - 2.0)

        self._step_value_m2 = val_m2
        lam_cool_raw = np.where(
            net_cooling_regime & (mean_lam > 0.3) & (lam_m2 > 0.5),
            lam_m2 * self.area * float(self.VALUE_GAIN_SCALE),
            0.0,
        )
        self._step_lambda_cool = np.clip(lam_cool_raw, 0.0, 0.85 * cap_rate)
        self._step_lambda_heat = np.clip(lam_m2 * self.area * float(self.VALUE_GAIN_SCALE), -0.85 * cap_rate, 0.0)

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self._update_shadow_prices(estimate, hour, day, now)
        sigma = np.sqrt(self.observer.rms_sq) if self._rls_ready else np.full(self.nz, 0.02)
        margin_rls = np.clip(0.035 + 1.645 * sigma, 0.035, 0.35)
        self._step_margin_rls = margin_rls

        # 5C: Smooth end-of-day precautionary sigma buffer taper in final hour of occupancy
        if self.USE_VALUE_COASTING and now and engaged:
            rem_hours = float(self.day_end - hour)
            if 0.0 < rem_hours <= 1.0:
                taper = float(np.clip(rem_hours / 1.0, 0.15, 1.0))
                shrink = (margin_rls - 0.035) * (1.0 - taper)
                active = ~self.released if (self.OCC_ENABLED and self.released.any()) else np.ones(self.nz, dtype=bool)
                low = np.where(active, np.maximum(self.comfort[0] + 0.035, low - shrink), low)
                high = np.where(active, np.minimum(self.comfort[1] - 0.035, high + shrink), high)

        # 5B: Value-guided pre-occupancy free economizer flush when wait <= 3.5h and building mean(lambda) > 0.3
        if self.USE_VALUE_PREFLUSH and self.USE_VALUE_ECONOMIZER and (not now) and (not engaged):
            wait = self._hours_to_start(hour, day)
            oat_mean = float(np.mean(self._step_oat_z))
            if (
                0.0 < wait <= 3.5
                and self._step_mean_lambda_m2 > 0.3
                and float(np.max(self._step_lambda_cool)) > 0.0
                and oat_mean < float(np.mean(estimate)) - 1.0
                and oat_mean < self.comfort[1] - 1.5
            ):
                lo_f = np.full(self.nz, self.comfort[0] - self.SETBACK_COLD)
                hi_f = np.full(self.nz, self.comfort[1] + self.SETBACK_WARM)
                return lo_f, hi_f, now, True

        return low, high, now, engaged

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
        """Vectorized Bellman-augmented AHU candidate evaluation with analytical g*_vg."""
        group = self._dispatch_group
        floating = self._dispatch_floating
        if not self.USE_VALUE_ECONOMIZER or group is None or floating is None:
            return super()._eval_candidates(
                p, s, r, temp, low, high, need_low, need_high,
                gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
            )

        lam_cool = self._step_lambda_cool[group]
        coolth_cap = float(self.comfort[1]) - 1.5
        if not np.any(lam_cool > 0.0) or outside >= coolth_cap:
            return super()._eval_candidates(
                p, s, r, temp, low, high, need_low, need_high,
                gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
            )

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

        # 5A: Closed-form optimal Bellman cooling conductance g*_vg on non-released zones
        not_rel = ~self.released[group]
        lo_safe = self.comfort[0] + self._step_margin_rls[group] + 0.25
        c_air = elec_weight * (
            np.maximum(p, self.PRESSURE_FLOOR) / (self.AIR_WK * self.FAN_EFFICIENCY) * (2.0 - r)
            + np.maximum(mixed - supply[:, 0], 0.0) / self.COOLING_COP
        )[:, None]
        dt_avail = np.maximum(floating[None, :] - supply, 0.0)
        denom_vg = np.maximum(c_air, 1e-6)
        radicand = (lam_cool[None, :] * gain[None, :] * dt_avail * (1.0 + gain[None, :] * tie[None, :])) / denom_vg
        g_star_vg = (np.sqrt(np.maximum(radicand, 0.0)) - 1.0) / np.maximum(gain[None, :], 1e-9) - tie[None, :]

        # Safe upper bound on conductance so T'_z >= lo_safe
        head_safe = np.maximum(floating - lo_safe, 0.0)[None, :]
        denom_safe = np.maximum(lo_safe[None, :] - supply, 1e-4)
        g_safe_max = np.where(
            supply < lo_safe[None, :],
            (head_safe * (1.0 + gain[None, :] * tie[None, :]) / np.maximum(gain[None, :], 1e-9)) / denom_safe,
            full,
        )
        g_safe_max = np.where(floating[None, :] > lo_safe[None, :], g_safe_max, 0.0)

        is_econ_cand = ((mixed <= supply[:, 0] + 0.5) & (supply[:, 0] < coolth_cap))[:, None]
        vg_mask = (
            is_econ_cand
            & (~heat)
            & not_rel[None, :]
            & (lam_cool[None, :] > 0.0)
            & (supply < temp[None, :] - 0.4)
            & (floating[None, :] > lo_safe[None, :])
        )
        g_vg_clamped = np.clip(g_star_vg, conductance, np.minimum(full, np.maximum(conductance, g_safe_max)))
        conductance = np.where(vg_mask, g_vg_clamped, conductance)

        # Enforce simulator's 20.0 m3/s per-AHU airflow ceiling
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

        imm_cost = elec_weight * (fan + chiller + pump_elec) + coil.sum(axis=1) + comfort_w * miss_pen
        # Bellman future savings shift strictly on non-released economizer cooling storage below float
        dt_store = np.minimum(after - floating[None, :], 0.0)
        bellman_shift = np.sum(
            np.where(is_econ_cand & not_rel[None, :], lam_cool[None, :] * dt_store, 0.0),
            axis=1,
        )
        return imm_cost + bellman_shift, conductance, supply, coil, miss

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
        miss_off_pen = (
            float(AlignedCostModel.shortfall_equiv_k(miss_off).sum())
            if self.USE_ALIGNED_WEIGHTS
            else float(miss_off.sum())
        )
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

        can_bellman_store = (
            self.USE_VALUE_ECONOMIZER
            and engaged
            and np.any(self._step_lambda_cool[group] > 0.0)
            and outside < float(self.comfort[1]) - 1.5
            and outside < float(np.max(floating)) - 0.5
        )
        if not engaged or (cost_off <= 0.0 and not can_bellman_store):
            return off

        self._dispatch_group = group
        self._dispatch_floating = floating
        try:
            weights = self.last_flow[group]
            back = float(np.sum(weights * temp) / max(np.sum(weights), 1e-9))

            if cost_off <= 0.0 and can_bellman_store:
                p = np.repeat(np.array([200.0, 340.0, 600.0], dtype=np.float64), 4)
                s = np.full(12, 305.0, dtype=np.float64)
                r = np.tile(np.array([0.0, 0.25, 0.50, 0.70], dtype=np.float64), 3)
                cost, conductance, supply, coil, miss = self._eval_candidates(
                    p, s, r, temp, low, high, need_low, need_high,
                    gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
                )
            elif not self.USE_CONTINUOUS_DISPATCH:
                p, s, r = self.grid_p, self.grid_s, self.grid_r
                cost, conductance, supply, coil, miss = self._eval_candidates(
                    p, s, r, temp, low, high, need_low, need_high,
                    gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
                )
            else:
                p_anchors = np.array([200.0, 340.0, 600.0, 1100.0, 2000.0], dtype=np.float64)
                s_list, r_list = [], []
                denom_bo = back - outside
                for s_val in self.SETPOINTS:
                    rs = [0.70, 0.50, 0.25, 0.0]
                    if abs(denom_bo) > 0.2:
                        rs.append(float(np.clip((s_val - outside) / denom_bo, 0.0, self.RECIRCULATION_CAP)))
                    for r_val in rs:
                        s_list.append(float(s_val))
                        r_list.append(r_val)
                s_sr = np.array(s_list, dtype=np.float64)
                r_sr = np.array(r_list, dtype=np.float64)
                p_s1 = np.repeat(p_anchors, s_sr.size)
                s_s1 = np.tile(s_sr, p_anchors.size)
                r_s1 = np.tile(r_sr, p_anchors.size)

                cost_1, cond_1, sup_1, coil_1, miss_1 = self._eval_candidates(
                    p_s1, s_s1, r_s1, temp, low, high, need_low, need_high,
                    gain, tie, pull, outside, water, max_flow, back, elec_weight, comfort_w,
                )
                best_1 = int(np.argmin(cost_1))
                s0, r0 = float(s_s1[best_1]), float(r_s1[best_1])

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
        finally:
            self._dispatch_group = None
            self._dispatch_floating = None

    def _decide(self, obs):
        obs_arr = np.asarray(obs, dtype=float).reshape(-1)
        outside_z = self._outside_per_zone(obs_arr)
        self._step_oat_z = outside_z
        self._step_oat_stats = self._oat_tracker.update(float(np.mean(outside_z)))
        return super()._decide(obs_arr)


class HBDValueFoldB8R0Policy(HBDValuePolicy):
    """Strict holdout Phase 5 policy using Round 0 train5-only value model."""

    name = "hbd_value_r0"
    PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"
    VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_fold_b8_r0.json"


class HBDValueFoldB8DaggerPolicy(HBDValuePolicy):
    """Strict holdout Phase 5 policy using Round 1 DAgger-FVI train5-only value model."""

    name = "hbd_value_dagger"
    PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"
    VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_fold_b8_dagger.json"


class HBDValueNoPreFlushFoldB8Policy(HBDValueFoldB8R0Policy):
    """Ablation: R0 value economizer (5A) without pre-occupancy preflush (5B)."""

    name = "hbd_value_no_preflush"
    USE_VALUE_PREFLUSH = False


class HBDValueDeployPolicy(HBDValuePolicy):
    """Deployment Phase 5 policy using full 6-building priors & value model."""

    name = "hbd_value_v3"
    PRIOR_PATH = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    VALUE_MODEL_PATH = REPO_ROOT / "research" / "models" / "value_model_v1.json"
