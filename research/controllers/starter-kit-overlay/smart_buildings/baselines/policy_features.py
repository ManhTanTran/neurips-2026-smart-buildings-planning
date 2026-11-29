"""Metadata-driven access to fields in the flat policy observation."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pytz


class FeatureInputError(ValueError):
    """Raised when feature extraction or aggregation inputs are invalid."""


class ObservationFieldError(FeatureInputError):
    """Raised when observation metadata or a requested value is invalid."""


class ZoneAssignmentError(FeatureInputError):
    """Raised when AHU-to-zone assignments do not match extracted zones."""


class ObservationFieldMap:
    """Resolve observation field names against the runtime metadata order.

    The starter kit supplies ``observation_field_names`` for each building.
    This class keeps that order as the only source of vector indices. A missing
    required field raises :class:`ObservationFieldError`; a missing optional
    field resolves to ``None`` when ``required=False``.

    ``value`` checks the observation shape and rejects a non-finite value for
    the requested field. Non-finite values in unrelated fields are left alone,
    so callers only validate the inputs their feature actually uses.
    """

    def __init__(self, building_meta_data: Mapping[str, Any]) -> None:
        if not isinstance(building_meta_data, Mapping):
            raise ObservationFieldError("building_meta_data must be a mapping.")

        try:
            raw_names = building_meta_data["observation_field_names"]
        except KeyError as exc:
            raise ObservationFieldError(
                "building_meta_data is missing 'observation_field_names'."
            ) from exc

        if isinstance(raw_names, (str, bytes)):
            raise ObservationFieldError(
                "observation_field_names must be a sequence of field names."
            )
        try:
            field_names = tuple(raw_names)
        except TypeError as exc:
            raise ObservationFieldError(
                "observation_field_names must be an iterable of field names."
            ) from exc

        if not field_names:
            raise ObservationFieldError("observation_field_names cannot be empty.")

        invalid_names = [
            name
            for name in field_names
            if not isinstance(name, str) or not name.strip()
        ]
        if invalid_names:
            raise ObservationFieldError(
                "observation_field_names contains a non-string or empty field name."
            )

        seen: set[str] = set()
        duplicates: list[str] = []
        for name in field_names:
            if name in seen:
                duplicates.append(name)
            seen.add(name)
        if duplicates:
            duplicate_list = ", ".join(repr(name) for name in dict.fromkeys(duplicates))
            raise ObservationFieldError(
                "observation_field_names contains duplicate field names: "
                f"{duplicate_list}."
            )

        self._field_names = field_names
        self._index_by_name = {
            field_name: index for index, field_name in enumerate(field_names)
        }

    @property
    def field_names(self) -> tuple[str, ...]:
        """Return the field names in the exact runtime vector order."""
        return self._field_names

    def index(self, field_name: str, *, required: bool = True) -> int | None:
        """Return a field's runtime observation index.

        Args:
            field_name: Exact name from ``observation_field_names``.
            required: If false, return ``None`` when the field is unavailable.

        Raises:
            ObservationFieldError: If the name is invalid or a required field
                is absent from the building's runtime schema.
        """
        if not isinstance(field_name, str) or not field_name.strip():
            raise ObservationFieldError("field_name must be a non-empty string.")

        index = self._index_by_name.get(field_name)
        if index is None and required:
            raise ObservationFieldError(
                f"required observation field {field_name!r} is missing from "
                "observation_field_names."
            )
        return index

    def value(
        self,
        observation: Any,
        field_name: str,
        *,
        required: bool = True,
    ) -> float | None:
        """Read a named scalar from one flat observation vector.

        An optional field that is absent returns ``None`` without inspecting
        the vector. For a present field, the vector must be one-dimensional and
        exactly as long as the metadata field list. The requested scalar must
        be finite; callers receive a descriptive error instead of NaN/Inf.
        """
        index = self.index(field_name, required=required)
        if index is None:
            return None

        try:
            values = np.asarray(observation)
        except (TypeError, ValueError) as exc:
            raise ObservationFieldError(
                f"observation cannot be converted to a vector for field {field_name!r}."
            ) from exc

        if values.ndim != 1 or values.shape[0] != len(self._field_names):
            raise ObservationFieldError(
                "observation shape must be one-dimensional with length "
                f"{len(self._field_names)}; got {values.shape} while reading "
                f"field {field_name!r}."
            )

        try:
            value = float(values[index])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ObservationFieldError(
                f"observation field {field_name!r} at index {index} "
                "is not a scalar number."
            ) from exc

        if not np.isfinite(value):
            raise ObservationFieldError(
                f"observation value for field {field_name!r} must be finite; "
                f"got {value}."
            )
        return value


@dataclass(frozen=True)
class ZoneTemperatureFeatures:
    """Temperature state and comfort-band errors for one VAV zone.

    ``*_normalized`` values are copied from the simulator observation and may
    equal Kelvin when the source field uses identity normalization. ``*_kelvin``
    values are converted with the matching runtime normalization metadata.
    ``airflow_capacity_weight`` is the denormalized VAV flowrate setpoint, used
    only as a relative capacity weight when aggregating across zones.
    """

    vav_id: str
    zone_temperature_normalized: float
    heating_setpoint_normalized: float
    cooling_setpoint_normalized: float
    zone_temperature_kelvin: float
    heating_setpoint_kelvin: float
    cooling_setpoint_kelvin: float
    heating_error_kelvin: float
    cooling_error_kelvin: float
    heating_error_normalized: float
    cooling_error_normalized: float
    deadband_distance_kelvin: float
    deadband_distance_normalized: float
    is_in_deadband: bool
    airflow_capacity_weight: float | None


@dataclass(frozen=True)
class ZoneFeatureBatch:
    """Per-zone features plus building-level occupancy/comfort context.

    ``num_occupants_normalized`` stays in observation space: the policy metadata
    does not expose the simulator constant needed to recover an occupant count.
    """

    zones: tuple[ZoneTemperatureFeatures, ...]
    num_occupants_normalized: float | None
    comfort_mode_now: float | None
    comfort_mode_soon: float | None

    @property
    def comfort_urgent(self) -> bool | None:
        """Return whether comfort mode is active now or within the next hour.

        The flags are binary values added by the environment. If neither flag
        is present, urgency is unknown; a single false flag is also insufficient
        to conclude that both current and upcoming comfort are inactive.
        """
        return _comfort_urgency(self.comfort_mode_now, self.comfort_mode_soon)


@dataclass(frozen=True)
class _ZoneFieldSpec:
    vav_id: str
    temperature_field: str
    heating_setpoint_field: str
    cooling_setpoint_field: str
    airflow_capacity_field: str
    temperature_normalization: tuple[float, float]
    heating_normalization: tuple[float, float]
    cooling_normalization: tuple[float, float]
    airflow_normalization: tuple[float, float] | None


_ZONE_TEMPERATURE_FIELD = re.compile(r"^(VAV_\d+)_zone_air_temperature_sensor$")
_DEVICE_FIELD = re.compile(
    r"^(?:VAV_\d+|(?:ahs_)?ahu_\d+)_(?P<field_name>.+)$"
)
_ZONE_REFERENCE = re.compile(r"^(?:room|VAV)_(?P<zone_number>\d+)$")
_CYCLIC_TIME_FIELD = re.compile(
    r"^(?P<group>hod|dow)_(?P<component>sin|cos)_(?P<phase_index>\d+)$"
)
_OUTSIDE_AIR_FIELD = re.compile(
    r"^(?P<ahu_id>(?:ahs_)?ahu_\d+)_outside_air_temperature_sensor$"
)


def _comfort_urgency(now: float | None, soon: float | None) -> bool | None:
    flags = (now, soon)
    if any(value is not None and value != 0.0 for value in flags):
        return True
    if all(value is not None for value in flags):
        return False
    return None


def _normalization_parameters(
    field_name: str,
    metadata: Mapping[str, Any],
) -> tuple[float, float]:
    """Read ``(mean, std)`` using the same field key as the starter normalizer.

    Per-VAV names carry a device prefix in ``observation_field_names``, while
    the starter kit's normalization metadata is keyed by the device-independent
    field name. If a field has no normalization entry, the starter normalizer
    leaves it unchanged (mean 0, standard deviation 1).
    """
    match = _DEVICE_FIELD.fullmatch(field_name)
    normalization_key = match.group("field_name") if match else field_name
    stats = metadata.get(normalization_key)
    if stats is None:
        return 0.0, 1.0
    if not isinstance(stats, Mapping):
        raise ObservationFieldError(
            f"normalization metadata for {normalization_key!r} must be a mapping."
        )

    try:
        mean = float(stats["sample_mean"])
        if "sample_std" in stats:
            std = float(stats["sample_std"])
        else:
            std = math.sqrt(float(stats["sample_variance"]))
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ObservationFieldError(
            f"normalization metadata for {normalization_key!r} needs a finite "
            "sample_mean and sample_std or sample_variance."
        ) from exc

    if not math.isfinite(mean) or not math.isfinite(std) or std < 0.0:
        raise ObservationFieldError(
            f"normalization metadata for {normalization_key!r} has invalid "
            "sample_mean or non-negative sample_std."
        )
    return mean, std


@dataclass(frozen=True)
class CyclicTimePair:
    """One simulator-provided sine/cosine pair for a local time phase."""

    phase_index: int
    sine: float
    cosine: float


@dataclass(frozen=True)
class OutdoorAirTemperatureFeature:
    """Normalized and Kelvin values for one AHU's outdoor-air sensor."""

    ahu_id: str
    normalized_value: float
    kelvin: float


