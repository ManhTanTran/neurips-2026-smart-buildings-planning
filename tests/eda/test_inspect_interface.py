"""Contract checks for the reproducible runtime interface inventory."""

from __future__ import annotations

from pathlib import Path

import pytest

from research.eda.inspect_interface import (
    InterfaceInventoryError,
    select_representative_scenarios,
    validate_action_dimensions,
    write_inventory,
)


@pytest.fixture
def inventory() -> dict:
    return {
        "buildings": [
            {
                "name": "building_small",
                "in_training_manifest": True,
                "num_zones_in_room_mapping": 4,
            },
            {
                "name": "building_large",
                "in_training_manifest": True,
                "num_zones_in_room_mapping": 12,
            },
            {
                "name": "building_unused",
                "in_training_manifest": False,
                "num_zones_in_room_mapping": 1,
            },
        ],
        "training_set": {
            "pairs": [
                {"building": "building_large", "weather": "station_2"},
                {"building": "building_small", "weather": "station_1"},
            ]
        },
    }


def test_selects_zone_count_extremes_from_training_inventory(inventory: dict) -> None:
    selected = select_representative_scenarios(inventory)

    assert [(item["selection"], item["building"], item["weather"], item["zone_count"])
            for item in selected] == [
        ("fewest_zones", "building_small", "station_1", 4),
        ("most_zones", "building_large", "station_2", 12),
    ]


@pytest.mark.parametrize(
    ("ahu_count", "zone_count", "discrete_shape", "continuous_shape"),
    [
        (3, 30, (4,), (71,)),
        (9, 85, (10,), (199,)),
    ],
)
def test_validates_action_dimensions_from_runtime_topology(
    ahu_count: int,
    zone_count: int,
    discrete_shape: tuple[int, ...],
    continuous_shape: tuple[int, ...],
) -> None:
    result = validate_action_dimensions(
        ahu_count, zone_count, discrete_shape, continuous_shape
    )

    assert result == {
        "ahu_count": ahu_count,
        "zone_count": zone_count,
        "expected_discrete": ahu_count + 1,
        "actual_discrete": ahu_count + 1,
        "expected_continuous": 3 * ahu_count + 2 + 2 * zone_count,
        "actual_continuous": 3 * ahu_count + 2 + 2 * zone_count,
        "valid": True,
    }


def test_rejects_runtime_action_shape_that_disagrees_with_topology() -> None:
    with pytest.raises(InterfaceInventoryError, match="continuous_action"):
        validate_action_dimensions(3, 30, (4,), (70,))


def test_requires_training_building_scenario_pair(inventory: dict) -> None:
    inventory["training_set"]["pairs"] = [
        {"building": "building_large", "weather": "station_2"}
    ]

    with pytest.raises(InterfaceInventoryError, match="two distinct"):
        select_representative_scenarios(inventory)


def test_output_path_cannot_be_inside_starter_kit(tmp_path: Path) -> None:
    starter_kit = tmp_path / "starter-kit"
    starter_kit.mkdir()

    with pytest.raises(InterfaceInventoryError, match="outside starter-kit"):
        write_inventory(
            {"scenarios": []},
            starter_kit / "inventory.json",
            starter_kit_root=starter_kit,
        )
