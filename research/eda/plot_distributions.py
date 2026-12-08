"""Create reproducible EDA figures from the pinned Smart Buildings data.

The script reads the training manifest, P1.1 inventory, scenario configs and
materialized floor/zone maps. All outputs are written outside the starter-kit
checkout; no simulator or training code is imported.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STARTER_KIT = PROJECT_ROOT / "starter-kit"
DEFAULT_INVENTORY = PROJECT_ROOT / "reports" / "eda" / "data_inventory.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "eda" / "figures"
CONTROL_VOLUME_PATTERN = re.compile(
    r"^\s*control_volume_cm\s*=\s*"
    r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*$",
    re.MULTILINE,
)
FIGURE_NAMES = (
    "inventory_counts",
    "building_maps",
    "zones_per_ahu",
    "floor_area",
    "material_profiles",
    "weather_windows",
    "setpoint_envelopes",
)


class EDAError(RuntimeError):
    """Raised when source data is incomplete or inconsistent."""


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EDAError(f"Could not read YAML {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise EDAError(f"Expected a YAML mapping in {path}")
    return value


def _inside(root: Path, relative_path: str | Path) -> Path:
    """Resolve a source path and reject path traversal outside its checkout."""
    root = root.resolve()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise EDAError(f"Source path escapes starter-kit checkout: {relative_path}")
    return candidate


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EDAError(f"Expected a mapping for {label}")
    return value


def _source_manifest(starter_root: Path) -> list[dict[str, str]]:
    manifest_path = starter_root / "smart_buildings" / "training_set.yaml"
    manifest = _read_yaml(manifest_path)
    scenarios = manifest.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        raise EDAError(f"No scenarios found in {manifest_path}")
    pairs: list[dict[str, str]] = []
    for index, scenario in enumerate(scenarios):
        scenario = _require_mapping(scenario, f"manifest scenarios[{index}]")
        building = scenario.get("building")
        weather = scenario.get("weather")
        if not isinstance(building, str) or not isinstance(weather, str):
            raise EDAError(f"Invalid building/weather pair at manifest index {index}")
        pairs.append({"building": building, "weather": weather})
    return pairs


def _load_map(path: Path, label: str) -> np.ndarray:
    if not path.is_file():
        raise EDAError(f"Missing {label}: {path}")
    try:
        array = np.load(path, allow_pickle=False)
    except (OSError, ValueError) as exc:
        raise EDAError(f"Could not load {label} {path}: {exc}") from exc
    if array.ndim != 2 or not np.issubdtype(array.dtype, np.number):
        raise EDAError(f"Expected a numeric 2-D {label}: {path}")
    if not np.isfinite(array).all():
        raise EDAError(f"Non-finite values in {label}: {path}")
    values = set(np.unique(array).tolist())
    if not values.issubset({0, 1, 2}):
        raise EDAError(f"Unexpected category codes in {label}: {sorted(values)}")
    return array


def _cell_size_cm(config_gin: Path) -> float:
    try:
        text = config_gin.read_text(encoding="utf-8")
    except OSError as exc:
        raise EDAError(f"Could not read scenario config {config_gin}: {exc}") from exc
    match = CONTROL_VOLUME_PATTERN.search(text)
    if not match:
        raise EDAError(f"control_volume_cm not found in {config_gin}")
    value = float(match.group(1))
    if not math.isfinite(value) or value <= 0:
        raise EDAError(f"Invalid control_volume_cm in {config_gin}: {value}")
    return value


def _utc_timestamp(value: Any, label: str) -> pd.Timestamp:
    if value is None or value == "":
        raise EDAError(f"Missing timestamp for {label}")
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def _temperature_column(frame: pd.DataFrame) -> tuple[str, str]:
    names = {str(column).casefold(): str(column) for column in frame.columns}
    if "tempc" in names:
        return names["tempc"], "C"
    if "tempf" in names:
        return names["tempf"], "F"
    raise EDAError("Weather CSV has neither a TempC nor a TempF column")


def build_eda_data(
    starter_root: Path = DEFAULT_STARTER_KIT,
    inventory_path: Path = DEFAULT_INVENTORY,
) -> dict[str, Any]:
    """Read and validate source records used by the P1.3 figures."""
    starter_root = starter_root.resolve()
    try:
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EDAError(f"Could not read P1.1 inventory {inventory_path}: {exc}") from exc

    manifest_pairs = _source_manifest(starter_root)
    inventory_scenarios = inventory.get("scenarios")
    if not isinstance(inventory_scenarios, list):
        raise EDAError("P1.1 inventory has no scenario list")
    scenario_index: dict[tuple[str, str], dict[str, Any]] = {}
    for record in inventory_scenarios:
        key = (record.get("building"), record.get("weather"))
        if key in scenario_index:
            raise EDAError(f"Duplicate scenario in P1.1 inventory: {key}")
        scenario_index[key] = record
    manifest_keys = [(item["building"], item["weather"]) for item in manifest_pairs]
    if len(set(manifest_keys)) != len(manifest_keys):
        raise EDAError("training_set.yaml contains duplicate scenario pairs")
    if set(manifest_keys) != set(scenario_index):
        raise EDAError("P1.1 scenario inventory does not match training_set.yaml")

    building_index = {
        record.get("name"): record for record in inventory.get("buildings", [])
    }
    scenario_records: list[dict[str, Any]] = []
    for manifest_index, pair in enumerate(manifest_pairs):
        key = (pair["building"], pair["weather"])
        record = scenario_index[key]
        if not record.get("complete"):
            raise EDAError(f"Incomplete materialized scenario: {key}")
        scenario_dir = _inside(starter_root, record["scenario_directory"])
        config_path = scenario_dir / "config.yaml"
        config = _read_yaml(config_path)
        scenario_records.append(
            {
                **pair,
                "manifest_index": manifest_index,
                "inventory_record": record,
                "scenario_dir": scenario_dir,
                "config": config,
                "config_path": config_path,
            }
        )

    building_records: list[dict[str, Any]] = []
    first_scenario_by_building: dict[str, dict[str, Any]] = {}
    for scenario in scenario_records:
        first_scenario_by_building.setdefault(scenario["building"], scenario)

    for building_name in sorted(first_scenario_by_building):
        if building_name not in building_index:
            raise EDAError(f"Building absent from P1.1 inventory: {building_name}")
        inventory_record = building_index[building_name]
        building_path = _inside(starter_root, inventory_record["source_file"])
        building_config = _read_yaml(building_path)
        first_scenario = first_scenario_by_building[building_name]
        scenario_dir = first_scenario["scenario_dir"]
        floor_plan = _load_map(scenario_dir / "floor_plan.npy", "floor plan")
        zone_map = _load_map(scenario_dir / "zone_map.npy", "zone map")
        if floor_plan.shape != zone_map.shape:
            raise EDAError(f"Floor and zone map shapes differ for {building_name}")

        # These maps are expected to describe the building, independent of
        # weather. Check every shipped pair before choosing one for display.
        matching_scenarios = [
            item for item in scenario_records if item["building"] == building_name
        ]
        for scenario in matching_scenarios[1:]:
            other_floor = _load_map(
                scenario["scenario_dir"] / "floor_plan.npy", "floor plan"
            )
            other_zone = _load_map(
                scenario["scenario_dir"] / "zone_map.npy", "zone map"
            )
            if not np.array_equal(floor_plan, other_floor) or not np.array_equal(
                zone_map, other_zone
            ):
                raise EDAError(
                    f"Floor/zone maps vary across weather scenarios for {building_name}"
                )

        control_volume_cm = _cell_size_cm(scenario_dir / "config.gin")
        zone_cells = int(np.count_nonzero(zone_map == 0))
        cell_area_m2 = (control_volume_cm / 100.0) ** 2
        metadata = inventory_record.get("metadata", {})
        floor_meta = metadata.get("floor_plan", {})
        building_records.append(
            {
                "name": building_name,
                "source_file": inventory_record["source_file"],
                "scenario": f"{building_name}/{first_scenario['weather']}",
                "scenario_dir": first_scenario["inventory_record"][
                    "scenario_directory"
                ],
                "num_floors": floor_meta.get("num_floors"),
                "width_cells": floor_meta.get("width"),
                "height_cells": floor_meta.get("height"),
                "floor_plan": floor_plan,
                "zone_map": zone_map,
                "zone_cells": zone_cells,
                "control_volume_cm": control_volume_cm,
                "modeled_floor_area_m2": zone_cells * cell_area_m2,
                "ahu_zone_assignments": inventory_record.get(
                    "ahu_zone_assignments", {}
                ),
                "materials": building_config.get("materials", {}),
            }
        )

    weather_frame_cache: dict[Path, pd.DataFrame] = {}
    weather_windows: list[dict[str, Any]] = []
    schedule_records: list[dict[str, Any]] = []
    for scenario in scenario_records:
        config = scenario["config"]
        sim_config = config.get("simulation", {})
        weather_config = config.get("weather", {})
        schedule = config.get("setpoint_schedule", {})
        schedule_records.append(
            {
                "building": scenario["building"],
                "weather": scenario["weather"],
                "schedule": schedule if isinstance(schedule, dict) else {},
            }
        )

        inventory_record = scenario["inventory_record"]
        weather_relative = inventory_record.get("metadata", {}).get("weather_csv")
        if not weather_relative:
            preset_path = _inside(
                starter_root,
                Path("smart_buildings") / "weather" / f"{scenario['weather']}.yaml",
            )
            preset = _read_yaml(preset_path)
            raw_csv = preset.get("weather_csv")
            if not raw_csv:
                raise EDAError(f"Weather CSV is not configured for {scenario['weather']}")
            weather_relative = str(
                Path("smart_buildings") / "weather" / raw_csv
            )
        weather_path = _inside(starter_root, weather_relative)
        if weather_path not in weather_frame_cache:
            if not weather_path.is_file():
                raise EDAError(f"Weather CSV does not exist: {weather_path}")
            try:
                frame = pd.read_csv(weather_path)
            except (OSError, pd.errors.ParserError) as exc:
                raise EDAError(f"Could not parse weather CSV {weather_path}: {exc}") from exc
            if "Time" not in frame.columns:
                raise EDAError(f"Weather CSV has no Time column: {weather_path}")
            frame = frame.copy()
            frame["Time"] = pd.to_datetime(frame["Time"], utc=True, errors="coerce")
            if frame["Time"].isna().any():
                raise EDAError(f"Weather CSV has unparseable timestamps: {weather_path}")
            temp_column, temp_unit = _temperature_column(frame)
            humidity_column = next(
                (col for col in frame.columns if str(col).casefold() == "humidity"),
                None,
            )
            if humidity_column is None:
                raise EDAError(f"Weather CSV has no humidity column: {weather_path}")
            frame[temp_column] = pd.to_numeric(frame[temp_column], errors="coerce")
            frame[humidity_column] = pd.to_numeric(
                frame[humidity_column], errors="coerce"
            )
            if frame[[temp_column, humidity_column]].isna().any().any():
                raise EDAError(f"Weather CSV has nonnumeric weather values: {weather_path}")
            weather_frame_cache[weather_path] = frame
        frame = weather_frame_cache[weather_path]
        temp_column, temp_unit = _temperature_column(frame)
        humidity_column = next(
            col for col in frame.columns if str(col).casefold() == "humidity"
        )

        start_value = weather_config.get("start_timestamp") or sim_config.get(
            "start_timestamp"
        )
        start = _utc_timestamp(start_value, f"{scenario['building']}/{scenario['weather']}")
        days = sim_config.get("num_days_in_episode")
        if not isinstance(days, (int, float)) or days <= 0 or int(days) != days:
            raise EDAError(
                f"Invalid episode length for {scenario['building']}/{scenario['weather']}: {days}"
            )
        end = start + pd.Timedelta(days=int(days))
        window = frame.loc[(frame["Time"] >= start) & (frame["Time"] < end)].copy()
        if window.empty:
            raise EDAError(
                f"Weather CSV has no rows in configured episode window for "
                f"{scenario['building']}/{scenario['weather']}"
            )
        if temp_unit == "F":
            temperature_c = (window[temp_column] - 32.0) * (5.0 / 9.0)
        else:
            temperature_c = window[temp_column]
        window["OutdoorAirTemperatureC"] = temperature_c
        window["RelativeHumidityPct"] = window[humidity_column]
        window["DaySinceEpisodeStart"] = (
            window["Time"] - start
        ).dt.total_seconds() / 86400.0
        weather_windows.append(
            {
                "building": scenario["building"],
                "weather": scenario["weather"],
                "weather_csv": weather_path.relative_to(starter_root).as_posix(),
                "temperature_source_column": temp_column,
                "temperature_source_unit": temp_unit,
                "start_utc": start,
                "end_utc_exclusive": end,
                "episode_days": int(days),
                "frame": window,
            }
        )

    used_weather_files = {item["weather_csv"] for item in weather_windows}
    counts = {
        "building_count": len(building_records),
        "weather_strip_count": len({item["weather"] for item in manifest_pairs}),
        "weather_csv_count": len(used_weather_files),
        "scenario_count": len(manifest_pairs),
    }
    return {
        "starter_root": starter_root,
        "inventory_path": inventory_path.resolve(),
        "manifest_pairs": manifest_pairs,
        "buildings": building_records,
        "scenarios": scenario_records,
        "weather_windows": weather_windows,
        "schedule_records": schedule_records,
        "counts": counts,
        "weather_csvs": sorted(used_weather_files),
    }


def _source_footer(fig: plt.Figure, text: str) -> None:
    fig.text(0.01, 0.003, f"Source: {text}", ha="left", va="bottom", fontsize=8)


def _save_figure(fig: plt.Figure, output_dir: Path, name: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / f"{name}.png", dpi=160, bbox_inches="tight")
    fig.savefig(
        output_dir / f"{name}.svg",
        bbox_inches="tight",
        metadata={"Date": None, "Creator": "plot_distributions.py"},
    )
    plt.close(fig)


def _plot_inventory_counts(data: dict[str, Any], output_dir: Path) -> None:
    labels = (
        ("Training buildings", data["counts"]["building_count"]),
        ("Weather strips", data["counts"]["weather_strip_count"]),
        ("Weather CSV inputs", data["counts"]["weather_csv_count"]),
        ("Manifest scenarios", data["counts"]["scenario_count"]),
    )
    fig, ax = plt.subplots(figsize=(10, 3.7))
    ax.axis("off")
    ax.set_title("Training data inventory counts", fontsize=15, pad=18)
    for index, (label, value) in enumerate(labels):
        x = (index + 0.5) / len(labels)
        ax.text(x, 0.61, f"{value}", transform=ax.transAxes,
                ha="center", va="center", fontsize=28, fontweight="bold")
        ax.text(x, 0.34, label, transform=ax.transAxes,
                ha="center", va="center", fontsize=10)
    ax.text(0.5, 0.08, "Unit: count (#)", transform=ax.transAxes,
            ha="center", va="center", fontsize=9)
    _source_footer(
        fig,
        "starter-kit/smart_buildings/training_set.yaml; "
        "reports/eda/data_inventory.json for resolved weather CSV inputs",
    )
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    _save_figure(fig, output_dir, "inventory_counts")


def _plot_building_maps(data: dict[str, Any], output_dir: Path) -> None:
    buildings = data["buildings"]
    fig, axes = plt.subplots(
        len(buildings), 2, figsize=(11, max(3.0, 2.55 * len(buildings))),
        squeeze=False,
    )
    colors = ["#f6c177", "#575279", "#31748f"]
    cmap = ListedColormap(colors)
    titles = ("Floor plan", "Zone map")
    for row, building in enumerate(buildings):
        for column, (field, title) in enumerate(
            (("floor_plan", titles[0]), ("zone_map", titles[1]))
        ):
            ax = axes[row, column]
            array = building[field]
            ax.imshow(array, cmap=cmap, vmin=-0.5, vmax=2.5, interpolation="nearest")
            ax.set_title(
                f"{building['name']} — {title}\n"
                f"{building['num_floors']} floors; {array.shape[1]} × {array.shape[0]} cells",
                fontsize=9,
            )
            ax.set_xlabel("Grid column (cell)", fontsize=8)
            ax.set_ylabel("Grid row (cell)", fontsize=8)
            ax.tick_params(labelsize=7)
    fig.suptitle("Materialized building floor plans and zone maps", fontsize=15, y=1.0)
    fig.legend(
        handles=[
            Patch(color=colors[0], label="0 — interior space"),
            Patch(color=colors[1], label="1 — wall (zone map also marks doors)"),
            Patch(color=colors[2], label="2 — exterior space"),
        ],
        loc="lower center",
        ncol=3,
        bbox_to_anchor=(0.5, 0.045),
        fontsize=8,
    )
    _source_footer(
        fig,
        "starter-kit/smart_buildings/training_scenarios/<building>/<weather>/"
        "{floor_plan.npy, zone_map.npy}; category definitions in "
        "smart_control/utils/floor_generator.py",
    )
    fig.tight_layout(rect=(0, 0.095, 1, 0.985))
    _save_figure(fig, output_dir, "building_maps")


def _plot_zones_per_ahu(data: dict[str, Any], output_dir: Path) -> None:
    buildings = data["buildings"]
    columns = min(3, len(buildings))
    rows = math.ceil(len(buildings) / columns)
    fig, axes = plt.subplots(rows, columns, figsize=(12, max(4.0, 2.8 * rows)), squeeze=False)
    for ax, building in zip(axes.flat, buildings):
        assignment = building["ahu_zone_assignments"]
        ahus = list(assignment)
        zone_counts = [len(assignment[ahu]) for ahu in ahus]
        bars = ax.barh(ahus, zone_counts, color="#31748f")
        ax.bar_label(bars, padding=3, fontsize=8)
        ax.invert_yaxis()
        ax.set_title(building["name"], fontsize=10)
        ax.set_xlabel("Zones served (count)", fontsize=8)
        ax.set_ylabel("AHU ID", fontsize=8)
        ax.tick_params(labelsize=8)
        ax.set_xlim(0, max(zone_counts, default=0) * 1.2 or 1)
    for ax in list(axes.flat)[len(buildings):]:
        ax.set_visible(False)
    fig.suptitle("Zone assignments per air-handling unit", fontsize=15)
    _source_footer(
        fig,
        "reports/eda/data_inventory.json; room-to-AHU assignments from "
        "starter-kit/training scenario config.gin files",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    _save_figure(fig, output_dir, "zones_per_ahu")


def _plot_floor_area(data: dict[str, Any], output_dir: Path) -> None:
    buildings = data["buildings"]
    fig, ax = plt.subplots(figsize=(10, max(4.0, 0.48 * len(buildings) + 1.8)))
    positions = np.arange(len(buildings))
    areas = [building["modeled_floor_area_m2"] for building in buildings]
    bars = ax.barh(positions, areas, color="#907aa9")
    labels = [
        f"{building['num_floors']} floors · "
        f"{building['width_cells']} × {building['height_cells']} cells/floor"
        for building in buildings
    ]
    ax.bar_label(bars, labels=labels, padding=4, fontsize=8)
    ax.set_yticks(positions, [building["name"] for building in buildings])
    ax.invert_yaxis()
    ax.set_xlabel("Modeled interior floor area (m²)")
    ax.set_ylabel("Training building")
    ax.set_title("Building floor count and modeled interior area", fontsize=15)
    ax.set_xlim(0, max(areas, default=0) * 1.55 or 1)
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    _source_footer(
        fig,
        "starter-kit zone_map.npy (cells coded 0 are interior floor area); "
        "scenario config.gin control_volume_cm; building YAML floor metadata",
    )
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    _save_figure(fig, output_dir, "floor_area")


def _plot_material_profiles(data: dict[str, Any], output_dir: Path) -> None:
    buildings = data["buildings"]
    properties = sorted(
        {
            key
            for building in buildings
            for key, value in building["materials"].items()
            if isinstance(value, (int, float)) and math.isfinite(float(value))
        }
    )
    if not properties:
        raise EDAError("No numeric material properties are available to plot")
    values = np.full((len(buildings), len(properties)), np.nan, dtype=float)
    for row, building in enumerate(buildings):
        for column, property_name in enumerate(properties):
            value = building["materials"].get(property_name)
            if isinstance(value, (int, float)) and math.isfinite(float(value)):
                values[row, column] = float(value)
    normalized = np.full_like(values, np.nan)
    for column in range(values.shape[1]):
        column_values = values[:, column]
        finite = np.isfinite(column_values)
        if finite.any():
            low = column_values[finite].min()
            high = column_values[finite].max()
            normalized[finite, column] = (
                0.5 if high == low else (column_values[finite] - low) / (high - low)
            )
    fig, ax = plt.subplots(
        figsize=(max(10, 1.45 * len(properties)), max(4.0, 0.55 * len(buildings) + 2))
    )
    image = ax.imshow(normalized, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(np.arange(len(properties)), properties, rotation=35, ha="right", fontsize=8)
    ax.set_yticks(np.arange(len(buildings)), [b["name"] for b in buildings])
    ax.set_xlabel("Material field (raw YAML units vary by property)")
    ax.set_ylabel("Training building")
    ax.set_title("Building material properties", fontsize=15)
    for row in range(values.shape[0]):
        for column in range(values.shape[1]):
            value = values[row, column]
            ax.text(
                column,
                row,
                "—" if not np.isfinite(value) else f"{value:.4g}",
                ha="center",
                va="center",
                color="white" if np.isfinite(normalized[row, column]) and normalized[row, column] < 0.45 else "black",
                fontsize=7,
            )
    colorbar = fig.colorbar(image, ax=ax, pad=0.02)
    colorbar.set_label("Within-property min–max position (unitless)")
    _source_footer(
        fig,
        "starter-kit/smart_buildings/buildings/*.yaml; field semantics in "
        "smart_control/utils/materials.py",
    )
    fig.tight_layout(rect=(0, 0.045, 1, 1))
    _save_figure(fig, output_dir, "material_profiles")


def _plot_weather_windows(data: dict[str, Any], output_dir: Path) -> None:
    windows = data["weather_windows"]
    weather_sources = sorted({item["weather_csv"] for item in windows})
    palette = plt.get_cmap("tab20")
    colors = {
        source: palette(index % 20)
        for index, source in enumerate(weather_sources)
    }
    shown_labels: set[str] = set()
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    for item in windows:
        frame = item["frame"]
        label = None
        if item["weather_csv"] not in shown_labels:
            label = Path(item["weather_csv"]).stem
            shown_labels.add(item["weather_csv"])
        args = {
            "color": colors[item["weather_csv"]],
            "alpha": 0.35,
            "linewidth": 0.8,
            "label": label,
        }
        axes[0].plot(
            frame["DaySinceEpisodeStart"], frame["OutdoorAirTemperatureC"], **args
        )
        axes[1].plot(
            frame["DaySinceEpisodeStart"], frame["RelativeHumidityPct"], **args
        )
    axes[0].set_title("Outdoor air temperature (°C)")
    axes[0].set_ylabel("Temperature (°C)")
    axes[1].set_title("Relative humidity (%)")
    axes[1].set_ylabel("Relative humidity (%)")
    axes[1].set_xlabel("Days since each scenario episode start (day)")
    for ax in axes:
        ax.grid(alpha=0.25)
        ax.legend(title="Weather CSV station", fontsize=8, title_fontsize=8)
    fig.suptitle("Hourly weather in manifest episode windows", fontsize=15)
    source_list = ", ".join(data["weather_csvs"])
    _source_footer(
        fig,
        f"starter-kit/{source_list}; scenario window start/duration from "
        "training_scenarios/*/*/config.yaml; TempF converted to °C if needed",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    _save_figure(fig, output_dir, "weather_windows")


def _schedule_rows(data: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    by_building: dict[str, list[dict[str, Any]]] = {}
    for record in data["schedule_records"]:
        by_building.setdefault(record["building"], []).append(record)
    for building, records in sorted(by_building.items()):
        grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for record in records:
            schedule = record["schedule"]
            fields = (
                "morning_start_hour",
                "evening_start_hour",
                "heating_setpoint_day",
                "cooling_setpoint_day",
                "heating_setpoint_night",
                "cooling_setpoint_night",
                "time_zone",
            )
            signature = tuple(schedule.get(field) for field in fields)
            grouped.setdefault(signature, []).append(record)
        for index, (signature, items) in enumerate(grouped.items()):
            schedule = items[0]["schedule"]
            required = (
                "morning_start_hour",
                "evening_start_hour",
                "heating_setpoint_day",
                "cooling_setpoint_day",
                "heating_setpoint_night",
                "cooling_setpoint_night",
            )
            if any(schedule.get(field) is None for field in required):
                continue
            label = building
            if len(grouped) > 1:
                label = f"{building} / {items[0]['weather']} (schedule {index + 1})"
            rows.append(
                {
                    "label": label,
                    "schedule": schedule,
                    "scenario_count": len(items),
                }
            )
    if not rows:
        raise EDAError("No complete setpoint schedule configurations are available")
    return rows


def _plot_setpoint_envelopes(data: dict[str, Any], output_dir: Path) -> None:
    rows = _schedule_rows(data)
    fig, axes = plt.subplots(
        1, 2, figsize=(12, max(4.5, 0.54 * len(rows) + 2)), sharey=True
    )
    y_positions = np.arange(len(rows))
    modes = (
        ("heating_setpoint_day", "cooling_setpoint_day", "Comfort", "weekday comfort window"),
        ("heating_setpoint_night", "cooling_setpoint_night", "Eco", "eco window"),
    )
    for ax, (heating_key, cooling_key, mode_name, _) in zip(axes, modes):
        for y, row in zip(y_positions, rows):
            schedule = row["schedule"]
            heating_c = float(schedule[heating_key]) - 273.15
            cooling_c = float(schedule[cooling_key]) - 273.15
            ax.hlines(y, heating_c, cooling_c, color="#31748f", linewidth=4, alpha=0.8)
            ax.scatter(heating_c, y, color="#d7827e", marker="o", s=30, zorder=3)
            ax.scatter(cooling_c, y, color="#286983", marker="^", s=32, zorder=3)
        ax.set_title(f"{mode_name} setpoint envelope")
        ax.set_xlabel("Setpoint temperature (°C)")
        ax.grid(axis="x", alpha=0.25)
    axes[0].set_yticks(y_positions, [row["label"] for row in rows])
    axes[0].set_ylabel("Building / distinct configured schedule")
    axes[1].legend(
        handles=[
            plt.Line2D([], [], color="#d7827e", marker="o", linestyle="None", label="Heating"),
            plt.Line2D([], [], color="#286983", marker="^", linestyle="None", label="Cooling"),
        ],
        loc="lower right",
        fontsize=8,
    )
    times = sorted(
        {
            (
                item["schedule"].get("morning_start_hour"),
                item["schedule"].get("evening_start_hour"),
                item["schedule"].get("time_zone", "unspecified timezone"),
            )
            for item in rows
        },
        key=str,
    )
    schedule_note = "; ".join(
        f"comfort {morning}:00–{evening}:00 local time ({timezone})"
        for morning, evening, timezone in times
    )
    fig.suptitle(f"Configured setpoint envelopes\n{schedule_note}; eco outside comfort window", fontsize=14)
    _source_footer(
        fig,
        "starter-kit/smart_buildings/training_scenarios/*/*/config.yaml "
        "(setpoint_schedule); K converted to °C",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    _save_figure(fig, output_dir, "setpoint_envelopes")


def generate_figures(data: dict[str, Any], output_dir: Path) -> list[Path]:
    """Render all P1.3 figures to PNG and SVG."""
    output_dir = output_dir.resolve()
    starter_root = data["starter_root"].resolve()
    if output_dir == starter_root or output_dir.is_relative_to(starter_root):
        raise EDAError("Figure output directory must be outside starter-kit/")
    output_dir.mkdir(parents=True, exist_ok=True)
    for plot in (
        _plot_inventory_counts,
        _plot_building_maps,
        _plot_zones_per_ahu,
        _plot_floor_area,
        _plot_material_profiles,
        _plot_weather_windows,
        _plot_setpoint_envelopes,
    ):
        plot(data, output_dir)
    return [
        output_dir / f"{name}.{extension}"
        for name in FIGURE_NAMES
        for extension in ("png", "svg")
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--starter-kit-root", type=Path, default=DEFAULT_STARTER_KIT,
        help="starter-kit checkout (default: ./starter-kit)",
    )
    parser.add_argument(
        "--inventory", type=Path, default=DEFAULT_INVENTORY,
        help="P1.1 inventory JSON (default: reports/eda/data_inventory.json)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=DEFAULT_OUTPUT,
        help="figure directory (default: reports/eda/figures)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        data = build_eda_data(args.starter_kit_root, args.inventory)
        paths = generate_figures(data, args.output_dir)
    except EDAError as exc:
        print(f"P1.3 EDA error: {exc}", file=sys.stderr)
        return 1

    counts = data["counts"]
    print(
        "P1.3 inventory: "
        f"{counts['building_count']} buildings, "
        f"{counts['weather_strip_count']} weather strips, "
        f"{counts['weather_csv_count']} weather CSV inputs, "
        f"{counts['scenario_count']} manifest scenarios."
    )
    print(f"Rendered {len(paths)} files under {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
