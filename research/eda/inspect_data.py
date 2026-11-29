"""Create a static, reproducible inventory of the shipped training data.

The script reads the starter-kit files and writes its report outside the
starter-kit checkout. It does not import or instantiate the simulator.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRAINING_MANIFEST = Path("smart_buildings/training_set.yaml")
SCENARIO_ARTIFACTS = ("config.gin", "config.yaml", "floor_plan.npy", "zone_map.npy")
BUILDING_REQUIRED_FIELDS = (
    "name",
    "seed",
    "floor_plan.num_floors",
    "ahu.num_ahus",
    "simulation.start_timestamp",
    "simulation.num_days_in_episode",
)
WEATHER_REQUIRED_FIELDS = (
    "name",
    "weather_csv",
    "convection_coefficient",
    "start_timestamp",
)
ROOM_ASSIGNMENT = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*_rooms)\s*=\s*(\[.*\])\s*$"
)


class InventoryError(RuntimeError):
    """Raised when the inventory cannot be built from its required inputs."""


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _safe_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise InventoryError(f"Could not read YAML {path}: {exc}") from exc


def _mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {str(key): child for key, child in value.items()}


def _at_path(value: Any, dotted_path: str) -> Any:
    current = value
    for key in dotted_path.split("."):
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def _flatten_fields(value: Any, prefix: str = "") -> set[str]:
    fields: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{prefix}.{key}" if prefix else str(key)
            fields.update(_flatten_fields(child, child_path))
    elif isinstance(value, list):
        if prefix:
            fields.add(prefix)
        for child in value:
            if isinstance(child, (dict, list)):
                fields.update(_flatten_fields(child, f"{prefix}[]"))
    elif prefix:
        fields.add(prefix)
    return fields


def _json_ready(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(key): _json_ready(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(child) for child in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _git_metadata(root: Path) -> dict[str, str | None]:
    if not (root / ".git").exists():
        return {"commit": None, "branch": None, "origin": None}

    def read_git(*args: str) -> str | None:
        try:
            result = subprocess.run(
                ["git", "-C", str(root), *args],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None

    return {
        "commit": read_git("rev-parse", "HEAD"),
        "branch": read_git("branch", "--show-current"),
        "origin": read_git("remote", "get-url", "origin"),
    }


def _discover_yaml_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.glob("*.yaml") if path.is_file())


def _index_yaml_documents(
    paths: list[Path],
    root: Path,
    name_field: str,
    duplicate_issue: list[dict[str, Any]],
    invalid_issue: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], set[str]]:
    index: dict[str, dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    schema_fields: set[str] = set()
    for path in paths:
        try:
            document = _mapping(_safe_yaml(path))
        except InventoryError as exc:
            invalid_issue.append({"source_file": _relative(path, root), "error": str(exc)})
            continue
        identifier = document.get(name_field)
        if not isinstance(identifier, str) or not identifier.strip():
            identifier = path.stem
        identifier = str(identifier)
        record = {
            "name": identifier,
            "source_file": _relative(path, root),
            "metadata": document,
            "schema_fields": sorted(_flatten_fields(document)),
        }
        schema_fields.update(record["schema_fields"])
        if identifier in index:
            duplicate_issue.append(
                {
                    "name": identifier,
                    "files": [index[identifier]["source_file"], record["source_file"]],
                }
            )
        else:
            index[identifier] = record
        records.append(record)
    return index, records, schema_fields


def _read_room_assignments(path: Path) -> tuple[dict[str, list[str]], list[str]]:
    assignments: dict[str, list[str]] = {}
    problems: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return assignments, [str(exc)]

    for line_number, line in enumerate(lines, start=1):
        match = ROOM_ASSIGNMENT.match(line)
        if not match:
            continue
        variable, expression = match.groups()
        ahu_id = variable[: -len("_rooms")]
        try:
            rooms = ast.literal_eval(expression)
        except (SyntaxError, ValueError) as exc:
            problems.append(f"line {line_number}: invalid room list ({exc})")
            continue
        if not isinstance(rooms, list) or any(not isinstance(room, str) for room in rooms):
            problems.append(f"line {line_number}: room assignment is not a list of strings")
            continue
        if ahu_id in assignments:
            problems.append(f"line {line_number}: duplicate assignment for {ahu_id}")
            continue
        assignments[ahu_id] = rooms
    return assignments, problems


def _read_csv_inventory(path: Path, root: Path) -> dict[str, Any]:
    try:
        handle = path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        return {
            "path": _relative(path, root),
            "read_error": str(exc),
            "columns": [],
            "row_count": 0,
        }

    with handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            return {
                "path": _relative(path, root),
                "columns": [],
                "row_count": 0,
                "empty_file": True,
                "malformed_row_count": 0,
            }

        states = [
            {
                "index": index,
                "name": name,
                "display_name": name.strip() or f"<unnamed_{index + 1}>",
                "nonempty_values": 0,
                "missing_values": 0,
                "numeric_values": 0,
                "nonnumeric_values": 0,
                "numeric_min": None,
                "numeric_max": None,
                "_unique": set(),
                "_samples": [],
            }
            for index, name in enumerate(header)
        ]
        row_count = 0
        malformed_row_count = 0
        extra_value_count = 0
        for row in reader:
            row_count += 1
            if len(row) != len(header):
                malformed_row_count += 1
            if len(row) > len(header):
                extra_value_count += len(row) - len(header)
            for index, state in enumerate(states):
                value = row[index].strip() if index < len(row) else ""
                if not value:
                    state["missing_values"] += 1
                    continue
                state["nonempty_values"] += 1
                state["_unique"].add(value)
                if len(state["_samples"]) < 3 and value not in state["_samples"]:
                    state["_samples"].append(value)
                try:
                    numeric = float(value)
                except ValueError:
                    state["nonnumeric_values"] += 1
                    continue
                if not math.isfinite(numeric):
                    state["nonnumeric_values"] += 1
                    continue
                state["numeric_values"] += 1
                if state["numeric_min"] is None or numeric < state["numeric_min"]:
                    state["numeric_min"] = numeric
                if state["numeric_max"] is None or numeric > state["numeric_max"]:
                    state["numeric_max"] = numeric

        columns = []
        for state in states:
            state["unique_value_count"] = len(state.pop("_unique"))
            state["sample_values"] = state.pop("_samples")
            columns.append(state)

        header_counts = Counter(name for name in header if name.strip())
        return {
            "path": _relative(path, root),
            "columns": columns,
            "unnamed_header_indices": [
                index for index, name in enumerate(header) if not name.strip()
            ],
            "duplicate_headers": sorted(
                name for name, count in header_counts.items() if count > 1
            ),
            "row_count": row_count,
            "malformed_row_count": malformed_row_count,
            "extra_value_count": extra_value_count,
            "empty_file": False,
        }


def _assignment_counts(assignments: dict[str, list[str]]) -> tuple[int, list[str]]:
    occurrences = Counter(room for rooms in assignments.values() for room in rooms)
    duplicates = sorted(room for room, count in occurrences.items() if count > 1)
    return len(occurrences), duplicates


def _canonical_assignments(assignments: dict[str, list[str]]) -> str:
    normalized = {
        ahu: sorted(rooms) for ahu, rooms in sorted(assignments.items())
    }
    return json.dumps(normalized, sort_keys=True, separators=(",", ":"))


def _safe_child(base: Path, relative_value: Any) -> Path | None:
    if not isinstance(relative_value, str) or not relative_value.strip():
        return None
    candidate = (base / relative_value).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError:
        return None
    return candidate


def build_inventory(starter_kit_root: Path | str) -> dict[str, Any]:
    """Read the manifest and source assets, returning a JSON-ready inventory."""
    root = Path(starter_kit_root).expanduser().resolve()
    manifest_path = root / TRAINING_MANIFEST
    if not manifest_path.is_file():
        raise InventoryError(f"Training manifest not found: {manifest_path}")
    manifest_document = _mapping(_safe_yaml(manifest_path))
    raw_scenarios = manifest_document.get("scenarios")
    if not isinstance(raw_scenarios, list):
        raise InventoryError(
            f"Expected a scenarios list in {manifest_path.as_posix()}"
        )

    issues: dict[str, list[dict[str, Any]]] = {
        "invalid_manifest_entries": [],
        "invalid_building_yaml_documents": [],
        "invalid_weather_yaml_documents": [],
        "duplicate_building_definition_names": [],
        "duplicate_weather_preset_names": [],
        "duplicate_manifest_pairs": [],
        "reused_weather_strips": [],
        "missing_building_definitions": [],
        "missing_weather_presets": [],
        "missing_weather_csv_files": [],
        "unsafe_weather_csv_paths": [],
        "missing_scenario_artifacts": [],
        "invalid_scenario_configs": [],
        "invalid_room_assignments": [],
        "duplicate_zone_assignments": [],
        "building_mapping_inconsistencies": [],
        "ahu_count_mismatches": [],
        "extra_materialized_scenarios": [],
        "building_yaml_missing_fields": [],
        "weather_yaml_missing_fields": [],
        "weather_csv_data_gaps": [],
    }

    manifest_pairs: list[dict[str, Any]] = []
    for index, item in enumerate(raw_scenarios):
        if not isinstance(item, dict):
            issues["invalid_manifest_entries"].append(
                {"entry_index": index, "reason": "entry is not a mapping"}
            )
            continue
        building = item.get("building")
        weather = item.get("weather")
        if not isinstance(building, str) or not building.strip():
            issues["invalid_manifest_entries"].append(
                {"entry_index": index, "reason": "missing or invalid building"}
            )
            continue
        if not isinstance(weather, str) or not weather.strip():
            issues["invalid_manifest_entries"].append(
                {"entry_index": index, "reason": "missing or invalid weather"}
            )
            continue
        manifest_pairs.append(
            {"manifest_index": index, "building": building, "weather": weather}
        )

    pair_counts = Counter((row["building"], row["weather"]) for row in manifest_pairs)
    issues["duplicate_manifest_pairs"] = [
        {"building": building, "weather": weather, "occurrences": count}
        for (building, weather), count in sorted(pair_counts.items())
        if count > 1
    ]
    weather_counts = Counter(row["weather"] for row in manifest_pairs)
    issues["reused_weather_strips"] = [
        {"weather": weather, "occurrences": count}
        for weather, count in sorted(weather_counts.items())
        if count > 1
    ]

    buildings_dir = root / "smart_buildings" / "buildings"
    building_index, building_records, building_schema = _index_yaml_documents(
        _discover_yaml_files(buildings_dir),
        root,
        "name",
        issues["duplicate_building_definition_names"],
        issues["invalid_building_yaml_documents"],
    )
    weather_dir = root / "smart_buildings" / "weather"
    weather_index, weather_records, weather_schema = _index_yaml_documents(
        _discover_yaml_files(weather_dir),
        root,
        "name",
        issues["duplicate_weather_preset_names"],
        issues["invalid_weather_yaml_documents"],
    )

    training_building_ids = list(dict.fromkeys(row["building"] for row in manifest_pairs))
    training_weather_ids = list(dict.fromkeys(row["weather"] for row in manifest_pairs))
    for name in training_building_ids:
        if name not in building_index:
            issues["missing_building_definitions"].append({"building": name})
    for name in training_weather_ids:
        if name not in weather_index:
            issues["missing_weather_presets"].append({"weather": name})

    csv_dir = weather_dir / "csv"
    csv_paths: dict[Path, set[str]] = {}
    for path in sorted(csv_dir.glob("*.csv")) if csv_dir.is_dir() else []:
        csv_paths.setdefault(path.resolve(), set()).add("weather/csv discovery")

    weather_csv_resolution: dict[str, Path | None] = {}
    for record in weather_records:
        missing_fields = [
            field
            for field in WEATHER_REQUIRED_FIELDS
            if _at_path(record["metadata"], field) is None
        ]
        if missing_fields:
            issues["weather_yaml_missing_fields"].append(
                {"weather": record["name"], "fields": missing_fields}
            )
        raw_path = record["metadata"].get("weather_csv")
        resolved = _safe_child(weather_dir, raw_path)
        weather_csv_resolution[record["name"]] = resolved
        if raw_path is not None and resolved is None:
            issues["unsafe_weather_csv_paths"].append(
                {"weather": record["name"], "weather_csv": str(raw_path)}
            )
            continue
        if resolved is None:
            continue
        csv_paths.setdefault(resolved, set()).add(
            f"weather preset {record['name']}"
        )
        if not resolved.is_file():
            issues["missing_weather_csv_files"].append(
                {
                    "weather": record["name"],
                    "weather_csv": str(raw_path),
                    "resolved_path": str(resolved),
                }
            )

    # Check required building metadata using paths observed in the shipped YAML.
    for record in building_records:
        missing_fields = [
            field
            for field in BUILDING_REQUIRED_FIELDS
            if _at_path(record["metadata"], field) is None
        ]
        if missing_fields:
            issues["building_yaml_missing_fields"].append(
                {"building": record["name"], "fields": missing_fields}
            )

    csv_inventories: dict[str, dict[str, Any]] = {}
    resolved_csv_index: dict[Path, dict[str, Any]] = {}
    for path, discovered_from in sorted(
        csv_paths.items(), key=lambda item: _relative(item[0], root)
    ):
        if not path.is_file():
            continue
        summary = _read_csv_inventory(path, root)
        summary["referenced_by"] = sorted(discovered_from)
        csv_inventories[summary["path"]] = summary
        resolved_csv_index[path] = summary
        for column in summary.get("columns", []):
            if column["missing_values"]:
                issues["weather_csv_data_gaps"].append(
                    {
                        "path": summary["path"],
                        "column": column["display_name"],
                        "missing_values": column["missing_values"],
                        "row_count": summary["row_count"],
                    }
                )

    scenario_root = root / "smart_buildings" / "training_scenarios"
    materialized_pairs: set[tuple[str, str]] = set()
    if scenario_root.is_dir():
        for building_dir in sorted(path for path in scenario_root.iterdir() if path.is_dir()):
            for weather_path in sorted(
                path for path in building_dir.iterdir() if path.is_dir()
            ):
                materialized_pairs.add((building_dir.name, weather_path.name))
    manifest_pair_set = {
        (row["building"], row["weather"]) for row in manifest_pairs
    }
    issues["extra_materialized_scenarios"] = [
        {"building": building, "weather": weather}
        for building, weather in sorted(materialized_pairs - manifest_pair_set)
    ]

    scenario_records: list[dict[str, Any]] = []
    scenario_schema: set[str] = set()
    assignments_by_building: dict[str, list[dict[str, list[str]]]] = defaultdict(list)
    for pair in manifest_pairs:
        building = pair["building"]
        weather = pair["weather"]
        scenario_dir = scenario_root / building / weather
        artifact_paths = {
            name: scenario_dir / name for name in SCENARIO_ARTIFACTS
        }
        artifact_status = {
            name: path.is_file() for name, path in artifact_paths.items()
        }
        missing_artifacts = [
            name for name, exists in artifact_status.items() if not exists
        ]
        if missing_artifacts:
            issues["missing_scenario_artifacts"].append(
                {
                    "building": building,
                    "weather": weather,
                    "missing_files": missing_artifacts,
                }
            )

        scenario_config: dict[str, Any] = {}
        config_yaml = artifact_paths["config.yaml"]
        if config_yaml.is_file():
            try:
                scenario_config = _mapping(_safe_yaml(config_yaml))
                scenario_schema.update(_flatten_fields(scenario_config))
            except InventoryError as exc:
                issues["invalid_scenario_configs"].append(
                    {"building": building, "weather": weather, "error": str(exc)}
                )

        gin_path = artifact_paths["config.gin"]
        assignments: dict[str, list[str]] = {}
        assignment_problems: list[str] = []
        if gin_path.is_file():
            assignments, assignment_problems = _read_room_assignments(gin_path)
            if assignment_problems:
                issues["invalid_room_assignments"].append(
                    {
                        "building": building,
                        "weather": weather,
                        "problems": assignment_problems,
                    }
                )
        if assignments:
            assignments_by_building[building].append(assignments)
        zone_count, duplicate_zones = _assignment_counts(assignments)
        if duplicate_zones:
            issues["duplicate_zone_assignments"].append(
                {
                    "building": building,
                    "weather": weather,
                    "zone_ids": duplicate_zones,
                }
            )

        building_metadata = building_index.get(building, {}).get("metadata", {})
        floor_count = _at_path(building_metadata, "floor_plan.num_floors")
        floor_source = "building YAML" if floor_count is not None else None
        if floor_count is None:
            floor_count = _at_path(scenario_config, "floor_plan.num_floors")
            if floor_count is not None:
                floor_source = "scenario config.yaml"

        declared_ahu_count = _at_path(building_metadata, "ahu.num_ahus")
        ahu_source = "building YAML" if declared_ahu_count is not None else None
        if declared_ahu_count is None:
            declared_ahu_count = _at_path(scenario_config, "ahu.num_ahus")
            if declared_ahu_count is not None:
                ahu_source = "scenario config.yaml"

        mapped_ahu_count = len(assignments) if assignments else None
        if (
            declared_ahu_count is not None
            and mapped_ahu_count is not None
            and int(declared_ahu_count) != mapped_ahu_count
        ):
            issues["ahu_count_mismatches"].append(
                {
                    "building": building,
                    "weather": weather,
                    "declared_ahu_count": declared_ahu_count,
                    "mapped_ahu_count": mapped_ahu_count,
                }
            )

        weather_record = weather_index.get(weather)
        weather_csv_path = (
            weather_csv_resolution.get(weather) if weather_record else None
        )
        weather_csv_relative = (
            _relative(weather_csv_path, root)
            if weather_csv_path is not None
            else None
        )
        scenario_records.append(
            {
                **pair,
                "scenario_directory": _relative(scenario_dir, root),
                "artifact_files": artifact_status,
                "complete": not missing_artifacts,
                "scenario_config_name": scenario_config.get("name"),
                "metadata": {
                    "num_floors": floor_count,
                    "num_floors_source": floor_source,
                    "num_ahus_declared": declared_ahu_count,
                    "num_ahus_source": ahu_source,
                    "num_ahus_in_room_mapping": mapped_ahu_count,
                    "num_zones_in_room_mapping": zone_count if assignments else None,
                    "ahu_zone_assignments": assignments or None,
                    "duplicate_zone_ids": duplicate_zones,
                    "weather_csv": weather_csv_relative,
                },
            }
        )

    # Build a per-building view without assuming the number of AHUs or zones.
    all_building_ids = list(
        dict.fromkeys([record["name"] for record in building_records] + training_building_ids)
    )
    buildings: list[dict[str, Any]] = []
    for name in all_building_ids:
        definition = building_index.get(name)
        related_scenarios = [
            row for row in scenario_records if row["building"] == name
        ]
        maps = assignments_by_building.get(name, [])
        canonical_maps = {_canonical_assignments(mapping) for mapping in maps}
        mapping_consistent = len(canonical_maps) <= 1 if maps else None
        if len(canonical_maps) > 1:
            issues["building_mapping_inconsistencies"].append(
                {
                    "building": name,
                    "scenario_count_with_mapping": len(maps),
                    "distinct_mapping_count": len(canonical_maps),
                }
            )
        representative_map = maps[0] if maps else None
        zone_count, duplicate_zones = (
            _assignment_counts(representative_map) if representative_map else (None, [])
        )
        raw_metadata = definition["metadata"] if definition else {}
        floor_count = _at_path(raw_metadata, "floor_plan.num_floors")
        declared_ahu_count = _at_path(raw_metadata, "ahu.num_ahus")
        if related_scenarios and floor_count is None:
            floor_count = related_scenarios[0]["metadata"]["num_floors"]
        if related_scenarios and declared_ahu_count is None:
            declared_ahu_count = related_scenarios[0]["metadata"]["num_ahus_declared"]
        buildings.append(
            {
                "name": name,
                "in_training_manifest": name in training_building_ids,
                "definition_available": definition is not None,
                "source_file": definition["source_file"] if definition else None,
                "metadata": raw_metadata or None,
                "num_floors": floor_count,
                "num_ahus_declared": declared_ahu_count,
                "num_ahus_in_room_mapping": (
                    len(representative_map) if representative_map else None
                ),
                "num_zones_in_room_mapping": zone_count,
                "ahu_zone_assignments": representative_map,
                "mapping_scenario_count": len(maps),
                "mapping_consistent_across_scenarios": mapping_consistent,
                "duplicate_zone_ids": duplicate_zones,
                "training_scenario_count": len(related_scenarios),
            }
        )

    weather_strip_names = list(
        dict.fromkeys([record["name"] for record in weather_records] + training_weather_ids)
    )
    weather_strips: list[dict[str, Any]] = []
    for name in weather_strip_names:
        definition = weather_index.get(name)
        raw_metadata = definition["metadata"] if definition else {}
        csv_path = weather_csv_resolution.get(name)
        csv_relative = _relative(csv_path, root) if csv_path is not None else None
        weather_strips.append(
            {
                "name": name,
                "in_training_manifest": name in training_weather_ids,
                "preset_available": definition is not None,
                "source_file": definition["source_file"] if definition else None,
                "metadata": raw_metadata or None,
                "weather_csv": csv_relative,
                "weather_csv_available": bool(csv_path and csv_path.is_file()),
            }
        )

    training_csv_paths = {
        weather_csv_resolution[name].resolve()
        for name in training_weather_ids
        if name in weather_csv_resolution
        and weather_csv_resolution[name] is not None
        and weather_csv_resolution[name].is_file()
    }
    available_csv_files = [
        path
        for path in sorted(csv_dir.glob("*.csv"))
        if path.is_file()
    ] if csv_dir.is_dir() else []

    counts = {
        "available_building_definitions": len(building_records),
        "training_buildings": len(training_building_ids),
        "available_weather_strips": len(weather_records),
        "training_weather_strips": len(training_weather_ids),
        "available_weather_csv_files": len(available_csv_files),
        "training_weather_csv_inputs": len(training_csv_paths),
        "training_scenario_entries": len(manifest_pairs),
        "unique_training_scenarios": len(manifest_pair_set),
        "materialized_scenario_directories": len(materialized_pairs),
        "complete_training_scenario_entries": sum(
            1 for row in scenario_records if row["complete"]
        ),
    }

    data_gaps = {
        "missing_building_definitions": issues["missing_building_definitions"],
        "missing_weather_presets": issues["missing_weather_presets"],
        "missing_weather_csv_files": issues["missing_weather_csv_files"],
        "missing_scenario_artifacts": issues["missing_scenario_artifacts"],
        "building_yaml_missing_fields": issues["building_yaml_missing_fields"],
        "weather_yaml_missing_fields": issues["weather_yaml_missing_fields"],
        "weather_csv_data_gaps": issues["weather_csv_data_gaps"],
    }

    report = {
        "inventory_schema_version": 1,
        "source": {
            "starter_kit_path": root.name,
            "training_manifest": TRAINING_MANIFEST.as_posix(),
            "git": _git_metadata(root),
            "read_only_scope": {
                "simulator_instantiated": False,
                "binary_map_payloads_loaded": False,
                "source_files_written": False,
            },
        },
        "counts": counts,
        "training_set": {
            "manifest_entry_count": len(raw_scenarios),
            "valid_entry_count": len(manifest_pairs),
            "pairs": manifest_pairs,
            "distinct_buildings": training_building_ids,
            "distinct_weather_strips": training_weather_ids,
        },
        "schema": {
            "building_yaml_fields": sorted(building_schema),
            "weather_preset_yaml_fields": sorted(weather_schema),
            "scenario_config_yaml_fields": sorted(scenario_schema),
        },
        "buildings": buildings,
        "weather_strips": weather_strips,
        "weather_csvs": sorted(
            csv_inventories.values(), key=lambda row: row["path"]
        ),
        "scenarios": scenario_records,
        "issues": issues,
        "data_gaps": data_gaps,
        "not_extracted": [
            {
                "item": "runtime observation fields and action_spec",
                "reason": "requires environment/runtime inspection; reserved for P1.2",
            },
            {
                "item": "floor_plan.npy and zone_map.npy array values",
                "reason": "P1.1 checks these artifacts exist; zone count and AHU mapping come from config.gin room assignments",
            },
            {
                "item": "exact conditioned floor area and per-floor zone geometry",
                "reason": "building YAML contains generator parameters; binary maps were not decoded",
            },
        ],
    }
    return _json_ready(report)


def write_inventory(
    report: dict[str, Any], output_path: Path | str, starter_kit_root: Path | str
) -> Path:
    """Write JSON outside the source checkout to keep source data read-only."""
    source_root = Path(starter_kit_root).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()
    try:
        output.relative_to(source_root)
    except ValueError:
        pass
    else:
        raise InventoryError(
            f"Output must be outside the starter-kit source checkout: {output}"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n",
        encoding="utf-8",
    )
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a read-only inventory of Smart Buildings training data."
    )
    parser.add_argument(
        "--starter-kit-root",
        type=Path,
        default=PROJECT_ROOT / "starter-kit",
        help="starter-kit checkout (default: <project-root>/starter-kit)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "reports" / "eda" / "data_inventory.json",
        help="JSON output path outside the starter-kit checkout",
    )
    args = parser.parse_args(argv)

    try:
        report = build_inventory(args.starter_kit_root)
        output = write_inventory(report, args.output, args.starter_kit_root)
    except InventoryError as exc:
        print(f"Inventory error: {exc}", file=sys.stderr)
        return 2

    counts = report["counts"]
    issue_count = sum(len(items) for items in report["issues"].values())
    print(f"Inventory written: {output}")
    print(
        "Counts: "
        f"{counts['available_building_definitions']} building definitions, "
        f"{counts['available_weather_strips']} weather strips, "
        f"{counts['training_scenario_entries']} manifest scenarios, "
        f"{counts['complete_training_scenario_entries']} complete scenarios"
    )
    print(f"Issue records: {issue_count}")
    return 1 if issue_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
