"""Mô hình chi phí từ Phase 4 (b2598ab, Apache-2.0)."""
import numpy as np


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
