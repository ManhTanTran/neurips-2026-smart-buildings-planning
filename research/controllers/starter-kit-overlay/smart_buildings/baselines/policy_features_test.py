"""Tests for the metadata-driven observation field accessor."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from smart_buildings.baselines.policy_features import (
    AHUDemandAggregator,
    FeatureInputError,
    ObservationFieldError,
    ObservationFieldMap,
    TemporalFeatureExtractor,
    ZoneAssignmentError,
    ZoneFeatureExtractor,
)


def _metadata(*field_names: str) -> dict[str, list[str]]:
    return {"observation_field_names": list(field_names)}


def test_maps_runtime_field_names_to_their_vector_indices() -> None:
    fields = ObservationFieldMap(
        _metadata(
            "VAV_7_zone_air_temperature_sensor",
            "hod_sin_000",
            "VAV_7_zone_air_heating_temperature_setpoint_sensor",
        )
    )

    assert fields.field_names == (
        "VAV_7_zone_air_temperature_sensor",
        "hod_sin_000",
        "VAV_7_zone_air_heating_temperature_setpoint_sensor",
    )
    assert fields.index("hod_sin_000") == 1
    assert fields.index("VAV_7_zone_air_temperature_sensor") == 0


def test_missing_required_field_has_a_specific_error() -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000"))

    with pytest.raises(ObservationFieldError, match="required.*zone_air_temperature"):
        fields.index("VAV_7_zone_air_temperature_sensor")


def test_missing_optional_field_returns_none() -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000"))

    assert fields.index("comfort_mode_soon", required=False) is None


def test_rejects_missing_or_ambiguous_schema_metadata() -> None:
    with pytest.raises(ObservationFieldError, match="observation_field_names"):
        ObservationFieldMap({})

    with pytest.raises(ObservationFieldError, match="duplicate"):
        ObservationFieldMap(_metadata("hod_sin_000", "hod_sin_000"))


def test_reads_a_value_by_metadata_field_name() -> None:
    fields = ObservationFieldMap(
        _metadata("hod_sin_000", "VAV_7_zone_air_temperature_sensor")
    )

    assert (
        fields.value(
            np.asarray([0.25, -0.5]), "VAV_7_zone_air_temperature_sensor"
        )
        == -0.5
    )


def test_optional_missing_value_returns_none() -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000"))

    assert fields.value([], "comfort_mode_soon", required=False) is None


@pytest.mark.parametrize(
    "observation",
    [np.asarray([[0.0, 1.0]]), np.asarray([0.0])],
)
def test_rejects_observation_shape_that_disagrees_with_schema(
    observation: np.ndarray,
) -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000", "hod_cos_000"))

    with pytest.raises(ObservationFieldError, match="shape"):
        fields.value(observation, "hod_sin_000")


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_rejects_non_finite_value_for_requested_field(value: float) -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000"))

    with pytest.raises(ObservationFieldError, match="hod_sin_000.*finite"):
        fields.value(np.asarray([value]), "hod_sin_000")


def test_does_not_reject_non_finite_unrequested_fields() -> None:
    fields = ObservationFieldMap(_metadata("hod_sin_000", "comfort_mode_soon"))

    assert fields.value(np.asarray([0.5, np.nan]), "hod_sin_000") == 0.5


def _zone_fixture(
    zone_values: dict[str, tuple[float, float, float]],
    *,
    include_global_context: bool = True,
    airflow_weights: dict[str, float] | None = None,
    comfort_mode_now: float = 1.0,
    comfort_mode_soon: float = 0.0,
    normalization_metadata: dict | None = None,
) -> tuple[dict, np.ndarray]:
    """Build a named observation fixture for temperature-feature tests."""
    field_values: dict[str, float] = {}
    field_names: list[str] = []
    for vav_id, (temperature_normalized, heating_k, cooling_k) in zone_values.items():
        # The order intentionally follows names, not an assumed zone offset.
        for suffix, value in (
            ("zone_air_cooling_temperature_setpoint_sensor", cooling_k),
            ("zone_air_heating_temperature_setpoint_sensor", heating_k),
            ("zone_air_temperature_sensor", temperature_normalized),
        ):
            name = f"{vav_id}_{suffix}"
            field_names.append(name)
            field_values[name] = value
        if airflow_weights is not None and vav_id in airflow_weights:
            name = f"{vav_id}_supply_air_flowrate_setpoint"
            field_names.append(name)
            field_values[name] = airflow_weights[vav_id]

    if include_global_context:
        for name, value in (
            ("num_occupants", -0.25),
            ("comfort_mode_now", comfort_mode_now),
            ("comfort_mode_soon", comfort_mode_soon),
        ):
            field_names.append(name)
            field_values[name] = value

    if normalization_metadata is None:
        normalization_metadata = {
            "zone_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_variance": 25.0,
                "sample_std": 5.0,
            }
        }
    metadata = {
        "observation_field_names": field_names,
        "observation_normalization_metadata": normalization_metadata,
    }
    observation = np.asarray([field_values[name] for name in field_names])
    return metadata, observation


def test_extracts_dynamic_zone_features_and_global_urgency_context() -> None:
    metadata, observation = _zone_fixture(
        {
            "VAV_10": (1.0, 294.0, 297.0),
            "VAV_1": (-1.0, 294.0, 297.0),
            "VAV_2": (0.2, 294.0, 297.0),
        }
    )

    result = ZoneFeatureExtractor(metadata).extract(observation)

    assert [zone.vav_id for zone in result.zones] == ["VAV_1", "VAV_2", "VAV_10"]
    heating_zone, comfort_zone, cooling_zone = result.zones
    assert heating_zone.zone_temperature_normalized == -1.0
    assert heating_zone.zone_temperature_kelvin == 290.0
    assert heating_zone.heating_setpoint_kelvin == 294.0
    assert heating_zone.heating_error_kelvin == 4.0
    assert heating_zone.heating_error_normalized == 0.8
    assert heating_zone.cooling_error_kelvin == 0.0
    assert heating_zone.deadband_distance_kelvin == 4.0
    assert heating_zone.is_in_deadband is False
    assert comfort_zone.zone_temperature_kelvin == 296.0
    assert comfort_zone.heating_error_kelvin == 0.0
    assert comfort_zone.cooling_error_kelvin == 0.0
    assert comfort_zone.deadband_distance_kelvin == 0.0
    assert comfort_zone.is_in_deadband is True
    assert cooling_zone.zone_temperature_kelvin == 300.0
    assert cooling_zone.cooling_error_kelvin == 3.0
    assert cooling_zone.cooling_error_normalized == 0.6
    assert cooling_zone.deadband_distance_kelvin == 3.0
    assert result.num_occupants_normalized == -0.25
    assert result.comfort_mode_now == 1.0
    assert result.comfort_mode_soon == 0.0
    assert result.comfort_urgent is True


def test_uses_per_field_normalization_metadata_and_variance_fallback() -> None:
    metadata, observation = _zone_fixture(
        {"VAV_4": (0.0, 1.0, 1.5)},
        include_global_context=False,
        normalization_metadata={
            "zone_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_variance": 4.0,
            },
            "zone_air_heating_temperature_setpoint_sensor": {
                "sample_mean": 292.0,
                "sample_std": 2.0,
            },
            "zone_air_cooling_temperature_setpoint_sensor": {
                "sample_mean": 294.0,
                "sample_std": 2.0,
            },
        },
    )

    result = ZoneFeatureExtractor(metadata).extract(observation)
    zone = result.zones[0]

    assert zone.zone_temperature_kelvin == 295.0
    assert zone.heating_setpoint_kelvin == 294.0
    assert zone.cooling_setpoint_kelvin == 297.0
    assert zone.cooling_error_kelvin == 0.0
    assert result.num_occupants_normalized is None
    assert result.comfort_mode_now is None
    assert result.comfort_mode_soon is None
    assert result.comfort_urgent is None


def test_comfort_urgency_is_false_when_both_available_flags_are_false() -> None:
    metadata, observation = _zone_fixture(
        {"VAV_1": (0.2, 294.0, 297.0)},
        comfort_mode_now=0.0,
        comfort_mode_soon=0.0,
    )

    result = ZoneFeatureExtractor(metadata).extract(observation)

    assert result.comfort_urgent is False


def test_missing_required_zone_setpoint_fails_with_field_name() -> None:
    metadata, observation = _zone_fixture({"VAV_1": (0.0, 294.0, 297.0)})
    missing_name = "VAV_1_zone_air_cooling_temperature_setpoint_sensor"
    index = metadata["observation_field_names"].index(missing_name)
    metadata["observation_field_names"].pop(index)
    observation = np.delete(observation, index)

    with pytest.raises(ObservationFieldError, match="required.*cooling_temperature"):
        ZoneFeatureExtractor(metadata)


def test_rejects_inverted_heating_and_cooling_setpoints() -> None:
    metadata, observation = _zone_fixture({"VAV_1": (0.0, 298.0, 294.0)})

    with pytest.raises(ObservationFieldError, match="heating.*cooling"):
        ZoneFeatureExtractor(metadata).extract(observation)


def test_rejects_zero_temperature_scale_for_normalized_errors() -> None:
    metadata, observation = _zone_fixture(
        {"VAV_1": (0.0, 294.0, 297.0)},
        normalization_metadata={
            "zone_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_variance": 0.0,
                "sample_std": 0.0,
            }
        },
    )

    with pytest.raises(ObservationFieldError, match="positive.*standard deviation"):
        ZoneFeatureExtractor(metadata)


def test_aggregates_zone_demand_by_ahu_with_multiple_statistics() -> None:
    metadata, observation = _zone_fixture(
        {
            "VAV_1": (-1.0, 294.0, 297.0),
            "VAV_2": (-2.0, 294.0, 297.0),
            "VAV_3": (1.0, 294.0, 297.0),
        },
        airflow_weights={"VAV_1": 1.0, "VAV_2": 3.0, "VAV_3": 2.0},
    )
    zone_features = ZoneFeatureExtractor(metadata).extract(observation)
    aggregator = AHUDemandAggregator(
        {"ahu_1": ["room_1", "room_2"], "ahu_2": ["VAV_3"]}
    )

    result = aggregator.aggregate(zone_features)

    assert [ahu.ahu_id for ahu in result] == ["ahu_1", "ahu_2"]
    assert result[0].vav_ids == ("VAV_1", "VAV_2")
    assert result[0].zone_count == 2
    assert result[0].heating_error_mean_kelvin == 6.5
    assert result[0].heating_error_max_kelvin == 9.0
    assert result[0].heating_error_p90_kelvin == 8.5
    assert result[0].heating_error_capacity_weighted_mean_kelvin == 7.75
    assert result[0].cooling_error_mean_kelvin == 0.0
    assert result[1].heating_error_mean_kelvin == 0.0
    assert result[1].cooling_error_mean_kelvin == 3.0
    assert result[1].cooling_error_capacity_weighted_mean_kelvin == 3.0


def test_weighted_demand_is_unavailable_without_positive_flow_weights() -> None:
    no_flow_metadata, no_flow_observation = _zone_fixture(
        {"VAV_1": (-1.0, 294.0, 297.0), "VAV_2": (-2.0, 294.0, 297.0)}
    )
    zero_flow_metadata, zero_flow_observation = _zone_fixture(
        {"VAV_1": (-1.0, 294.0, 297.0), "VAV_2": (-2.0, 294.0, 297.0)},
        airflow_weights={"VAV_1": 0.0, "VAV_2": 0.0},
    )
    negative_flow_metadata, negative_flow_observation = _zone_fixture(
        {"VAV_1": (-1.0, 294.0, 297.0), "VAV_2": (-2.0, 294.0, 297.0)},
        airflow_weights={"VAV_1": -1.0, "VAV_2": 2.0},
    )
    assignments = {"ahu_1": ["room_1", "room_2"]}

    no_flow = AHUDemandAggregator(assignments).aggregate(
        ZoneFeatureExtractor(no_flow_metadata).extract(no_flow_observation)
    )[0]
    zero_flow = AHUDemandAggregator(assignments).aggregate(
        ZoneFeatureExtractor(zero_flow_metadata).extract(zero_flow_observation)
    )[0]
    negative_flow = AHUDemandAggregator(assignments).aggregate(
        ZoneFeatureExtractor(negative_flow_metadata).extract(
            negative_flow_observation
        )
    )[0]

    assert no_flow.heating_error_mean_kelvin == 6.5
    assert no_flow.heating_error_capacity_weighted_mean_kelvin is None
    assert zero_flow.heating_error_capacity_weighted_mean_kelvin is None
    assert negative_flow.heating_error_capacity_weighted_mean_kelvin is None


def test_capacity_weight_uses_its_runtime_normalization_metadata() -> None:
    metadata, observation = _zone_fixture(
        {"VAV_1": (-1.0, 294.0, 297.0), "VAV_2": (-2.0, 294.0, 297.0)},
        airflow_weights={"VAV_1": 1.0, "VAV_2": 3.0},
        normalization_metadata={
            "zone_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_std": 5.0,
            },
            "supply_air_flowrate_setpoint": {
                "sample_mean": 2.0,
                "sample_std": 1.0,
            },
        },
    )

    features = ZoneFeatureExtractor(metadata).extract(observation)
    aggregate = AHUDemandAggregator({"ahu_1": ["room_1", "room_2"]}).aggregate(
        features
    )[0]

    assert [zone.airflow_capacity_weight for zone in features.zones] == [3.0, 5.0]
    assert aggregate.heating_error_capacity_weighted_mean_kelvin == 7.125


def test_rejects_duplicate_zone_assignment_across_ahus() -> None:
    with pytest.raises(ZoneAssignmentError, match="assigned more than once"):
        AHUDemandAggregator({"ahu_1": ["room_1"], "ahu_2": ["VAV_1"]})


def test_aggregator_rejects_unknown_and_unassigned_zones() -> None:
    metadata, observation = _zone_fixture(
        {"VAV_1": (0.2, 294.0, 297.0), "VAV_2": (0.2, 294.0, 297.0)}
    )
    features = ZoneFeatureExtractor(metadata).extract(observation)

    with pytest.raises(ZoneAssignmentError, match="not present in zone features"):
        AHUDemandAggregator({"ahu_1": ["room_1", "room_3"]}).aggregate(features)
    with pytest.raises(ZoneAssignmentError, match="unassigned"):
        AHUDemandAggregator({"ahu_1": ["room_1"]}).aggregate(features)


def _temporal_fixture(
    values: dict[str, float],
    *,
    time_zone: str = "US/Pacific",
    morning_start_hour: int = 6,
    evening_start_hour: int = 19,
) -> tuple[dict, np.ndarray]:
    metadata = {
        "observation_field_names": list(values),
        "observation_normalization_metadata": {
            "outside_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_variance": 100.0,
                "sample_std": 10.0,
            }
        },
        "time_zone": time_zone,
        "morning_start_hour": morning_start_hour,
        "evening_start_hour": evening_start_hour,
    }
    return metadata, np.asarray(list(values.values()), dtype=float)


def test_extracts_cyclic_schedule_and_outdoor_air_features_with_history() -> None:
    metadata, observation = _temporal_fixture(
        {
            "hod_sin_000": 0.25,
            "hod_cos_000": 0.75,
            "hod_sin_002": -0.5,
            "hod_cos_002": 0.5,
            "dow_sin_000": 0.1,
            "dow_cos_000": 0.9,
            "comfort_mode_now": 1.0,
            "comfort_mode_soon": 0.0,
            "ahs_ahu_2_outside_air_temperature_sensor": 1.0,
            "ahs_ahu_1_outside_air_temperature_sensor": 0.0,
        }
    )
    extractor = TemporalFeatureExtractor(metadata)

    first = extractor.extract(observation)
    second_observation = observation.copy()
    second_observation[-2:] += 0.5
    second = extractor.extract(second_observation)

    assert [pair.phase_index for pair in first.hour_of_day] == [0, 2]
    assert first.hour_of_day[0].sine == 0.25
    assert first.hour_of_day[0].cosine == 0.75
    assert len(first.day_of_week) == 1
    assert first.comfort_urgent is True
    assert [(sensor.ahu_id, sensor.kelvin) for sensor in first.outdoor_air_by_ahu] == [
        ("ahs_ahu_1", 295.0),
        ("ahs_ahu_2", 305.0),
    ]
    assert first.outside_air_temperature_kelvin == 300.0
    assert first.outside_air_temperature_delta_kelvin is None
    assert second.outside_air_temperature_kelvin == 305.0
    assert second.outside_air_temperature_delta_kelvin == 5.0

    extractor.reset()
    after_reset = extractor.extract(second_observation)
    assert after_reset.outside_air_temperature_delta_kelvin is None


def test_temporal_features_allow_missing_optional_groups_and_context() -> None:
    metadata, observation = _temporal_fixture({"unrelated_optional_sensor": 0.5})

    result = TemporalFeatureExtractor(metadata).extract(observation)

    assert result.hour_of_day == ()
    assert result.day_of_week == ()
    assert result.comfort_mode_now is None
    assert result.comfort_mode_soon is None
    assert result.comfort_urgent is None
    assert result.outdoor_air_by_ahu == ()
    assert result.outside_air_temperature_kelvin is None
    assert result.outside_air_temperature_delta_kelvin is None


def test_rejects_unpaired_time_cycle_field() -> None:
    metadata, _ = _temporal_fixture({"hod_sin_000": 0.5})

    with pytest.raises(ObservationFieldError, match="missing cosine"):
        TemporalFeatureExtractor(metadata)


@pytest.mark.parametrize(
    ("time_zone", "morning_start_hour", "evening_start_hour"),
    [
        ("not/a-timezone", 6, 19),
        ("US/Pacific", 24, 19),
        ("US/Pacific", 6, -1),
    ],
)
def test_validates_timezone_and_schedule_metadata(
    time_zone: str,
    morning_start_hour: int,
    evening_start_hour: int,
) -> None:
    metadata, _ = _temporal_fixture(
        {"unrelated_optional_sensor": 0.5},
        time_zone=time_zone,
        morning_start_hour=morning_start_hour,
        evening_start_hour=evening_start_hour,
    )

    with pytest.raises(FeatureInputError):
        TemporalFeatureExtractor(metadata)


def test_small_and_large_runtime_inventories_cover_topology_and_action_slots() -> None:
    project_root = Path(__file__).resolve().parents[3]
    inventory_path = project_root / "reports/eda/interface_inventory.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    scenarios = inventory["scenarios"]
    selected = (
        min(scenarios, key=lambda item: item["topology"]["num_zones"]),
        max(scenarios, key=lambda item: item["topology"]["num_zones"]),
    )

    for scenario in selected:
        observation_metadata = scenario["observation"]
        topology = scenario["topology"]
        action = scenario["action"]
        feature_metadata = {
            "observation_field_names": observation_metadata[
                "observation_field_names"
            ],
            "observation_normalization_metadata": observation_metadata[
                "normalization_metadata"
            ],
        }

        zone_extractor = ZoneFeatureExtractor(feature_metadata)
        assignments = topology["ahu_zone_assignments"]
        demand_aggregator = AHUDemandAggregator(assignments)
        assigned_vav_ids = {
            f"VAV_{int(zone_ref.rsplit('_', 1)[-1])}"
            for zone_refs in assignments.values()
            for zone_ref in zone_refs
        }

        assert set(zone_extractor.zone_ids) == assigned_vav_ids
        assert set(demand_aggregator.ahu_ids) == set(assignments)
        assert len(demand_aggregator.ahu_ids) == topology["num_ahus"]

        layout = action["layout"]
        for kind in ("continuous", "discrete"):
            slots = [entry["index"] for entry in layout if entry["kind"] == kind]
            expected_count = action["spec"][f"{kind}_action"]["shape"][0]
            assert len(slots) == expected_count
            assert len(set(slots)) == expected_count
            assert set(slots) == set(range(expected_count))

        actuators_by_vav: dict[str, list[str]] = {}
        for entry in layout:
            device = entry["device"]
            if device in assigned_vav_ids:
                actuators_by_vav.setdefault(device, []).append(entry["action_name"])
        expected_actuators = {
            "supply_air_damper_percentage_command",
            "reheat_valve_percentage_command",
        }
        assert set(actuators_by_vav) == assigned_vav_ids
        assert all(
            len(actuators) == len(expected_actuators)
            and set(actuators) == expected_actuators
            for actuators in actuators_by_vav.values()
        )