@dataclass(frozen=True)
class TemporalFeatures:
    """Temporal and weather context present in one policy observation."""

    hour_of_day: tuple[CyclicTimePair, ...]
    day_of_week: tuple[CyclicTimePair, ...]
    comfort_mode_now: float | None
    comfort_mode_soon: float | None
    comfort_urgent: bool | None
    outdoor_air_by_ahu: tuple[OutdoorAirTemperatureFeature, ...]
    outside_air_temperature_kelvin: float | None
    outside_air_temperature_delta_kelvin: float | None


class TemporalFeatureExtractor:
    """Extract optional cyclic time, comfort, and outdoor-air features.

    The simulator's cyclic time signals already encode local time. The timezone
    and schedule values are validated as runtime metadata but are not emitted
    as model features. Outdoor-air trends use only consecutive observations
    passed to this instance; call :meth:`reset` between episodes.
    """

    def __init__(self, building_meta_data: Mapping[str, Any]) -> None:
        self._field_map = ObservationFieldMap(building_meta_data)
        normalization_metadata = building_meta_data.get(
            "observation_normalization_metadata"
        )
        if not isinstance(normalization_metadata, Mapping):
            raise ObservationFieldError(
                "building_meta_data must include mapping-valued "
                "'observation_normalization_metadata'."
            )

        self._validate_schedule_metadata(building_meta_data)
        self._time_pairs = self._discover_time_pairs()
        self._comfort_fields = (
            "comfort_mode_now",
            "comfort_mode_soon",
        )
        self._outside_air_fields = self._discover_outside_air_fields(
            normalization_metadata
        )
        self._previous_outside_air_mean: float | None = None

    @staticmethod
    def _validate_schedule_metadata(metadata: Mapping[str, Any]) -> None:
        time_zone = metadata.get("time_zone")
        if not isinstance(time_zone, str) or not time_zone.strip():
            raise FeatureInputError(
                "building_meta_data must include a valid non-empty 'time_zone'."
            )
        try:
            pytz.timezone(time_zone)
        except (pytz.UnknownTimeZoneError, AttributeError, TypeError) as exc:
            raise FeatureInputError(
                f"building_meta_data has invalid time_zone {time_zone!r}."
            ) from exc

        for field_name in ("morning_start_hour", "evening_start_hour"):
            value = metadata.get(field_name)
            if (
                isinstance(value, (bool, np.bool_))
                or not isinstance(value, (int, float, np.integer, np.floating))
                or not math.isfinite(float(value))
                or int(value) != value
                or not 0 <= int(value) < 24
            ):
                raise FeatureInputError(
                    f"building_meta_data field {field_name!r} must be an integer "
                    "hour in [0, 24)."
                )

    def _discover_time_pairs(
        self,
    ) -> dict[str, tuple[tuple[int, str, str], ...]]:
        components: dict[tuple[str, int], dict[str, str]] = {}
        for field_name in self._field_map.field_names:
            match = _CYCLIC_TIME_FIELD.fullmatch(field_name)
            if match is None:
                continue
            key = (match.group("group"), int(match.group("phase_index")))
            components.setdefault(key, {})[match.group("component")] = field_name

        pairs: dict[str, list[tuple[int, str, str]]] = {"hod": [], "dow": []}
        for (group, phase_index), fields in sorted(components.items()):
            if "sin" not in fields:
                raise ObservationFieldError(
                    f"cyclic time phase {group}_{phase_index:03d} is missing sine."
                )
            if "cos" not in fields:
                raise ObservationFieldError(
                    f"cyclic time phase {group}_{phase_index:03d} is missing cosine."
                )
            pairs[group].append((phase_index, fields["sin"], fields["cos"]))
        return {group: tuple(group_pairs) for group, group_pairs in pairs.items()}

    def _discover_outside_air_fields(
        self,
        normalization_metadata: Mapping[str, Any],
    ) -> tuple[tuple[str, str, tuple[float, float]], ...]:
        fields: list[tuple[int, str, str, tuple[float, float]]] = []
        for field_name in self._field_map.field_names:
            match = _OUTSIDE_AIR_FIELD.fullmatch(field_name)
            if match is None:
                continue
            ahu_id = match.group("ahu_id")
            ahu_number_match = re.search(r"(\d+)$", ahu_id)
            assert ahu_number_match is not None
            normalization = _normalization_parameters(
                field_name, normalization_metadata
            )
            fields.append(
                (
                    int(ahu_number_match.group(1)),
                    ahu_id,
                    field_name,
                    normalization,
                )
            )
        fields.sort(key=lambda item: item[0])
        return tuple(
            (ahu_id, field_name, stats)
            for _, ahu_id, field_name, stats in fields
        )

    @staticmethod
    def _denormalize(value: float, normalization: tuple[float, float]) -> float:
        kelvin = value * normalization[1] + normalization[0]
        if not math.isfinite(kelvin):
            raise ObservationFieldError(
                "denormalized outside-air temperature is not finite; check "
                "observation values and normalization metadata."
            )
        return kelvin

    def reset(self) -> None:
        """Clear episode history so the next outdoor-air delta is unavailable."""
        self._previous_outside_air_mean = None

    def extract(self, observation: Any) -> TemporalFeatures:
        """Extract available temporal/context features from one observation."""
        time_features: dict[str, tuple[CyclicTimePair, ...]] = {}
        for group, pairs in self._time_pairs.items():
            group_features: list[CyclicTimePair] = []
            for phase_index, sine_field, cosine_field in pairs:
                sine = self._field_map.value(observation, sine_field)
                cosine = self._field_map.value(observation, cosine_field)
                assert sine is not None and cosine is not None
                group_features.append(
                    CyclicTimePair(
                        phase_index=phase_index,
                        sine=sine,
                        cosine=cosine,
                    )
                )
            time_features[group] = tuple(group_features)

        comfort_values = tuple(
            self._field_map.value(observation, field_name, required=False)
            for field_name in self._comfort_fields
        )
        comfort_now, comfort_soon = comfort_values

        outside_air: list[OutdoorAirTemperatureFeature] = []
        for ahu_id, field_name, normalization in self._outside_air_fields:
            normalized_value = self._field_map.value(observation, field_name)
            assert normalized_value is not None
            outside_air.append(
                OutdoorAirTemperatureFeature(
                    ahu_id=ahu_id,
                    normalized_value=normalized_value,
                    kelvin=self._denormalize(normalized_value, normalization),
                )
            )

        outside_air_mean = (
            float(np.mean([sensor.kelvin for sensor in outside_air]))
            if outside_air
            else None
        )
        if outside_air_mean is not None and not math.isfinite(outside_air_mean):
            raise ObservationFieldError(
                "mean outside-air temperature is not finite."
            )
        outside_air_delta = (
            outside_air_mean - self._previous_outside_air_mean
            if outside_air_mean is not None
            and self._previous_outside_air_mean is not None
            else None
        )
        if outside_air_delta is not None and not math.isfinite(outside_air_delta):
            raise ObservationFieldError(
                "outside-air temperature delta is not finite."
            )
        self._previous_outside_air_mean = outside_air_mean

        return TemporalFeatures(
            hour_of_day=time_features["hod"],
            day_of_week=time_features["dow"],
            comfort_mode_now=comfort_now,
            comfort_mode_soon=comfort_soon,
            comfort_urgent=_comfort_urgency(comfort_now, comfort_soon),
            outdoor_air_by_ahu=tuple(outside_air),
            outside_air_temperature_kelvin=outside_air_mean,
            outside_air_temperature_delta_kelvin=outside_air_delta,
        )


