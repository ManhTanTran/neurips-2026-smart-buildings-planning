"""Bộ quan sát Phase 3 (b2598ab, Apache-2.0) và prior Ridge."""
import numpy as np

from .prior import PREFLUSH_GEOMETRY_PRIOR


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


def geometry_prior(geom):
    spec = PREFLUSH_GEOMETRY_PRIOR
    columns = [geom.feature_names.index(name) for name in spec["feature_names"]]
    x = geom.zone_features[:, columns].astype(np.float64)
    output = {}
    for name, target in spec["targets"].items():
        if target["kind"] != "ridge_linear":
            raise ValueError("Prior R0 phải dùng Ridge tuyến tính.")
        scale = np.maximum(np.asarray(target["scaler_scale"], dtype=np.float64), 1.e-9)
        predicted = ((x - target["scaler_mean"]) / scale) @ target["coef"] + target["intercept"]
        output[name] = np.clip(predicted, *target["clip_bounds"])
    return output
