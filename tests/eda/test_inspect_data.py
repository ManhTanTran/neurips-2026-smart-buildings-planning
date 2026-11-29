"""P1.1 inventory checks against the pinned official starter-kit checkout."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from research.eda.inspect_data import (
    InventoryError,
    build_inventory,
    write_inventory,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_ROOT = PROJECT_ROOT / "starter-kit"


@pytest.fixture(scope="module")
def inventory() -> dict:
    return build_inventory(STARTER_KIT_ROOT)


def test_manifest_counts_and_materialized_scenarios(inventory: dict) -> None:
    counts = inventory["counts"]
    manifest = yaml.safe_load(
        (STARTER_KIT_ROOT / "smart_buildings" / "training_set.yaml").read_text(
            encoding="utf-8"
        )
    )
    raw_pairs = manifest["scenarios"]
    expected_pairs = {
        (item["building"], item["weather"]) for item in raw_pairs
    }
    expected_buildings = {building for building, _ in expected_pairs}
    expected_weather = {weather for _, weather in expected_pairs}
    expected_csv_inputs = set()
    for weather in expected_weather:
        preset = yaml.safe_load(
            (
                STARTER_KIT_ROOT
                / "smart_buildings"
                / "weather"
                / f"{weather}.yaml"
            ).read_text(encoding="utf-8")
        )
        expected_csv_inputs.add(preset["weather_csv"])

    assert counts["available_building_definitions"] == len(
        list((STARTER_KIT_ROOT / "smart_buildings" / "buildings").glob("*.yaml"))
    )
    assert counts["training_buildings"] == len(expected_buildings)
    assert counts["available_weather_strips"] == len(
        list((STARTER_KIT_ROOT / "smart_buildings" / "weather").glob("*.yaml"))
    )
    assert counts["training_weather_strips"] == len(expected_weather)
    assert counts["available_weather_csv_files"] == len(
        list((STARTER_KIT_ROOT / "smart_buildings" / "weather" / "csv").glob("*.csv"))
    )
    assert counts["training_weather_csv_inputs"] == len(expected_csv_inputs)
    assert counts["training_scenario_entries"] == len(raw_pairs) == 30
    assert counts["unique_training_scenarios"] == len(expected_pairs)
    assert [
        (row["building"], row["weather"])
        for row in inventory["training_set"]["pairs"]
    ] == [(item["building"], item["weather"]) for item in raw_pairs]
    assert counts["materialized_scenario_directories"] == len(
        [
            path
            for building_dir in (
                STARTER_KIT_ROOT / "smart_buildings" / "training_scenarios"
            ).iterdir()
            if building_dir.is_dir()
            for path in building_dir.iterdir()
            if path.is_dir()
        ]
    )
    assert counts["complete_training_scenario_entries"] == len(raw_pairs)
    assert inventory["training_set"]["pairs"]
    assert not inventory["issues"]["duplicate_manifest_pairs"]
    assert not inventory["issues"]["reused_weather_strips"]
    assert not inventory["issues"]["missing_scenario_artifacts"]
    assert not inventory["issues"]["missing_building_definitions"]
    assert not inventory["issues"]["missing_weather_presets"]
    assert not inventory["issues"]["missing_weather_csv_files"]
    assert not inventory["issues"]["extra_materialized_scenarios"]


def test_missing_data_and_static_scope_are_explicit(inventory: dict) -> None:
    assert all(
        isinstance(entries, list) for entries in inventory["data_gaps"].values()
    )
    assert inventory["data_gaps"]["weather_csv_data_gaps"] == []
    assert inventory["source"]["read_only_scope"] == {
        "simulator_instantiated": False,
        "binary_map_payloads_loaded": False,
        "source_files_written": False,
    }
    not_extracted_items = {
        item["item"] for item in inventory["not_extracted"]
    }
    assert "runtime observation fields and action_spec" in not_extracted_items
    assert "floor_plan.npy and zone_map.npy array values" in not_extracted_items


def test_building_metadata_and_ahu_zone_mapping_are_derived(inventory: dict) -> None:
    training_buildings = [
        building
        for building in inventory["buildings"]
        if building["in_training_manifest"]
    ]
    assert training_buildings
    for building in training_buildings:
        assignments = building["ahu_zone_assignments"]
        assert building["num_floors"] is not None
        assert building["num_ahus_declared"] is not None
        assert assignments
        assert building["num_ahus_in_room_mapping"] == len(assignments)
        assert building["num_ahus_declared"] == len(assignments)
        assert building["num_zones_in_room_mapping"] == sum(
            len(zones) for zones in assignments.values()
        )
        assert building["mapping_consistent_across_scenarios"] is True


def test_weather_csv_inventory_matches_actual_headers(inventory: dict) -> None:
    csv_records = inventory["weather_csvs"]
    assert csv_records
    for record in csv_records:
        path = STARTER_KIT_ROOT / Path(record["path"])
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            header = next(csv.reader(handle))
        assert [column["name"] for column in record["columns"]] == header
        assert record["row_count"] > 0
        assert record["malformed_row_count"] == 0
    assert inventory["schema"]["building_yaml_fields"]
    assert inventory["schema"]["weather_preset_yaml_fields"]
    assert inventory["schema"]["scenario_config_yaml_fields"]


def test_report_round_trip_and_source_remains_unchanged(
    inventory: dict, tmp_path: Path
) -> None:
    manifest = STARTER_KIT_ROOT / "smart_buildings" / "training_set.yaml"
    before_hash = hashlib.sha256(manifest.read_bytes()).hexdigest()
    before_status = subprocess.check_output(
        ["git", "-C", str(STARTER_KIT_ROOT), "status", "--porcelain"],
        text=True,
    )

    output = write_inventory(
        inventory, tmp_path / "data_inventory.json", STARTER_KIT_ROOT
    )
    loaded = json.loads(output.read_text(encoding="utf-8"))

    assert loaded == inventory
    assert build_inventory(STARTER_KIT_ROOT) == inventory
    assert output.is_file()
    assert not output.is_relative_to(STARTER_KIT_ROOT)
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == before_hash
    after_status = subprocess.check_output(
        ["git", "-C", str(STARTER_KIT_ROOT), "status", "--porcelain"],
        text=True,
    )
    assert after_status == before_status


def test_inventory_refuses_output_inside_starter_kit(
    inventory: dict, tmp_path: Path
) -> None:
    with pytest.raises(InventoryError, match="outside the starter-kit"):
        write_inventory(
            inventory,
            STARTER_KIT_ROOT / "inventory.json",
            STARTER_KIT_ROOT,
        )
    assert not (STARTER_KIT_ROOT / "inventory.json").exists()