class ZoneFeatureExtractor:
    """Build variable-size zone temperature features from policy observations.

    Temperature values are denormalized independently with runtime metadata.
    Heating and cooling setpoints define the comfort deadband in Kelvin. The
    normalized errors use the zone-temperature sensor's standard deviation so
    they share a scale even when setpoint fields use identity normalization.
    Occupancy and comfort flags are exposed as global context because the
    starter observation does not provide a per-zone occupancy assignment.
    """

    def __init__(self, building_meta_data: Mapping[str, Any]) -> None:
        self._field_map = ObservationFieldMap(building_meta_data)
        normalization_metadata = building_meta_data.get(
            "observation_normalization_metadata"
        )
        if not isinstance(normalization_metadata, Mapping):
            raise ObservationFieldError(
                "building_meta_data must include mapping-valued "
                "'observation_normalization_metadata'."
            )

        zone_ids = {
            match.group(1)
            for field_name in self._field_map.field_names
            if (match := _ZONE_TEMPERATURE_FIELD.fullmatch(field_name))
        }
        if not zone_ids:
            raise ObservationFieldError(
                "observation_field_names contains no VAV zone temperature fields."
            )

        self._zones: tuple[_ZoneFieldSpec, ...] = tuple(
            self._create_zone_spec(vav_id, normalization_metadata)
            for vav_id in sorted(
                zone_ids, key=lambda value: int(value.removeprefix("VAV_"))
            )
        )
        self._global_context_fields = (
            "num_occupants",
            "comfort_mode_now",
            "comfort_mode_soon",
        )

    @property
    def zone_ids(self) -> tuple[str, ...]:
        """Return VAV IDs discovered from the runtime observation schema."""
        return tuple(zone.vav_id for zone in self._zones)

    def _create_zone_spec(
        self,
        vav_id: str,
        normalization_metadata: Mapping[str, Any],
    ) -> _ZoneFieldSpec:
        temperature_field = f"{vav_id}_zone_air_temperature_sensor"
        heating_field = f"{vav_id}_zone_air_heating_temperature_setpoint_sensor"
        cooling_field = f"{vav_id}_zone_air_cooling_temperature_setpoint_sensor"
        airflow_field = f"{vav_id}_supply_air_flowrate_setpoint"
        for field_name in (heating_field, cooling_field):
            self._field_map.index(field_name)

        temperature_normalization = _normalization_parameters(
            temperature_field, normalization_metadata
        )
        if temperature_normalization[1] <= 0.0:
            raise ObservationFieldError(
                f"normalization metadata for {temperature_field!r} must have a "
                "positive sample standard deviation to scale normalized errors."
            )

        airflow_normalization = (
            _normalization_parameters(airflow_field, normalization_metadata)
            if self._field_map.index(airflow_field, required=False) is not None
            else None
        )
        return _ZoneFieldSpec(
            vav_id=vav_id,
            temperature_field=temperature_field,
            heating_setpoint_field=heating_field,
            cooling_setpoint_field=cooling_field,
            airflow_capacity_field=airflow_field,
            temperature_normalization=temperature_normalization,
            heating_normalization=_normalization_parameters(
                heating_field, normalization_metadata
            ),
            cooling_normalization=_normalization_parameters(
                cooling_field, normalization_metadata
            ),
            airflow_normalization=airflow_normalization,
        )

    @staticmethod
    def _denormalize(value: float, normalization: tuple[float, float]) -> float:
        physical_value = value * normalization[1] + normalization[0]
        if not math.isfinite(physical_value):
            raise ObservationFieldError(
                "denormalized value is not finite; check observation "
                "values and normalization metadata."
            )
        return physical_value

    def extract(self, observation: Any) -> ZoneFeatureBatch:
        """Extract zone errors and available building-level urgency signals."""
        zone_features: list[ZoneTemperatureFeatures] = []
        for zone in self._zones:
            temperature_normalized = self._field_map.value(
                observation, zone.temperature_field
            )
            heating_normalized = self._field_map.value(
                observation, zone.heating_setpoint_field
            )
            cooling_normalized = self._field_map.value(
                observation, zone.cooling_setpoint_field
            )
            assert temperature_normalized is not None
            assert heating_normalized is not None
            assert cooling_normalized is not None

            temperature_kelvin = self._denormalize(
                temperature_normalized, zone.temperature_normalization
            )
            heating_kelvin = self._denormalize(
                heating_normalized, zone.heating_normalization
            )
            cooling_kelvin = self._denormalize(
                cooling_normalized, zone.cooling_normalization
            )
            if heating_kelvin > cooling_kelvin:
                raise ObservationFieldError(
                    f"VAV {zone.vav_id} heating setpoint exceeds its cooling "
                    "setpoint; cannot form a comfort deadband."
                )

            heating_error = max(heating_kelvin - temperature_kelvin, 0.0)
            cooling_error = max(temperature_kelvin - cooling_kelvin, 0.0)
            distance = heating_error + cooling_error
            temperature_std = zone.temperature_normalization[1]
            airflow_value = self._field_map.value(
                observation, zone.airflow_capacity_field, required=False
            )
            airflow_capacity_weight = (
                self._denormalize(airflow_value, zone.airflow_normalization)
                if airflow_value is not None and zone.airflow_normalization is not None
                else None
            )
            zone_features.append(
                ZoneTemperatureFeatures(
                    vav_id=zone.vav_id,
                    zone_temperature_normalized=temperature_normalized,
                    heating_setpoint_normalized=heating_normalized,
                    cooling_setpoint_normalized=cooling_normalized,
                    zone_temperature_kelvin=temperature_kelvin,
                    heating_setpoint_kelvin=heating_kelvin,
                    cooling_setpoint_kelvin=cooling_kelvin,
                    heating_error_kelvin=heating_error,
                    cooling_error_kelvin=cooling_error,
                    heating_error_normalized=heating_error / temperature_std,
                    cooling_error_normalized=cooling_error / temperature_std,
                    deadband_distance_kelvin=distance,
                    deadband_distance_normalized=distance / temperature_std,
                    is_in_deadband=distance == 0.0,
                    airflow_capacity_weight=airflow_capacity_weight,
                )
            )

        global_context = {
            name: self._field_map.value(
                observation, name, required=False
            )
            for name in self._global_context_fields
        }
        return ZoneFeatureBatch(
            zones=tuple(zone_features),
            num_occupants_normalized=global_context["num_occupants"],
            comfort_mode_now=global_context["comfort_mode_now"],
            comfort_mode_soon=global_context["comfort_mode_soon"],
        )


