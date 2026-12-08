"""Integration checks against the checked-in training data for P1.3."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from research.eda.plot_distributions import (
    EDAError,
    FIGURE_NAMES,
    build_eda_data,
    generate_figures,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STARTER_ROOT = PROJECT_ROOT / "starter-kit"
INVENTORY_PATH = PROJECT_ROOT / "reports" / "eda" / "data_inventory.json"


@pytest.fixture(scope="module")
def eda_data() -> dict:
    return build_eda_data(STARTER_ROOT, INVENTORY_PATH)


def test_inventory_counts_come_from_training_manifest(eda_data: dict) -> None:
    manifest_path = STARTER_ROOT / "smart_buildings" / "training_set.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    pairs = manifest["scenarios"]

    assert eda_data["counts"]["scenario_count"] == len(pairs)
    assert eda_data["counts"]["building_count"] == len(
        {item["building"] for item in pairs}
    )
    assert eda_data["counts"]["weather_strip_count"] == len(
        {item["weather"] for item in pairs}
    )
    assert eda_data["counts"]["weather_csv_count"] == len(
        {item["weather_csv"] for item in eda_data["weather_windows"]}
    )


def test_maps_topology_and_modeled_area_match_source_metadata(eda_data: dict) -> None:
    inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    by_name = {record["name"]: record for record in inventory["buildings"]}

    assert len(eda_data["buildings"]) > 0
    for building in eda_data["buildings"]:
        source = by_name[building["name"]]
        assert building["num_floors"] == source["num_floors"]
        assert building["floor_plan"].shape == building["zone_map"].shape
        assert set(np.unique(building["floor_plan"])).issubset({0, 1, 2})
        assert set(np.unique(building["zone_map"])).issubset({0, 1, 2})
        assert building["zone_cells"] == int(np.count_nonzero(building["zone_map"] == 0))
        expected_area = building["zone_cells"] * (
            building["control_volume_cm"] / 100.0
        ) ** 2
        assert building["modeled_floor_area_m2"] == pytest.approx(expected_area)
        assert sum(map(len, building["ahu_zone_assignments"].values())) == source[
            "num_zones_in_room_mapping"
        ]


def test_weather_windows_match_configured_start_and_duration(eda_data: dict) -> None:
    assert len(eda_data["weather_windows"]) == eda_data["counts"]["scenario_count"]
    for item in eda_data["weather_windows"]:
        frame = item["frame"]
        assert not frame.empty
        assert frame["Time"].min() >= item["start_utc"]
        assert frame["Time"].max() < item["end_utc_exclusive"]
        assert frame["OutdoorAirTemperatureC"].notna().all()
        assert frame["RelativeHumidityPct"].notna().all()
        assert frame["DaySinceEpisodeStart"].between(0, item["episode_days"]).all()
    assert len(eda_data["schedule_records"]) == eda_data["counts"]["scenario_count"]


def test_generates_each_planned_figure_as_png_and_svg(
    eda_data: dict, tmp_path: Path
) -> None:
    output_dir = tmp_path / "eda-figures"

    paths = generate_figures(eda_data, output_dir)

    assert len(paths) == 2 * len(FIGURE_NAMES)
    assert {path.name for path in paths} == {
        f"{name}.{extension}"
        for name in FIGURE_NAMES
        for extension in ("png", "svg")
    }
    assert all(path.is_file() and path.stat().st_size > 0 for path in paths)


def test_refuses_figure_output_inside_starter_kit(eda_data: dict) -> None:
    with pytest.raises(EDAError, match="outside starter-kit"):
        generate_figures(eda_data, STARTER_ROOT / "reports" / "figures")

