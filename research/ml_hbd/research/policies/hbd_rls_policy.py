"""Heat-Balance Dispatch with Geometry ML Prior + Online Adaptive RLS Observer.

Combines:
1. GeometryPriorModel   - predicts per-zone thermal parameters from building/zone
                          floor-plan geometry (23 features).
2. AdaptiveRLSObserver  - two-timescale coupled zone observer:
                          * Fast per-zone load & mode_step adaptation (preserves
                            OccupancySense innovation/sensitivity).
                          * Slow building-level 3D Bayesian RLS for envelope U_ext,
                            thermal mass K_mass, and inter-zone coupling U_int multipliers.
3. HBDRLSPolicy         - subclasses HeatBalanceDispatchPolicy, feeding full coupled
                          conductance & neighbor/ambient pulls into exact closed-form
                          dispatch without duplicating plant encoding or pump logic.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.baselines.hbd_policy import HeatBalanceDispatchPolicy
from research.features.geometry import BuildingGeometry, extract_building_geometry


def _eval_rf_trees(trees: list[dict[str, Any]], X: np.ndarray) -> np.ndarray:
    """Evaluate exported sklearn RandomForestRegressor trees using pure NumPy."""
    n_samples = X.shape[0]
    acc = np.zeros(n_samples, dtype=np.float64)
    for tree in trees:
        ch_left = tree["children_left"]
        ch_right = tree["children_right"]
        feat = tree["feature"]
        thresh = tree["threshold"]
        vals = tree["value"]
        for i in range(n_samples):
            node = 0
            row = X[i]
            while ch_left[node] != -1:
                if row[feat[node]] <= thresh[node]:
                    node = ch_left[node]
                else:
                    node = ch_right[node]
            acc[i] += vals[node]
    return acc / max(len(trees), 1)


class GeometryPriorModel:
    """Pure-NumPy runtime evaluator for exported geometry prior JSON models."""

    def __init__(self, spec: dict[str, Any]):
        self.spec = spec
        self.feature_names: list[str] = list(spec["feature_names"])
        self.targets: dict[str, dict[str, Any]] = dict(spec["targets"])

    @classmethod
    def from_json(cls, path: Path | str) -> "GeometryPriorModel":
        with Path(path).open("r", encoding="utf-8") as f:
            spec = json.load(f)
        return cls(spec)

    def predict(self, geom: BuildingGeometry) -> dict[str, np.ndarray]:
        # Align feature order dynamically in case geometry feature list evolves.
        if tuple(self.feature_names) == geom.feature_names:
            X = geom.zone_features.astype(np.float64)
        else:
            idx = [geom.feature_names.index(fn) for fn in self.feature_names]
            X = geom.zone_features[:, idx].astype(np.float64)

        out: dict[str, np.ndarray] = {}
        for tgt, tspec in self.targets.items():
            kind = tspec["kind"]
            lo, hi = tspec["clip_bounds"]
            if kind == "constant":
                pred = np.full(X.shape[0], float(tspec["value"]), dtype=np.float64)
            elif kind == "ridge_linear":
                mean = np.asarray(tspec["scaler_mean"], dtype=np.float64)
                scale = np.maximum(np.asarray(tspec["scaler_scale"], dtype=np.float64), 1e-9)
                coef = np.asarray(tspec["coef"], dtype=np.float64)
                intercept = float(tspec["intercept"])
                pred = ((X - mean) / scale) @ coef + intercept
            elif kind == "rf_trees":
                pred = _eval_rf_trees(tspec["trees"], X)
            elif kind.startswith("joblib:"):
                import joblib

                est = joblib.load(tspec["joblib_path"])
                pred = np.asarray(est.predict(X), dtype=np.float64)
            else:
                raise ValueError(f"Unsupported prior spec kind: {kind}")
            out[tgt] = np.clip(pred, float(lo), float(hi))
        return out


class AdaptiveRLSObserver:
    """Two-timescale coupled thermal observer with stabilized 2D Bayesian RLS.

    Anchors k_mass to prior (or 8 W/m2K) and learns building-wide envelope/inter-zone
    conductance multipliers beta = [beta_ext, beta_int] with exact flux-conserving
    load transfer and area-normalized power-density updates.
    """

    STEP_SECONDS = 300.0
    MASS_RATE = 0.022
    DISTURBANCE_RATE = 0.50
    GAIN_RATE = 0.04

    def __init__(
        self,
        area: np.ndarray,
        ext_len: np.ndarray,
        int_len: np.ndarray,
        nbr_weights: np.ndarray,
        prior_preds: dict[str, np.ndarray] | None = None,
        forgetting: float = 0.996,
        meas_sigma_wm2: float = 8.0,
    ):
        self.nz = area.size
        self.area = area.astype(np.float64).copy()
        self.area_share = self.area / max(float(self.area.sum()), 1e-6)
        self.ext_len = ext_len.astype(np.float64).copy()
        self.int_len = int_len.astype(np.float64).copy()
        self.nbr_weights = nbr_weights.astype(np.float64).copy()
        self.forgetting = float(forgetting)
        self.meas_sigma_wm2 = float(meas_sigma_wm2)
        self.has_prior = prior_preds is not None

        if prior_preds is not None:
            cap = np.asarray(prior_preds["cap_j_per_m2k"], dtype=np.float64)
            self.gain0 = self.STEP_SECONDS / (cap * self.area)
            self.u_ext_basis = np.where(self.ext_len > 0.5, prior_preds["u_ext_per_m"] * self.ext_len, 0.0)
            self.u_int_basis = np.where(self.int_len > 0.5, prior_preds["u_int_per_m"] * self.int_len, 0.0)
            self.k_mass_basis = np.asarray(prior_preds["k_mass_per_m2"], dtype=np.float64) * self.area
            self.mode_step0 = np.asarray(prior_preds["q_mode_w_per_m2"], dtype=np.float64) * self.area
            self.beta0 = np.array([1.0, 1.0], dtype=np.float64)
            self.P0_inv = np.diag([0.8, 1.0]).astype(np.float64)
        else:
            self.gain0 = self.STEP_SECONDS / (3620.0 * self.area)
            self.u_ext_basis = np.where(self.ext_len > 0.5, 4.5 * self.ext_len, 0.0)
            self.u_int_basis = np.where(self.int_len > 0.5, 4.5 * self.int_len, 0.0)
            self.k_mass_basis = 8.0 * self.area
            self.mode_step0 = 8.0 * self.area
            # Cold start at zero external/interior coupling and adapt via RLS.
            self.beta0 = np.array([0.0, 0.0], dtype=np.float64)
            self.P0_inv = np.diag([0.2, 0.5]).astype(np.float64)

        self.reset()

    def reset(self) -> None:
        self.gain = self.gain0.copy()
        self.beta = self.beta0.copy()
        self.H = self.P0_inv.copy()
        self.b = self.P0_inv @ self.beta0
        self.load = 2.0 * self.area.copy()
        self.mode_step = self.mode_step0.copy()
        self.mass: np.ndarray | None = None
        self.seen: np.ndarray | None = None
        self.noise = np.full(self.nz, 0.03, dtype=np.float64)
        self.rms_sq = np.full(self.nz, 0.03 ** 2, dtype=np.float64)
        self.n_obs = 0
        self.n_rls_updates = 0

    def conductances(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        u_ext = np.clip(self.beta[0] * self.u_ext_basis, 0.0, 20.0 * self.ext_len)
        k_mass = self.k_mass_basis
        u_int = np.clip(self.beta[1] * self.u_int_basis, 0.0, 20.0 * self.int_len)
        return u_ext, k_mass, u_int

    def total_tie(self) -> np.ndarray:
        u_ext, k_mass, u_int = self.conductances()
        return u_ext + k_mass + u_int

    def pull_terms(
        self,
        temps_for_nbr: np.ndarray,
        mass_temp: np.ndarray,
        outside_zone: np.ndarray,
        load_vec: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        u_ext, k_mass, u_int = self.conductances()
        tie = u_ext + k_mass + u_int
        t_nbr = self.nbr_weights @ temps_for_nbr
        pull = load_vec + k_mass * mass_temp + u_ext * outside_zone + u_int * t_nbr
        return tie, pull

    def predict_step(
        self,
        temperature: np.ndarray,
        conductance: np.ndarray,
        supply: np.ndarray,
        coil: np.ndarray,
        load_vec: np.ndarray,
        mass_temp: np.ndarray,
        outside_zone: np.ndarray,
    ) -> np.ndarray:
        tie, pull = self.pull_terms(temperature, mass_temp, outside_zone, load_vec)
        return (temperature + self.gain * (coil + conductance * supply + pull)) / (
            1.0 + self.gain * (conductance + tie)
        )

    def observe(
        self,
        reading: np.ndarray,
        conductance: np.ndarray,
        supply: np.ndarray,
        coil: np.ndarray,
        now_flag: bool,
        outside_zone: np.ndarray,
        changed_mode: bool,
        occ_count: float = 0.0,
    ) -> tuple[np.ndarray | None, np.ndarray | None]:
        """Consume delayed temperature reading aligned with action from 2 steps earlier."""
        if self.mass is None:
            self.mass = reading.copy()
        else:
            self.mass = self.mass + self.MASS_RATE * (reading - self.mass)

        innovation: np.ndarray | None = None
        sensitivity: np.ndarray | None = None

        if self.seen is not None:
            load_vec = self.load + (self.mode_step if now_flag else 0.0)
            tie_before, pull_before = self.pull_terms(self.seen, self.mass, outside_zone, load_vec)
            predicted = (self.seen + self.gain * (coil + conductance * supply + pull_before)) / (
                1.0 + self.gain * (conductance + tie_before)
            )
            error = np.clip(reading - predicted, -3.0, 3.0)
            stiffness = (1.0 + self.gain * (conductance + tie_before)) / self.gain
            sens = 1.0 / stiffness
            innovation = error.copy()
            sensitivity = sens.copy()

            abs_e = np.minimum(np.abs(error), 1.0)
            self.noise = 0.95 * self.noise + 0.05 * abs_e
            self.rms_sq = 0.96 * self.rms_sq + 0.04 * (abs_e ** 2)

            if changed_mode:
                sign = 1.0 if now_flag else -1.0
                self.mode_step = np.clip(
                    self.mode_step + 0.5 * sign * error * stiffness,
                    0.0,
                    40.0 * self.area,
                )
            elif self.n_obs >= 6 and float(np.mean(np.abs(error))) < 0.12:
                # 2D flux-conserving Bayesian RLS over [beta_ext, beta_int] in W/m2 units.
                occ_valid = occ_count if (np.isfinite(occ_count) and occ_count >= 0.0) else 0.0
                occ_z = occ_valid * self.area_share
                t_nbr = self.nbr_weights @ self.seen
                phi_w = np.column_stack([
                    self.u_ext_basis * (outside_zone - predicted),
                    self.u_int_basis * (t_nbr - predicted),
                ])
                area_safe = np.maximum(self.area, 1.0)
                phi_a = phi_w / area_safe[:, None]
                y_a = (
                    self.load - 2.0 * self.area - 70.0 * occ_z + stiffness * np.clip(error, -0.25, 0.25)
                ) / area_safe + phi_a @ self.beta

                lam = self.forgetting
                w = 1.0 / ((self.meas_sigma_wm2 ** 2) * max(1, self.nz))
                self.H = lam * self.H + (1.0 - lam) * self.P0_inv + w * (phi_a.T @ phi_a)
                self.b = lam * self.b + (1.0 - lam) * (self.P0_inv @ self.beta0) + w * (phi_a.T @ y_a)
                beta_target = np.clip(np.linalg.solve(self.H, self.b), [0.1, 0.0], [2.5, 2.5])
                step = np.clip(beta_target - self.beta, -0.02, 0.02)
                self.beta = self.beta + step
                self.n_rls_updates += 1

                # Exact flux-conserving transfer into per-zone load so static balance stays continuous.
                self.load = np.clip(
                    self.load - (phi_w @ step) + self.DISTURBANCE_RATE * error * stiffness,
                    -60.0 * self.area,
                    60.0 * self.area,
                )
            else:
                self.load = np.clip(
                    self.load + self.DISTURBANCE_RATE * error * stiffness,
                    -60.0 * self.area,
                    60.0 * self.area,
                )

            # Reconstruct exact net thermal flux (W) driving dT:
            drive_w = coil + conductance * (supply - predicted) + pull_before - tie_before * predicted
            self.gain = np.clip(
                self.gain
                + self.GAIN_RATE
                * error
                * (1.0 + self.gain * (conductance + tie_before))
                * drive_w
                / (drive_w * drive_w + 400.0 ** 2),
                0.35 * self.gain0,
                3.0 * self.gain0,
            )
            self.n_obs += 1

        self.seen = reading.copy()
        return innovation, sensitivity


class HBDRLSPolicy(HeatBalanceDispatchPolicy):
    """Heat-Balance Dispatch enhanced with Geometry ML Prior and AdaptiveRLSObserver."""

    name = "hbd_rls"
    PRIOR_PATH: Path | None = REPO_ROOT / "research" / "models" / "geometry_prior_v1.json"
    USE_PRIOR: bool = True
    USE_RISK_MARGIN: bool = False
    RLS_FORGETTING: float = 0.996
    RLS_MEAS_SIGMA_WM2: float = 8.0

    def __init__(self, building_meta_data, action_spec=None):
        self._rls_ready = False
        super().__init__(building_meta_data, action_spec)
        self.geom: BuildingGeometry = extract_building_geometry(building_meta_data)
        self._prior_preds: dict[str, np.ndarray] | None = None
        if self.USE_PRIOR and self.PRIOR_PATH is not None and Path(self.PRIOR_PATH).exists():
            prior_model = GeometryPriorModel.from_json(self.PRIOR_PATH)
            self._prior_preds = prior_model.predict(self.geom)

        if not self.geom.used_fallback and len(self.geom.zones) == self.nz:
            self.area = self.geom.area_m2.astype(np.float64).copy()
            self._ext_len = self.geom.ext_wall_length_m.astype(np.float64).copy()
            self._int_len = self.geom.int_wall_length_m.astype(np.float64).copy()
            self._nbr_weights = self.geom.neighbor_weights.astype(np.float64).copy()
        else:
            self._ext_len = np.zeros(self.nz, dtype=np.float64)
            self._int_len = np.zeros(self.nz, dtype=np.float64)
            self._nbr_weights = np.zeros((self.nz, self.nz), dtype=np.float64)

        self._rls_ready = True
        self.reset()

    def reset(self):
        super().reset()
        self.applied_ctx: list[tuple[np.ndarray, float]] = []
        self._current_outside: np.ndarray | None = None
        self._current_occ: float = 0.0
        self._current_estimate: np.ndarray | None = None
        if not getattr(self, "_rls_ready", False):
            return
        self.observer = AdaptiveRLSObserver(
            area=self.area,
            ext_len=self._ext_len,
            int_len=self._int_len,
            nbr_weights=self._nbr_weights,
            prior_preds=self._prior_preds if self.USE_PRIOR else None,
            forgetting=self.RLS_FORGETTING,
            meas_sigma_wm2=self.RLS_MEAS_SIGMA_WM2,
        )
        self.gain0 = self.observer.gain0
        self.gain = self.observer.gain
        self.coupling = self.observer.total_tie()
        self.load = self.observer.load
        self.mode_step = self.observer.mode_step
        self.noise = self.observer.noise

    def _outside_per_zone(self, obs: np.ndarray) -> np.ndarray:
        outside_ahu = np.array(
            [
                self._kelvin(obs[c], "outside_air_temperature_sensor", 290.0) if c is not None else 290.0
                for c in self.outside_col
            ],
            dtype=np.float64,
        )
        return outside_ahu[self.zone_ahu]

    def _step_model(self, temperature, record, load):
        if not self._rls_ready:
            return super()._step_model(temperature, record, load)
        outside_zone = self.applied_ctx[-1][0] if self.applied_ctx else self._current_outside
        if outside_zone is None:
            outside_zone = temperature
        mass_temp = self.mass if self.mass is not None else temperature
        return self.observer.predict_step(
            temperature=temperature,
            conductance=record[0],
            supply=record[1],
            coil=record[2],
            load_vec=load,
            mass_temp=mass_temp,
            outside_zone=outside_zone,
        )

    def _mode_load(self, mode):
        if self._rls_ready:
            return self.observer.load + (self.observer.mode_step if mode else 0.0)
        return super()._mode_load(mode)

    def _observe(self, reading):
        if not self._rls_ready:
            return super()._observe(reading)
        self.innovation = None
        self.sensitivity = None
        if len(self.applied) >= 2 and len(self.applied_ctx) >= 2:
            record = self.applied[-2]
            oat_prev, occ_prev = self.applied_ctx[-2]
            changed = len(self.applied) >= 3 and self.applied[-3][3] != record[3]
            innov, sens = self.observer.observe(
                reading=reading,
                conductance=record[0],
                supply=record[1],
                coil=record[2],
                now_flag=bool(record[3]),
                outside_zone=oat_prev,
                changed_mode=changed,
                occ_count=occ_prev,
            )
            self.innovation = innov
            self.sensitivity = sens
        else:
            self.observer.observe(
                reading=reading,
                conductance=np.zeros(self.nz),
                supply=reading,
                coil=np.zeros(self.nz),
                now_flag=True,
                outside_zone=reading,
                changed_mode=False,
            )
        # Keep HeatBalanceDispatchPolicy views synchronized.
        self.mass = self.observer.mass
        self.gain = self.observer.gain
        self.coupling = self.observer.total_tie()
        self.load = self.observer.load
        self.mode_step = self.observer.mode_step
        self.noise = self.observer.noise
        self.seen = reading.copy()

    def _targets(self, obs, estimate, hour, day):
        self._current_estimate = estimate
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        if not self.USE_RISK_MARGIN or not self._rls_ready or not (now and engaged):
            return low, high, now, engaged

        # Apply calibrated one-sided 95% RMS margin only during occupied comfort mode on active zones.
        sigma = np.sqrt(self.observer.rms_sq)
        margin_rls = np.clip(0.035 + 1.645 * sigma, 0.035, 0.35)
        old_margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA * self.noise, self.BASE_MARGIN, self.MAX_MARGIN)
        delta = margin_rls - old_margin
        if self.OCC_ENABLED and not self.sense_dead and not self.day_off and self.leaving and self.released.any():
            active = ~self.released
        else:
            active = np.ones(self.nz, dtype=bool)
        low = np.where(active, np.clip(low + delta, 285.0, self.comfort[1] - 0.1), low)
        high = np.where(active, np.clip(high - delta, low + 0.1, 305.0), high)
        return low, high, now, engaged

    def _dispatch(self, group, temp, low, high, load, mass, outside, water, max_flow, engaged):
        if not self._rls_ready or self._current_estimate is None:
            return super()._dispatch(group, temp, low, high, load, mass, outside, water, max_flow, engaged)

        gain = self.observer.gain[group]
        u_ext, k_mass, u_int = self.observer.conductances()
        tie = u_ext[group] + k_mass[group] + u_int[group]
        t_nbr = (self._nbr_weights @ self._current_estimate)[group]
        pull = load + k_mass[group] * mass + u_ext[group] * outside + u_int[group] * t_nbr

        need_low = (low - temp) / gain + tie * low - pull
        need_high = (high - temp) / gain + tie * high - pull
        floating = (temp + gain * pull) / (1.0 + gain * tie)
        miss_off = np.maximum(low - floating, 0.0) + np.maximum(floating - high, 0.0)
        cost_off = self.COMFORT_W_PER_K * float(miss_off.sum())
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
        p, s, r = self.grid_p, self.grid_s, self.grid_r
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
        coil = np.where(heat, coil, 0.0)
        after = (temp[None, :] + gain[None, :] * (coil + conductance * supply + pull[None, :])) / (
            1.0 + gain[None, :] * (conductance + tie[None, :])
        )
        miss = np.maximum(lo - after, 0.0) + np.maximum(after - hi, 0.0)
        air = conductance.sum(axis=1)
        fan = air / self.AIR_WK * np.maximum(p, self.PRESSURE_FLOOR) / self.FAN_EFFICIENCY * (2.0 - r)
        chiller = air * np.maximum(mixed - supply[:, 0], 0.0) / self.COOLING_COP
        cost = (
            self.ELECTRIC_WEIGHT * (fan + chiller)
            + coil.sum(axis=1)
            + self.COMFORT_W_PER_K * miss.sum(axis=1)
        )
        best = int(np.argmin(cost))
        if cost_off <= cost[best]:
            return off
        return {
            "run": 1,
            "pressure": float(p[best]),
            "setpoint": float(s[best]),
            "recirc": float(r[best]),
            "damper": np.clip(conductance[best] / np.maximum(full[best], 1e-9), self.DAMPER_FLOOR, 1.0),
            "conductance": conductance[best],
            "supply": np.full(group.size, float(supply[best, 0])),
            "coil": coil[best],
            "miss": float(miss[best].sum()),
        }

    def _decide(self, obs):
        obs_arr = np.asarray(obs, dtype=float).reshape(-1)
        self._current_outside = self._outside_per_zone(obs_arr)
        raw_occ = float(obs_arr[self.count_col]) if (self.count_col is not None and not self.sense_dead) else 0.0
        self._current_occ = raw_occ if (np.isfinite(raw_occ) and raw_occ >= 0.0) else 0.0
        action = super()._decide(obs_arr)
        self.applied_ctx.append((self._current_outside.copy(), float(self._current_occ)))
        if len(self.applied_ctx) > 4:
            del self.applied_ctx[0]
        return action

    def experiment_diagnostics(self):
        diag = super().experiment_diagnostics()
        if self._rls_ready:
            diag["rls_beta_ext"] = float(self.observer.beta[0])
            diag["rls_beta_int"] = float(self.observer.beta[1])
            diag["rls_updates"] = float(self.observer.n_rls_updates)
        return diag


class HBDRLSNoPriorPolicy(HBDRLSPolicy):
    """Ablation: AdaptiveRLSObserver without Geometry ML Prior (HBD cold start)."""

    name = "hbd_rls_noprior"
    USE_PRIOR = False
    USE_RISK_MARGIN = False


class HBDRLSFoldB8Policy(HBDRLSPolicy):
    """Strict anti-leakage policy for building_train_8 (dev_fast_5 / dev_full_5)."""

    name = "hbd_rls_prior"
    PRIOR_PATH = REPO_ROOT / "experiments" / "phase3" / "lobo_priors" / "fold_building_train_8.json"
    USE_PRIOR = True
    USE_RISK_MARGIN = False


class HBDRLSRiskFoldB8Policy(HBDRLSFoldB8Policy):
    """Strict anti-leakage policy + calibrated RMS stochastic risk margin."""

    name = "hbd_rls_prior_risk"
    USE_RISK_MARGIN = True


class HBDRLSRiskPolicy(HBDRLSPolicy):
    """Deployment prior + calibrated RMS stochastic risk margin."""

    name = "hbd_rls_risk"
    USE_PRIOR = True
    USE_RISK_MARGIN = True