@dataclass(frozen=True)
class AHUDemandFeatures:
    """Heating/cooling demand summaries for one air handler."""

    ahu_id: str
    vav_ids: tuple[str, ...]
    zone_count: int
    heating_error_mean_kelvin: float
    heating_error_max_kelvin: float
    heating_error_p90_kelvin: float
    heating_error_capacity_weighted_mean_kelvin: float | None
    cooling_error_mean_kelvin: float
    cooling_error_max_kelvin: float
    cooling_error_p90_kelvin: float
    cooling_error_capacity_weighted_mean_kelvin: float | None


class AHUDemandAggregator:
    """Aggregate variable-size zone demand using runtime AHU assignments.

    The aggregator reports mean, maximum, and 90th-percentile errors for both
    heating and cooling. It also reports an optional flow-weighted mean using
    the VAV supply-air flowrate setpoint as a relative capacity weight. The
    simulator maps this field to ``max_air_flow_rate``; it is not measured flow
    and does not represent zone occupancy or floor area.
    """

    def __init__(self, ahu_zone_assignments: Mapping[str, Any]) -> None:
        if (
            not isinstance(ahu_zone_assignments, Mapping)
            or not ahu_zone_assignments
        ):
            raise ZoneAssignmentError(
                "ahu_zone_assignments must be a non-empty mapping."
            )

        self._ahu_zone_ids: dict[str, tuple[str, ...]] = {}
        assigned_to: dict[str, str] = {}
        for ahu_id, raw_zone_refs in ahu_zone_assignments.items():
            if not isinstance(ahu_id, str) or not ahu_id.strip():
                raise ZoneAssignmentError("AHU IDs must be non-empty strings.")
            if isinstance(raw_zone_refs, (str, bytes)):
                raise ZoneAssignmentError(
                    f"zone assignments for {ahu_id!r} must be a collection of IDs."
                )
            try:
                zone_refs = tuple(raw_zone_refs)
            except TypeError as exc:
                raise ZoneAssignmentError(
                    f"zone assignments for {ahu_id!r} must be iterable."
                ) from exc
            if not zone_refs:
                raise ZoneAssignmentError(f"AHU {ahu_id!r} has no assigned zones.")

            vav_ids: list[str] = []
            for zone_ref in zone_refs:
                if not isinstance(zone_ref, str):
                    raise ZoneAssignmentError(
                        f"zone ID for AHU {ahu_id!r} must be a string."
                    )
                match = _ZONE_REFERENCE.fullmatch(zone_ref)
                if match is None:
                    raise ZoneAssignmentError(
                        f"unsupported zone reference {zone_ref!r} for AHU {ahu_id!r}; "
                        "expected room_N or VAV_N."
                    )
                vav_id = f"VAV_{int(match.group('zone_number'))}"
                previous_ahu = assigned_to.get(vav_id)
                if previous_ahu is not None:
                    raise ZoneAssignmentError(
                        f"zone {vav_id!r} is assigned more than once "
                        f"({previous_ahu!r} and {ahu_id!r})."
                    )
                assigned_to[vav_id] = ahu_id
                vav_ids.append(vav_id)
            self._ahu_zone_ids[ahu_id] = tuple(vav_ids)

    @property
    def ahu_ids(self) -> tuple[str, ...]:
        """Return AHU IDs in the runtime assignment mapping order."""
        return tuple(self._ahu_zone_ids)

    def aggregate(
        self,
        zone_features: ZoneFeatureBatch,
    ) -> tuple[AHUDemandFeatures, ...]:
        """Return one demand record per AHU, in metadata mapping order."""
        features_by_vav: dict[str, ZoneTemperatureFeatures] = {}
        for zone in zone_features.zones:
            if zone.vav_id in features_by_vav:
                raise ZoneAssignmentError(
                    f"zone features contain duplicate VAV ID {zone.vav_id!r}."
                )
            features_by_vav[zone.vav_id] = zone

        assigned_vavs = {
            vav_id for vav_ids in self._ahu_zone_ids.values() for vav_id in vav_ids
        }
        missing_features = assigned_vavs - features_by_vav.keys()
        if missing_features:
            raise ZoneAssignmentError(
                "AHU assignments reference zones not present in zone features: "
                f"{', '.join(sorted(missing_features))}."
            )
        unassigned_vavs = features_by_vav.keys() - assigned_vavs
        if unassigned_vavs:
            raise ZoneAssignmentError(
                "zone features contain unassigned VAV zones: "
                f"{', '.join(sorted(unassigned_vavs))}."
            )

        return tuple(
            self._aggregate_one(ahu_id, vav_ids, features_by_vav)
            for ahu_id, vav_ids in self._ahu_zone_ids.items()
        )

    @staticmethod
    def _weighted_mean(
        errors: np.ndarray,
        zones: tuple[ZoneTemperatureFeatures, ...],
    ) -> float | None:
        weights = [zone.airflow_capacity_weight for zone in zones]
        if any(
            weight is None or not math.isfinite(weight) or weight < 0.0
            for weight in weights
        ):
            return None
        numeric_weights = np.asarray(weights, dtype=float)
        total_weight = float(np.sum(numeric_weights))
        if not math.isfinite(total_weight) or total_weight <= 0.0:
            return None
        return float(np.average(errors, weights=numeric_weights))

    @classmethod
    def _aggregate_one(
        cls,
        ahu_id: str,
        vav_ids: tuple[str, ...],
        features_by_vav: Mapping[str, ZoneTemperatureFeatures],
    ) -> AHUDemandFeatures:
        zones = tuple(features_by_vav[vav_id] for vav_id in vav_ids)
        heating_errors = np.asarray(
            [zone.heating_error_kelvin for zone in zones], dtype=float
        )
        cooling_errors = np.asarray(
            [zone.cooling_error_kelvin for zone in zones], dtype=float
        )
        for label, errors in (
            ("heating", heating_errors),
            ("cooling", cooling_errors),
        ):
            if not np.all(np.isfinite(errors)) or np.any(errors < 0.0):
                raise FeatureInputError(
                    f"{label} errors for AHU {ahu_id!r} must be finite and "
                    "non-negative."
                )

        return AHUDemandFeatures(
            ahu_id=ahu_id,
            vav_ids=vav_ids,
            zone_count=len(zones),
            heating_error_mean_kelvin=float(np.mean(heating_errors)),
            heating_error_max_kelvin=float(np.max(heating_errors)),
            heating_error_p90_kelvin=float(np.quantile(heating_errors, 0.9)),
            heating_error_capacity_weighted_mean_kelvin=cls._weighted_mean(
                heating_errors, zones
            ),
            cooling_error_mean_kelvin=float(np.mean(cooling_errors)),
            cooling_error_max_kelvin=float(np.max(cooling_errors)),
            cooling_error_p90_kelvin=float(np.quantile(cooling_errors, 0.9)),
            cooling_error_capacity_weighted_mean_kelvin=cls._weighted_mean(
                cooling_errors, zones
            ),
        )
