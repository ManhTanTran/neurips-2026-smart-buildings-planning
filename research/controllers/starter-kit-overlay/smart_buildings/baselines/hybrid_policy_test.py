"""Behavioral tests for the metadata-driven hybrid HVAC controller."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from smart_buildings.baselines.hybrid_policy import (
    AHUMode,
    HybridControllerConfig,
    HybridHVACPolicy,
)


@dataclass(frozen=True)
class _ActionSpace:
    shape: tuple[int, ...]
    low: np.ndarray
    high: np.ndarray


def _fixture(
    zone_temperatures_kelvin: tuple[float, ...] = (295.0,),
    *,
    comfort_mode_soon: float = 0.0,
) -> tuple[dict, dict, np.ndarray]:
    fields: list[str] = []
    values: list[float] = []
    for zone_index, temperature in enumerate(zone_temperatures_kelvin, start=1):
        zone = f"VAV_{zone_index}"
        fields.extend(
            [
                f"{zone}_zone_air_temperature_sensor",
                f"{zone}_zone_air_heating_temperature_setpoint_sensor",
                f"{zone}_zone_air_cooling_temperature_setpoint_sensor",
            ]
        )
        values.extend([(temperature - 295.0) / 5.0, 294.0, 296.0])
    fields.extend(
        [
            "comfort_mode_now",
            "comfort_mode_soon",
            "hod_sin_000",
            "hod_cos_000",
            "dow_sin_000",
            "dow_cos_000",
            "ahs_ahu_1_outside_air_temperature_sensor",
        ]
    )
    values.extend([0.0, comfort_mode_soon, 0.0, 1.0, 0.0, 1.0, 0.0])

    zone_ids = [f"VAV_{i}" for i in range(1, len(zone_temperatures_kelvin) + 1)]
    zone_action_indices = {
        zone_id: {
            "supply_air_damper_percentage_command": 5 + 2 * index,
            "reheat_valve_percentage_command": 6 + 2 * index,
        }
        for index, zone_id in enumerate(zone_ids)
    }
    continuous_count = 5 + 2 * len(zone_ids)
    action_spec = {
        "continuous_action": _ActionSpace(
            shape=(continuous_count,),
            low=np.full(continuous_count, -1.0, dtype=np.float32),
            high=np.full(continuous_count, 1.0, dtype=np.float32),
        ),
        "discrete_action": _ActionSpace(
            shape=(2,),
            low=np.zeros(2, dtype=np.int32),
            high=np.ones(2, dtype=np.int32),
        ),
    }
    action_normalization_metadata = {
        "ahu_1_supply_air_temperature_setpoint": {
            "min_native_value": 285.0,
            "max_native_value": 305.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "ahu_1_supply_air_static_pressure_setpoint": {
            "min_native_value": 0.0,
            "max_native_value": 2000.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "ahu_1_recirculation_percentage_command": {
            "min_native_value": 0.0,
            "max_native_value": 1.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "supply_water_temperature_setpoint": {
            "min_native_value": 310.0,
            "max_native_value": 350.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "differential_pressure_setpoint": {
            "min_native_value": 0.0,
            "max_native_value": 20.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "supply_air_damper_percentage_command": {
            "min_native_value": 0.0,
            "max_native_value": 1.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
        "reheat_valve_percentage_command": {
            "min_native_value": 0.0,
            "max_native_value": 1.0,
            "min_normalized_value": -1.0,
            "max_normalized_value": 1.0,
        },
    }
    metadata = {
        "observation_field_names": fields,
        "observation_normalization_metadata": {
            "zone_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_std": 5.0,
            },
            "outside_air_temperature_sensor": {
                "sample_mean": 295.0,
                "sample_std": 10.0,
            },
        },
        "action_normalization_metadata": action_normalization_metadata,
        "ahu_zone_assignments": {
            "ahu_1": [f"room_{index}" for index in range(1, len(zone_ids) + 1)]
        },
        "n_continuous_action": continuous_count,
        "n_discrete_action": 2,
        "temp_indices": [0],
        "pressure_indices": [1, 4],
        "water_indices": [3],
        "recirculation_indices": [2],
        "zone_action_indices": zone_action_indices,
        "time_zone": "US/Pacific",
        "morning_start_hour": 6,
        "evening_start_hour": 19,
    }
    return metadata, action_spec, np.asarray(values, dtype=np.float32)


def test_idle_policy_emits_finite_bounded_typed_actions_for_all_slots() -> None:
    metadata, action_spec, observation = _fixture()

    action = HybridHVACPolicy(metadata, action_spec).get_action(observation)

    continuous = action["continuous_action"]
    discrete = action["discrete_action"]
    assert continuous.shape == action_spec["continuous_action"].shape
    assert discrete.shape == action_spec["discrete_action"].shape
    assert continuous.dtype == np.float32
    assert discrete.dtype == np.int32
    assert np.all(np.isfinite(continuous))
    assert np.all(np.isfinite(discrete))
    assert np.all(continuous >= action_spec["continuous_action"].low)
    assert np.all(continuous <= action_spec["continuous_action"].high)
    assert discrete.tolist() == [0, 0]
    assert continuous[5] == -1.0  # VAV damper at native minimum.
    assert continuous[6] == -1.0  # Reheat valve closed.
    assert AHUMode.IDLE.value == "idle"


def test_cold_zone_selects_heating_and_modulates_vav_and_water_actions() -> None:
    metadata, action_spec, observation = _fixture((293.0,))
    policy = HybridHVACPolicy(metadata, action_spec)

    action = policy.get_action(observation)

    assert policy.modes == {"ahu_1": AHUMode.HEATING}
    assert action["discrete_action"].tolist() == [1, 1]
    assert action["continuous_action"][0] > 0.0
    assert action["continuous_action"][1] > -1.0
    assert action["continuous_action"][5] > -1.0
    assert action["continuous_action"][6] == pytest.approx(0.0, abs=1e-6)
    assert action["continuous_action"][3] > -1.0


def test_hot_zone_selects_cooling_without_heating_and_uses_available_oat() -> None:
    metadata, action_spec, observation = _fixture((300.0,))
    observation[-1] = -2.0  # 275 K after the fixture's runtime normalization.
    policy = HybridHVACPolicy(metadata, action_spec)

    action = policy.get_action(observation)

    assert policy.modes == {"ahu_1": AHUMode.COOLING}
    assert action["discrete_action"].tolist() == [1, 0]
    assert action["continuous_action"][0] < 0.0
    assert action["continuous_action"][3] == -1.0
    assert action["continuous_action"][6] == -1.0
    assert action["continuous_action"][2] < 1.0


def test_ahu_hysteresis_reduces_demand_before_returning_to_idle() -> None:
    metadata, action_spec, observation = _fixture((293.4,))
    policy = HybridHVACPolicy(metadata, action_spec)

    policy.get_action(observation)
    assert policy.modes["ahu_1"] is AHUMode.HEATING

    observation[0] = (293.8 - 295.0) / 5.0
    policy.get_action(observation)
    assert policy.modes["ahu_1"] is AHUMode.HEATING

    observation[0] = (293.95 - 295.0) / 5.0
    idle_action = policy.get_action(observation)
    assert policy.modes["ahu_1"] is AHUMode.IDLE
    assert idle_action["discrete_action"].tolist() == [0, 0]


def test_binary_and_proportional_reheat_are_explicit_ablation_modes() -> None:
    metadata, action_spec, observation = _fixture((293.0,))
    proportional = HybridHVACPolicy(metadata, action_spec)
    binary = HybridHVACPolicy(
        metadata,
        action_spec,
        HybridControllerConfig(reheat_mode="binary"),
    )

    proportional_reheat = proportional.get_action(observation)["continuous_action"][6]
    binary_reheat = binary.get_action(observation)["continuous_action"][6]

    assert proportional_reheat == pytest.approx(0.0, abs=1e-6)
    assert binary_reheat == 1.0


def test_ahu_aggregation_ablation_changes_demand_response() -> None:
    metadata, action_spec, observation = _fixture((295.0, 293.0))
    mean_policy = HybridHVACPolicy(metadata, action_spec)
    p90_policy = HybridHVACPolicy(
        metadata,
        action_spec,
        HybridControllerConfig(aggregation="p90"),
    )

    mean_action = mean_policy.get_action(observation)["continuous_action"][0]
    p90_action = p90_policy.get_action(observation)["continuous_action"][0]

    assert p90_action > mean_action


def test_predictive_preconditioning_is_optional_and_uses_observed_trend() -> None:
    metadata, action_spec, observation = _fixture(
        (295.2,), comfort_mode_soon=1.0
    )
    reactive = HybridHVACPolicy(metadata, action_spec)
    predictive = HybridHVACPolicy(
        metadata,
        action_spec,
        HybridControllerConfig(predictive_enabled=True),
    )

    reactive.get_action(observation)
    predictive.get_action(observation)
    observation[0] = (294.8 - 295.0) / 5.0
    reactive_action = reactive.get_action(observation)
    predictive_action = predictive.get_action(observation)

    assert reactive.modes["ahu_1"] is AHUMode.IDLE
    assert predictive.modes["ahu_1"] is AHUMode.HEATING
    assert reactive_action["discrete_action"][0] == 0
    assert predictive_action["discrete_action"][0] == 1


def test_reset_clears_mode_and_observation_history() -> None:
    metadata, action_spec, observation = _fixture(
        (295.2,), comfort_mode_soon=1.0
    )
    policy = HybridHVACPolicy(
        metadata,
        action_spec,
        HybridControllerConfig(predictive_enabled=True),
    )
    policy.get_action(observation)
    observation[0] = (294.8 - 295.0) / 5.0
    policy.get_action(observation)
    assert policy.modes["ahu_1"] is AHUMode.HEATING

    policy.reset()
    reset_action = policy.get_action(observation)

    assert policy.modes["ahu_1"] is AHUMode.IDLE
    assert reset_action["discrete_action"].tolist() == [0, 0]


def test_hysteresis_ablation_changes_activation_at_small_zone_error() -> None:
    metadata, action_spec, observation = _fixture((293.85,))
    hysteresis = HybridHVACPolicy(metadata, action_spec)
    no_hysteresis = HybridHVACPolicy(
        metadata,
        action_spec,
        HybridControllerConfig(hysteresis_enabled=False),
    )

    hysteresis_action = hysteresis.get_action(observation)
    no_hysteresis_action = no_hysteresis.get_action(observation)

    assert hysteresis.modes["ahu_1"] is AHUMode.IDLE
    assert no_hysteresis.modes["ahu_1"] is AHUMode.HEATING
    assert hysteresis_action["discrete_action"][0] == 0
    assert no_hysteresis_action["discrete_action"][0] == 1


def test_mixed_zone_demands_use_one_ahu_mode_and_do_not_heat_and_cool_together() -> None:
    metadata, action_spec, observation = _fixture((293.0, 300.0))
    policy = HybridHVACPolicy(metadata, action_spec)

    action = policy.get_action(observation)

    assert policy.modes["ahu_1"] is AHUMode.COOLING
    assert action["discrete_action"].tolist() == [1, 0]
    assert action["continuous_action"][6] == -1.0
    assert action["continuous_action"][8] == -1.0


def test_rejects_incomplete_or_duplicate_continuous_action_mapping() -> None:
    metadata, action_spec, _ = _fixture()
    metadata["zone_action_indices"]["VAV_1"][
        "reheat_valve_percentage_command"
    ] = 5

    with pytest.raises(ValueError, match="duplicate slots"):
        HybridHVACPolicy(metadata, action_spec)


def test_policy_initializes_from_actual_small_and_large_interface_inventory() -> None:
    project_root = Path(__file__).resolve().parents[3]
    inventory = json.loads(
        (project_root / "reports/eda/interface_inventory.json").read_text(
            encoding="utf-8"
        )
    )
    scenarios = inventory["scenarios"]
    selected = (
        min(scenarios, key=lambda item: item["topology"]["num_zones"]),
        max(scenarios, key=lambda item: item["topology"]["num_zones"]),
    )

    for scenario in selected:
        observation = scenario["observation"]
        action = scenario["action"]
        config_path = (
            project_root
            / "starter-kit"
            / scenario["scenario"]["config_path"]
        )
        config_text = config_path.read_text(encoding="utf-8")
        timezone = re.search(
            r'^time_zone\s*=\s*"([^"]+)"\s*$', config_text, re.MULTILINE
        )
        assert timezone is not None

        def schedule_hour(field: str) -> int:
            match = re.search(
                rf"^{field}\s*=\s*(\d+)\s*$", config_text, re.MULTILINE
            )
            assert match is not None
            return int(match.group(1))

        feature_metadata = {
            "observation_field_names": observation["observation_field_names"],
            "observation_normalization_metadata": observation[
                "normalization_metadata"
            ],
            "action_normalization_metadata": action["normalization_metadata"],
            "ahu_zone_assignments": scenario["topology"]["ahu_zone_assignments"],
            "n_continuous_action": action["spec"]["continuous_action"]["shape"][0],
            "n_discrete_action": action["spec"]["discrete_action"]["shape"][0],
            "temp_indices": action["index_groups"]["temperature"],
            "pressure_indices": action["index_groups"]["pressure"],
            "water_indices": action["index_groups"]["water"],
            "recirculation_indices": action["index_groups"]["recirculation"],
            "zone_action_indices": action["index_groups"]["zone"],
            "time_zone": timezone.group(1),
            "morning_start_hour": schedule_hour("morning_start_hour"),
            "evening_start_hour": schedule_hour("evening_start_hour"),
        }
        action_spec = {
            name: _ActionSpace(
                shape=tuple(spec["shape"]),
                low=np.asarray(spec["low"], dtype=np.float32),
                high=np.asarray(spec["high"], dtype=np.float32),
            )
            for name, spec in action["spec"].items()
        }

        policy = HybridHVACPolicy(feature_metadata, action_spec)

        assert policy.name == "hybrid"
        assert len(policy.modes) == scenario["topology"]["num_ahus"]
