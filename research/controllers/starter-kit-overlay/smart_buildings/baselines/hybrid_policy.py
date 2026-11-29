"""Metadata-driven, hierarchical HVAC policy for the competition simulator."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

import numpy as np

from smart_buildings.baselines.policy_features import (
    AHUDemandAggregator,
    AHUDemandFeatures,
    TemporalFeatureExtractor,
    ZoneFeatureBatch,
    ZoneFeatureExtractor,
    ZoneTemperatureFeatures,
)


class AHUMode(str, Enum):
    """The mutually exclusive operating mode of one air handler."""

    IDLE = "idle"
    HEATING = "heating"
    COOLING = "cooling"


@dataclass(frozen=True)
class HybridControllerConfig:
    """Fixed rule-controller settings; no learned or fitted parameters."""

    kp: float = 0.5
    ki: float = 0.02
    kd: float = 0.1
    integral_limit: float = 10.0
    zone_damper_full_k: float = 2.0
    reheat_full_k: float = 2.0
    water_reset_full_k: float = 4.0
    aggregation: str = "mean"
    reheat_mode: str = "proportional"
    hysteresis_enabled: bool = True
    hysteresis_on_k: float = 0.25
    hysteresis_off_k: float = 0.1
    mode_switch_margin_k: float = 0.25
    predictive_enabled: bool = False
    prediction_horizon_steps: int = 6

    def __post_init__(self) -> None:
        positive_values = (
            self.integral_limit,
            self.zone_damper_full_k,
            self.reheat_full_k,
            self.water_reset_full_k,
        )
        finite_values = (
            self.kp,
            self.ki,
            self.kd,
            *positive_values,
            self.hysteresis_on_k,
            self.hysteresis_off_k,
            self.mode_switch_margin_k,
        )
        if not all(math.isfinite(value) for value in finite_values):
            raise ValueError("controller parameters must be finite.")
        if self.kp < 0.0 or self.ki < 0.0 or self.kd < 0.0:
            raise ValueError("PID gains must be non-negative.")
        if any(value <= 0.0 for value in positive_values):
            raise ValueError("controller scale parameters must be positive.")
        if self.hysteresis_on_k < self.hysteresis_off_k:
            raise ValueError("hysteresis_on_k must be >= hysteresis_off_k.")
        if self.hysteresis_off_k < 0.0 or self.mode_switch_margin_k < 0.0:
            raise ValueError("hysteresis thresholds must be non-negative.")
        if self.aggregation not in {"mean", "max", "p90"}:
            raise ValueError("aggregation must be one of: mean, max, p90.")
        if self.reheat_mode not in {"proportional", "binary"}:
            raise ValueError("reheat_mode must be 'proportional' or 'binary'.")
        if (
            isinstance(self.prediction_horizon_steps, bool)
            or not isinstance(self.prediction_horizon_steps, int)
            or self.prediction_horizon_steps <= 0
        ):
            raise ValueError("prediction_horizon_steps must be a positive integer.")


@dataclass
class _AHUState:
    mode: AHUMode = AHUMode.IDLE
    integral: float = 0.0
    previous_error: float = 0.0


@dataclass(frozen=True)
class _ActionRange:
    native_min: float
    native_max: float
    normalized_min: float
    normalized_max: float


_ID_SUFFIX = re.compile(r"(\d+)$")
_ZONE_REF = re.compile(r"^(?:room|VAV)_(\d+)$")
_OUTSIDE_AIR_AHU = re.compile(r"(?:ahs_)?ahu_(\d+)$")
_ECON_K_PER_PA = 0.00322
_MIN_FAN_PRESSURE_PA = 200.0


def _numeric_id(value: str) -> int:
    match = _ID_SUFFIX.search(value)
    if match is None:
        raise ValueError(f"expected a numeric device suffix in {value!r}.")
    return int(match.group(1))


class HybridHVACPolicy:
    """Hierarchical AHU/VAV/HWS controller with dynamic metadata mappings.

    AHUs select exactly one of heating, cooling, or idle from aggregated zone
    error. Each VAV then follows its own zone demand; the water loop runs only
    when at least one AHU is in heating mode. All vector positions and native
    action ranges come from the evaluator's runtime metadata.
    """

    def __init__(
        self,
        building_meta_data: Mapping[str, Any],
        action_spec: Mapping[str, Any],
        config: HybridControllerConfig | None = None,
    ) -> None:
        if not isinstance(building_meta_data, Mapping):
            raise ValueError("building_meta_data must be a mapping.")
        if not isinstance(action_spec, Mapping):
            raise ValueError("action_spec must be a mapping.")

        self.config = config or HybridControllerConfig()
        self._zone_extractor = ZoneFeatureExtractor(building_meta_data)
        self._ahu_aggregator = AHUDemandAggregator(
            building_meta_data.get("ahu_zone_assignments")
        )
        self._temporal_extractor = TemporalFeatureExtractor(building_meta_data)
        self._zone_ids = self._zone_extractor.zone_ids
        self._ahu_ids = tuple(
            sorted(self._ahu_aggregator.ahu_ids, key=_numeric_id)
        )
        self._zone_to_ahu = self._build_zone_to_ahu(
            building_meta_data["ahu_zone_assignments"]
        )
        if set(self._zone_to_ahu) != set(self._zone_ids):
            raise ValueError("AHU assignments must cover every observed VAV exactly once.")

        self._n_continuous = self._space_size(action_spec, "continuous_action")
        self._n_discrete = self._space_size(action_spec, "discrete_action")
        self._continuous_low = self._space_bounds(
            action_spec, "continuous_action", "low"
        )
        self._continuous_high = self._space_bounds(
            action_spec, "continuous_action", "high"
        )
        self._discrete_low = self._space_bounds(action_spec, "discrete_action", "low")
        self._discrete_high = self._space_bounds(action_spec, "discrete_action", "high")
        if int(building_meta_data.get("n_continuous_action", -1)) != self._n_continuous:
            raise ValueError("n_continuous_action does not match action_spec.")
        if int(building_meta_data.get("n_discrete_action", -1)) != self._n_discrete:
            raise ValueError("n_discrete_action does not match action_spec.")

        self._temp_indices = self._index_list(building_meta_data, "temp_indices")
        self._pressure_indices = self._index_list(
            building_meta_data, "pressure_indices"
        )
        self._water_indices = self._index_list(building_meta_data, "water_indices")
        self._recirculation_indices = self._index_list(
            building_meta_data, "recirculation_indices"
        )
        self._zone_action_indices = self._validate_zone_action_indices(
            building_meta_data.get("zone_action_indices")
        )
        self._validate_action_layout()
        self._action_ranges = self._read_action_ranges(
            building_meta_data.get("action_normalization_metadata")
        )
        self._ahu_action_fields = {
            ahu_id: {
                "temperature": f"{ahu_id}_supply_air_temperature_setpoint",
                "pressure": f"{ahu_id}_supply_air_static_pressure_setpoint",
                "recirculation": f"{ahu_id}_recirculation_percentage_command",
            }
            for ahu_id in self._ahu_ids
        }
        self._water_action_fields = {
            "temperature": "supply_water_temperature_setpoint",
            "pressure": "differential_pressure_setpoint",
        }
        for fields in self._ahu_action_fields.values():
            for field_name in fields.values():
                if field_name not in self._action_ranges:
                    raise ValueError(
                        f"missing action normalization metadata for {field_name!r}."
                    )
        for field_name in self._water_action_fields.values():
            if field_name not in self._action_ranges:
                raise ValueError(
                    f"missing action normalization metadata for {field_name!r}."
                )
        for field_name in (
            "supply_air_damper_percentage_command",
            "reheat_valve_percentage_command",
        ):
            if field_name not in self._action_ranges:
                raise ValueError(
                    f"missing action normalization metadata for {field_name!r}."
                )

        self._states: dict[str, _AHUState] = {}
        self._previous_zone_temperatures: dict[str, float] = {}
        self.reset()

    @staticmethod
    def _space_size(action_spec: Mapping[str, Any], key: str) -> int:
        try:
            shape = tuple(action_spec[key].shape)
        except (KeyError, AttributeError, TypeError) as exc:
            raise ValueError(f"action_spec needs a {key!r} with a shape.") from exc
        if len(shape) != 1 or isinstance(shape[0], bool) or shape[0] < 0:
            raise ValueError(f"{key} must be a one-dimensional action space.")
        return int(shape[0])

    @staticmethod
    def _space_bounds(
        action_spec: Mapping[str, Any],
        key: str,
        bound_name: str,
    ) -> np.ndarray:
        try:
            space = action_spec[key]
            bounds = np.asarray(getattr(space, bound_name), dtype=float)
        except (KeyError, AttributeError, TypeError, ValueError) as exc:
            raise ValueError(f"action_spec needs {key}.{bound_name} bounds.") from exc
        if bounds.ndim != 1 or bounds.shape != tuple(space.shape):
            raise ValueError(f"{key}.{bound_name} must match its action shape.")
        if not np.all(np.isfinite(bounds)):
            raise ValueError(f"{key}.{bound_name} must contain finite values.")
        return bounds

    @staticmethod
    def _index_list(metadata: Mapping[str, Any], key: str) -> tuple[int, ...]:
        raw = metadata.get(key)
        if isinstance(raw, (str, bytes)):
            raise ValueError(f"{key} must be a sequence of action indices.")
        try:
            raw_indices = tuple(raw)
        except TypeError as exc:
            raise ValueError(f"{key} must be a sequence of integer indices.") from exc
        if any(
            isinstance(index, (bool, np.bool_))
            or not isinstance(index, (int, np.integer))
            for index in raw_indices
        ):
            raise ValueError(f"{key} must contain integer indices.")
        indices = tuple(int(index) for index in raw_indices)
        if len(set(indices)) != len(indices):
            raise ValueError(f"{key} contains duplicate action indices.")
        return indices

    @staticmethod
    def _build_zone_to_ahu(
        assignments: Mapping[str, Any],
    ) -> dict[str, str]:
        zone_to_ahu: dict[str, str] = {}
        for ahu_id, zone_refs in assignments.items():
            for zone_ref in zone_refs:
                if not isinstance(zone_ref, str):
                    raise ValueError("AHU zone references must be strings.")
                match = _ZONE_REF.fullmatch(zone_ref)
                if match is None:
                    raise ValueError(f"unsupported AHU zone reference {zone_ref!r}.")
                vav_id = f"VAV_{int(match.group(1))}"
                if vav_id in zone_to_ahu:
                    raise ValueError(f"zone {vav_id!r} is assigned more than once.")
                zone_to_ahu[vav_id] = ahu_id
        return zone_to_ahu

    def _validate_zone_action_indices(
        self,
        raw_indices: Any,
    ) -> dict[str, dict[str, int]]:
        if not isinstance(raw_indices, Mapping):
            raise ValueError("zone_action_indices must be a mapping.")
        if set(raw_indices) != set(self._zone_ids):
            raise ValueError("zone_action_indices must cover every observed VAV.")
        expected_fields = {
            "supply_air_damper_percentage_command",
            "reheat_valve_percentage_command",
        }
        result: dict[str, dict[str, int]] = {}
        for zone_id in self._zone_ids:
            zone_indices = raw_indices[zone_id]
            if not isinstance(zone_indices, Mapping) or set(zone_indices) != expected_fields:
                raise ValueError(
                    f"{zone_id} must map damper and reheat action indices."
                )
            result[zone_id] = {
                field_name: int(zone_indices[field_name])
                for field_name in expected_fields
            }
        return result

    def _validate_action_layout(self) -> None:
        ahu_count = len(self._ahu_ids)
        if len(self._temp_indices) != ahu_count:
            raise ValueError("temp_indices must contain one slot per AHU.")
        if len(self._pressure_indices) != ahu_count + 1:
            raise ValueError("pressure_indices must cover AHUs and the water loop.")
        if len(self._water_indices) != 1:
            raise ValueError("water_indices must contain one supply-water slot.")
        if len(self._recirculation_indices) != ahu_count:
            raise ValueError("recirculation_indices must contain one slot per AHU.")
        if self._n_discrete != ahu_count + 1:
            raise ValueError("discrete_action must have one slot per AHU plus HWS.")

        all_continuous = [
            *self._temp_indices,
            *self._pressure_indices,
            *self._water_indices,
            *self._recirculation_indices,
            *(
                index
                for zone_indices in self._zone_action_indices.values()
                for index in zone_indices.values()
            ),
        ]
        if len(all_continuous) != self._n_continuous:
            raise ValueError("continuous action metadata has missing or extra slots.")
        if len(set(all_continuous)) != self._n_continuous:
            raise ValueError("continuous action metadata contains duplicate slots.")
        if set(all_continuous) != set(range(self._n_continuous)):
            raise ValueError("continuous action metadata has an unassigned slot.")

    @staticmethod
    def _read_action_ranges(raw_ranges: Any) -> dict[str, _ActionRange]:
        if not isinstance(raw_ranges, Mapping):
            raise ValueError("action_normalization_metadata must be a mapping.")
        ranges: dict[str, _ActionRange] = {}
        for field_name, raw in raw_ranges.items():
            if not isinstance(raw, Mapping):
                raise ValueError(
                    f"action normalization metadata for {field_name!r} must be a mapping."
                )
            try:
                action_range = _ActionRange(
                    native_min=float(raw["min_native_value"]),
                    native_max=float(raw["max_native_value"]),
                    normalized_min=float(raw["min_normalized_value"]),
                    normalized_max=float(raw["max_normalized_value"]),
                )
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"incomplete action normalization metadata for {field_name!r}."
                ) from exc
            values = (
                action_range.native_min,
                action_range.native_max,
                action_range.normalized_min,
                action_range.normalized_max,
            )
            if (
                not all(math.isfinite(value) for value in values)
                or action_range.native_max <= action_range.native_min
                or action_range.normalized_max <= action_range.normalized_min
            ):
                raise ValueError(f"invalid action range for {field_name!r}.")
            ranges[str(field_name)] = action_range
        return ranges

    def _normalize_action(self, field_name: str, native_value: float) -> float:
        action_range = self._action_ranges[field_name]
        if not math.isfinite(native_value):
            raise ValueError(f"native action for {field_name!r} is not finite.")
        fraction = (native_value - action_range.native_min) / (
            action_range.native_max - action_range.native_min
        )
        normalized = action_range.normalized_min + fraction * (
            action_range.normalized_max - action_range.normalized_min
        )
        return float(
            np.clip(
                normalized,
                action_range.normalized_min,
                action_range.normalized_max,
            )
        )

    def _denormalize_action(self, field_name: str, normalized_value: float) -> float:
        action_range = self._action_ranges[field_name]
        fraction = (normalized_value - action_range.normalized_min) / (
            action_range.normalized_max - action_range.normalized_min
        )
        return action_range.native_min + fraction * (
            action_range.native_max - action_range.native_min
        )

    @property
    def name(self) -> str:
        return "hybrid"

    @property
    def modes(self) -> dict[str, AHUMode]:
        """Current per-AHU operating modes, exposed as a copy for diagnostics."""
        return {ahu_id: state.mode for ahu_id, state in self._states.items()}

    def reset(self) -> None:
        """Reset mode, PID, zone-trend, and temporal history for a new episode."""
        self._states = {ahu_id: _AHUState() for ahu_id in self._ahu_ids}
        self._previous_zone_temperatures = {}
        self._temporal_extractor.reset()

    def _effective_zone_features(
        self,
        features: ZoneFeatureBatch,
        comfort_mode_soon: float | None,
    ) -> ZoneFeatureBatch:
        current_temperatures = {
            zone.vav_id: zone.zone_temperature_kelvin for zone in features.zones
        }
        soon = comfort_mode_soon is not None and comfort_mode_soon >= 0.5
        use_prediction = self.config.predictive_enabled and soon
        effective_zones: list[ZoneTemperatureFeatures] = []
        for zone in features.zones:
            previous = self._previous_zone_temperatures.get(zone.vav_id)
            if use_prediction and previous is not None:
                trend = zone.zone_temperature_kelvin - previous
                predicted_temperature = (
                    zone.zone_temperature_kelvin
                    + trend * self.config.prediction_horizon_steps
                )
                predicted_heating_error = max(
                    0.0, zone.heating_setpoint_kelvin - predicted_temperature
                )
                predicted_cooling_error = max(
                    0.0, predicted_temperature - zone.cooling_setpoint_kelvin
                )
                heating_error = max(
                    zone.heating_error_kelvin, predicted_heating_error
                )
                cooling_error = max(
                    zone.cooling_error_kelvin, predicted_cooling_error
                )
                zone = replace(
                    zone,
                    heating_error_kelvin=heating_error,
                    cooling_error_kelvin=cooling_error,
                )
            effective_zones.append(zone)
        self._previous_zone_temperatures = current_temperatures
        return replace(features, zones=tuple(effective_zones))

    def _demand_value(self, demand: AHUDemandFeatures, mode: AHUMode) -> float:
        if mode is AHUMode.HEATING:
            prefix = "heating"
        else:
            prefix = "cooling"
        return float(getattr(demand, f"{prefix}_error_{self.config.aggregation}_kelvin"))

    def _select_mode(
        self,
        previous_mode: AHUMode,
        heating_demand: float,
        cooling_demand: float,
    ) -> AHUMode:
        if not self.config.hysteresis_enabled:
            if max(heating_demand, cooling_demand) <= 0.0:
                return AHUMode.IDLE
            return (
                AHUMode.HEATING
                if heating_demand >= cooling_demand
                else AHUMode.COOLING
            )

        on_threshold = self.config.hysteresis_on_k
        off_threshold = self.config.hysteresis_off_k
        if previous_mode is AHUMode.IDLE:
            if max(heating_demand, cooling_demand) <= on_threshold:
                return AHUMode.IDLE
            return (
                AHUMode.HEATING
                if heating_demand >= cooling_demand
                else AHUMode.COOLING
            )

        current_demand = (
            heating_demand
            if previous_mode is AHUMode.HEATING
            else cooling_demand
        )
        opposite_demand = (
            cooling_demand
            if previous_mode is AHUMode.HEATING
            else heating_demand
        )
        opposite_mode = (
            AHUMode.COOLING
            if previous_mode is AHUMode.HEATING
            else AHUMode.HEATING
        )
        if (
            opposite_demand > on_threshold
            and opposite_demand > current_demand + self.config.mode_switch_margin_k
        ):
            return opposite_mode
        if current_demand > off_threshold:
            return previous_mode
        if opposite_demand > on_threshold:
            return opposite_mode
        return AHUMode.IDLE

    def _control_effort(self, ahu_id: str, error: float, mode: AHUMode) -> float:
        state = self._states[ahu_id]
        if mode is AHUMode.IDLE:
            state.integral *= 0.5
            state.previous_error = 0.0
            return 0.0
        if mode is not state.mode:
            state.integral = 0.0
            state.previous_error = 0.0
        state.integral = float(
            np.clip(
                state.integral + error,
                -self.config.integral_limit,
                self.config.integral_limit,
            )
        )
        derivative = error - state.previous_error
        state.previous_error = error
        return float(
            np.clip(
                self.config.kp * error
                + self.config.ki * state.integral
                + self.config.kd * derivative,
                -1.0,
                1.0,
            )
        )

    def _command_recirculation(
        self,
        ahu_id: str,
        mode: AHUMode,
        pressure_native: float,
        supply_temperature_native: float,
        zone_features: Mapping[str, ZoneTemperatureFeatures],
        outside_air_kelvin: float | None,
    ) -> float:
        field_name = self._ahu_action_fields[ahu_id]["recirculation"]
        action_range = self._action_ranges[field_name]
        native_recirculation = action_range.native_max
        if mode is not AHUMode.COOLING or outside_air_kelvin is None:
            return self._normalize_action(field_name, native_recirculation)

        vav_ids = [
            vav_id
            for vav_id, assigned_ahu in self._zone_to_ahu.items()
            if assigned_ahu == ahu_id
        ]
        if not vav_ids:
            return self._normalize_action(field_name, native_recirculation)
        return_temperature = float(
            np.mean([zone_features[vav_id].zone_temperature_kelvin for vav_id in vav_ids])
        )
        if not math.isfinite(return_temperature) or outside_air_kelvin >= return_temperature:
            return self._normalize_action(field_name, native_recirculation)

        pressure_advantage = max(_MIN_FAN_PRESSURE_PA, pressure_native)
        break_even_temperature = pressure_advantage * _ECON_K_PER_PA
        temperature_difference = return_temperature - outside_air_kelvin
        if temperature_difference <= break_even_temperature:
            return self._normalize_action(field_name, native_recirculation)

        heating_setpoints = [
            zone_features[vav_id].heating_setpoint_kelvin for vav_id in vav_ids
        ]
        supply_target = max(supply_temperature_native, min(heating_setpoints))
        if return_temperature <= supply_target:
            return self._normalize_action(field_name, native_recirculation)

        outside_fraction = (return_temperature - supply_target) / temperature_difference
        native_recirculation = float(
            np.clip(
                1.0 - outside_fraction,
                action_range.native_min,
                action_range.native_max,
            )
        )
        return self._normalize_action(field_name, native_recirculation)

    def _command_zone_actions(
        self,
        continuous: np.ndarray,
        zone_features: Mapping[str, ZoneTemperatureFeatures],
        modes: Mapping[str, AHUMode],
    ) -> None:
        damper_field = "supply_air_damper_percentage_command"
        reheat_field = "reheat_valve_percentage_command"
        for vav_id in self._zone_ids:
            zone = zone_features[vav_id]
            mode = modes[self._zone_to_ahu[vav_id]]
            if mode is AHUMode.HEATING:
                selected_demand = zone.heating_error_kelvin
            elif mode is AHUMode.COOLING:
                selected_demand = zone.cooling_error_kelvin
            else:
                selected_demand = 0.0

            damper_fraction = float(
                np.clip(
                    selected_demand / self.config.zone_damper_full_k,
                    0.0,
                    1.0,
                )
            )
            if mode is AHUMode.HEATING and zone.heating_error_kelvin > 0.0:
                if self.config.reheat_mode == "binary":
                    reheat_fraction = 1.0
                else:
                    reheat_fraction = float(
                        np.clip(
                            zone.heating_error_kelvin / self.config.reheat_full_k,
                            0.0,
                            1.0,
                        )
                    )
            else:
                reheat_fraction = 0.0

            action_indices = self._zone_action_indices[vav_id]
            continuous[action_indices[damper_field]] = self._normalize_action(
                damper_field,
                self._action_ranges[damper_field].native_min
                + damper_fraction
                * (
                    self._action_ranges[damper_field].native_max
                    - self._action_ranges[damper_field].native_min
                ),
            )
            continuous[action_indices[reheat_field]] = self._normalize_action(
                reheat_field,
                self._action_ranges[reheat_field].native_min
                + reheat_fraction
                * (
                    self._action_ranges[reheat_field].native_max
                    - self._action_ranges[reheat_field].native_min
                ),
            )

    def get_action(self, observation: Any) -> dict[str, np.ndarray]:
        """Return one validated continuous/discrete action pair."""
        temporal = self._temporal_extractor.extract(observation)
        zone_batch = self._zone_extractor.extract(observation)
        effective_batch = self._effective_zone_features(
            zone_batch, temporal.comfort_mode_soon
        )
        zone_features = {zone.vav_id: zone for zone in effective_batch.zones}
        demands = {
            demand.ahu_id: demand
            for demand in self._ahu_aggregator.aggregate(effective_batch)
        }
        outside_air_by_number = {
            _numeric_id(sensor.ahu_id): sensor.kelvin
            for sensor in temporal.outdoor_air_by_ahu
            if _OUTSIDE_AIR_AHU.fullmatch(sensor.ahu_id)
        }

        continuous = np.zeros(self._n_continuous, dtype=np.float32)
        discrete = np.zeros(self._n_discrete, dtype=np.int32)
        selected_modes: dict[str, AHUMode] = {}
        efforts: dict[str, float] = {}

        for index, ahu_id in enumerate(self._ahu_ids):
            demand = demands[ahu_id]
            heating_demand = self._demand_value(demand, AHUMode.HEATING)
            cooling_demand = self._demand_value(demand, AHUMode.COOLING)
            state = self._states[ahu_id]
            previous_mode = state.mode
            mode = self._select_mode(previous_mode, heating_demand, cooling_demand)
            error = (
                heating_demand
                if mode is AHUMode.HEATING
                else -cooling_demand
                if mode is AHUMode.COOLING
                else 0.0
            )
            effort = self._control_effort(ahu_id, error, mode)
            state.mode = mode
            selected_modes[ahu_id] = mode
            efforts[ahu_id] = effort
            active = mode is not AHUMode.IDLE
            discrete[index] = int(active)

            temperature_field = self._ahu_action_fields[ahu_id]["temperature"]
            temperature_range = self._action_ranges[temperature_field]
            temperature_fraction = (effort + 1.0) * 0.5 if active else 0.0
            supply_temperature_native = temperature_range.native_min + (
                temperature_fraction
                * (temperature_range.native_max - temperature_range.native_min)
            )
            if mode is AHUMode.COOLING:
                vav_ids = [
                    vav_id
                    for vav_id, assigned_ahu in self._zone_to_ahu.items()
                    if assigned_ahu == ahu_id
                ]
                if vav_ids:
                    lowest_heating_setpoint = min(
                        zone_features[vav_id].heating_setpoint_kelvin
                        for vav_id in vav_ids
                    )
                    supply_temperature_native = max(
                        supply_temperature_native,
                        lowest_heating_setpoint,
                    )
            supply_temperature_native = float(
                np.clip(
                    supply_temperature_native,
                    temperature_range.native_min,
                    temperature_range.native_max,
                )
            )
            continuous[self._temp_indices[index]] = self._normalize_action(
                temperature_field, supply_temperature_native
            )

            pressure_field = self._ahu_action_fields[ahu_id]["pressure"]
            pressure_range = self._action_ranges[pressure_field]
            pressure_fraction = abs(effort) if active else 0.0
            pressure_native = pressure_range.native_min + pressure_fraction * (
                pressure_range.native_max - pressure_range.native_min
            )
            continuous[self._pressure_indices[index]] = self._normalize_action(
                pressure_field, pressure_native
            )
            continuous[self._recirculation_indices[index]] = (
                self._command_recirculation(
                    ahu_id=ahu_id,
                    mode=mode,
                    pressure_native=pressure_native,
                    supply_temperature_native=supply_temperature_native,
                    zone_features=zone_features,
                    outside_air_kelvin=outside_air_by_number.get(_numeric_id(ahu_id)),
                )
            )

        self._command_zone_actions(continuous, zone_features, selected_modes)

        any_heating = any(mode is AHUMode.HEATING for mode in selected_modes.values())
        water_temperature_field = self._water_action_fields["temperature"]
        water_temperature_range = self._action_ranges[water_temperature_field]
        if any_heating:
            heating_shortfalls = [
                zone.heating_error_kelvin for zone in effective_batch.zones
            ]
            demand_fraction = min(
                1.0,
                float(np.mean(heating_shortfalls)) / self.config.water_reset_full_k,
            )
            heating_efforts = [
                max(0.0, efforts[ahu_id])
                for ahu_id, mode in selected_modes.items()
                if mode is AHUMode.HEATING
            ]
            saturation_fraction = (
                float(np.quantile(heating_efforts, 0.25))
                if heating_efforts
                else 0.0
            )
            water_fraction = float(
                np.clip(max(demand_fraction, saturation_fraction), 0.0, 1.0)
            )
            water_temperature_native = water_temperature_range.native_min + (
                water_fraction
                * (water_temperature_range.native_max - water_temperature_range.native_min)
            )
            discrete[len(self._ahu_ids)] = 1
            water_pressure_native = self._action_ranges[
                self._water_action_fields["pressure"]
            ].native_max
        else:
            water_temperature_native = water_temperature_range.native_min
            water_pressure_native = self._action_ranges[
                self._water_action_fields["pressure"]
            ].native_min
            discrete[len(self._ahu_ids)] = 0

        continuous[self._water_indices[0]] = self._normalize_action(
            water_temperature_field, water_temperature_native
        )
        water_pressure_field = self._water_action_fields["pressure"]
        continuous[self._pressure_indices[-1]] = self._normalize_action(
            water_pressure_field, water_pressure_native
        )

        if not np.all(np.isfinite(continuous)):
            raise ValueError("hybrid controller produced a non-finite continuous action.")
        continuous = np.clip(
            continuous,
            self._continuous_low,
            self._continuous_high,
        ).astype(np.float32)
        discrete = np.clip(
            discrete,
            self._discrete_low,
            self._discrete_high,
        ).astype(np.int32)
        return {"continuous_action": continuous, "discrete_action": discrete}

