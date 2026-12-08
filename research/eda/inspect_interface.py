#!/usr/bin/env python3
"""Export runtime observation/action metadata for the zone-count extremes.

The script reads the P1.1 inventory, loads one shipped scenario for the
training buildings with the fewest and most zones, and obtains participant
metadata from the official starter-kit runtime. It disables metrics output
before resetting or smoke-stepping either environment; it never writes into
starter-kit/.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STARTER_KIT_ROOT = PROJECT_ROOT / "starter-kit"
DEFAULT_INVENTORY_PATH = PROJECT_ROOT / "reports" / "eda" / "data_inventory.json"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "reports" / "eda" / "interface_inventory.json"


class InterfaceInventoryError(RuntimeError):
    """Raised when source inventory or runtime metadata violates its contract."""


def select_representative_scenarios(inventory: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Choose a shipped scenario for the smallest and largest training buildings."""
    pairs_by_building: dict[str, str] = {}
    training_set = inventory.get("training_set", {})
    pairs = training_set.get("pairs", []) if isinstance(training_set, Mapping) else []
    for pair in pairs:
        if not isinstance(pair, Mapping):
            continue
        building = pair.get("building")
        weather = pair.get("weather")
        if isinstance(building, str) and isinstance(weather, str):
            pairs_by_building.setdefault(building, weather)

    candidates: list[tuple[int, str]] = []
    for building in inventory.get("buildings", []):
        if not isinstance(building, Mapping) or not building.get(
            "in_training_manifest"
        ):
            continue
        name = building.get("name")
        zone_count = building.get("num_zones_in_room_mapping")
        if not isinstance(name, str) or name not in pairs_by_building:
            continue
        if not isinstance(zone_count, int) or zone_count < 1:
            continue
        candidates.append((zone_count, name))

    ordered = sorted(candidates)
    if len(ordered) < 2 or ordered[0][0] == ordered[-1][0]:
        raise InterfaceInventoryError(
            "P1.1 inventory must contain at least two distinct training "
            "buildings with different zone counts and a scenario pair for each."
        )

    return [
        {
            "selection": label,
            "building": name,
            "weather": pairs_by_building[name],
            "zone_count": zone_count,
        }
        for label, (zone_count, name) in (
            ("fewest_zones", ordered[0]),
            ("most_zones", ordered[-1]),
        )
    ]


def validate_action_dimensions(
    ahu_count: int,
    zone_count: int,
    discrete_shape: Sequence[int],
    continuous_shape: Sequence[int],
) -> dict[str, Any]:
    """Check live hybrid-action dimensions against the topology-derived formula."""
    expected_discrete = ahu_count + 1
    expected_continuous = 3 * ahu_count + 2 + 2 * zone_count
    actual_discrete = tuple(int(size) for size in discrete_shape)
    actual_continuous = tuple(int(size) for size in continuous_shape)
    expected_discrete_shape = (expected_discrete,)
    expected_continuous_shape = (expected_continuous,)

    problems = []
    if actual_discrete != expected_discrete_shape:
        problems.append(
            f"discrete_action shape {actual_discrete} != "
            f"{expected_discrete_shape} (K + 1)"
        )
    if actual_continuous != expected_continuous_shape:
        problems.append(
            f"continuous_action shape {actual_continuous} != "
            f"{expected_continuous_shape} (3K + 2 + 2V)"
        )
    if problems:
        raise InterfaceInventoryError("; ".join(problems))

    return {
        "ahu_count": ahu_count,
        "zone_count": zone_count,
        "expected_discrete": expected_discrete,
        "actual_discrete": actual_discrete[0],
        "expected_continuous": expected_continuous,
        "actual_continuous": actual_continuous[0],
        "valid": True,
    }


def _json_value(value: Any) -> Any:
    """Convert runtime values to deterministic JSON-compatible values."""
    try:
        import numpy as np
    except ImportError:
        np = None

    if np is not None and isinstance(value, np.ndarray):
        return _json_value(value.tolist())
    if np is not None and isinstance(value, np.generic):
        return _json_value(value.item())
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _describe_space(space: Any) -> dict[str, Any]:
    description: dict[str, Any] = {"type": type(space).__name__}
    for attribute in ("shape", "dtype", "low", "high", "nvec", "start", "n"):
        if hasattr(space, attribute):
            description[attribute] = _json_value(getattr(space, attribute))
    return description


def _action_layout(env: Any, metadata: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Attach official device/action names and normalization bounds to indices."""
    action_normalization = metadata["action_normalization_metadata"]
    layout: list[dict[str, Any]] = []
    discrete_index = 0
    continuous_index = 0

    for device, action_name in env._device_action_tuples:
        is_discrete = "run_command" in action_name
        if is_discrete:
            entry: dict[str, Any] = {
                "kind": "discrete",
                "index": discrete_index,
                "device": str(device),
                "action_name": str(action_name),
            }
            discrete_index += 1
        else:
            normalization = action_normalization.get(str(action_name), {})
            entry = {
                "kind": "continuous",
                "index": continuous_index,
                "device": str(device),
                "action_name": str(action_name),
                "normalized_range": [
                    normalization.get("min_normalized_value"),
                    normalization.get("max_normalized_value"),
                ],
                "native_range": [
                    normalization.get("min_native_value"),
                    normalization.get("max_native_value"),
                ],
            }
            continuous_index += 1
        layout.append(entry)

    return layout


def _git_commit(starter_kit_root: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=starter_kit_root,
            text=True,
            stderr=subprocess.STDOUT,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as error:
        raise InterfaceInventoryError(
            f"Could not read starter-kit Git commit: {error}"
        ) from error


def _git_status(starter_kit_root: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=starter_kit_root,
            text=True,
            stderr=subprocess.STDOUT,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise InterfaceInventoryError(
            f"Could not read starter-kit Git status: {error}"
        ) from error


def _runtime_imports(starter_kit_root: Path):
    if not (starter_kit_root / "smart_buildings" / "run_environment.py").is_file():
        raise InterfaceInventoryError(
            f"Starter kit is missing run_environment.py: {starter_kit_root}"
        )
    root_text = str(starter_kit_root.resolve())
    if root_text in sys.path:
        sys.path.remove(root_text)
    sys.path.insert(0, root_text)
    try:
        from smart_buildings.evaluate import (  # pylint: disable=import-outside-toplevel
            create_building_meta_data,
            load_hybrid_environment,
        )
        from smart_buildings.run_environment import (  # pylint: disable=import-outside-toplevel
            run_smoke_test,
        )
    except ImportError as error:
        raise InterfaceInventoryError(
            "Starter-kit runtime dependencies are missing. Use Python 3.12 and "
            "install the dependencies from starter-kit/pyproject.toml. "
            f"Import error: {error}"
        ) from error
    return create_building_meta_data, load_hybrid_environment, run_smoke_test


def _inspect_scenario(
    selected: Mapping[str, Any],
    starter_kit_root: Path,
    create_building_meta_data: Any,
    load_hybrid_environment: Any,
    run_smoke_test: Any,
    smoke_test_steps: int,
) -> dict[str, Any]:
    scenario_dir = (
        starter_kit_root
        / "smart_buildings"
        / "training_scenarios"
        / selected["building"]
        / selected["weather"]
    )
    config_path = scenario_dir / "config.gin"
    if not config_path.is_file():
        raise InterfaceInventoryError(f"Missing scenario config: {config_path}")

    env = load_hybrid_environment(config_path)
    try:
        # The official smoke-test CLI sets _metrics_path, but this checkout's
        # Environment writes through metrics_path. Clear the effective path so
        # smoke steps cannot create files in starter-kit/.
        env.metrics_path = None
        env._metrics_path = None
        env._occupancy_normalization_constant = 125.0

        metadata = create_building_meta_data(env, scenario_dir)
        action_spec = env.action_spec()
        observation, _ = env.reset()

        assignments = {
            str(ahu): [str(zone) for zone in zones]
            for ahu, zones in metadata["ahu_zone_assignments"].items()
        }
        ahu_count = len(assignments)
        zone_count = sum(len(zones) for zones in assignments.values())
        if zone_count != selected["zone_count"]:
            raise InterfaceInventoryError(
                f"{selected['building']} has {selected['zone_count']} zones in "
                f"P1.1 inventory but {zone_count} in runtime AHU mapping."
            )
        if len(set(zone for zones in assignments.values() for zone in zones)) != zone_count:
            raise InterfaceInventoryError(
                f"{selected['building']} runtime AHU mapping assigns a zone more than once."
            )

        discrete_shape = tuple(action_spec["discrete_action"].shape)
        continuous_shape = tuple(action_spec["continuous_action"].shape)
        shape_contract = validate_action_dimensions(
            ahu_count,
            zone_count,
            discrete_shape,
            continuous_shape,
        )
        field_names = [str(name) for name in metadata["observation_field_names"]]
        observation_array = __import__("numpy").asarray(observation)
        observation_shape = tuple(int(size) for size in observation_array.shape)
        if observation_shape != (len(field_names),):
            raise InterfaceInventoryError(
                f"{selected['building']} observation shape {observation_shape} does "
                f"not match {len(field_names)} runtime field names."
            )

        if smoke_test_steps > 0:
            run_smoke_test(env, smoke_test_steps)

        return {
            "scenario": {
                "selection": selected["selection"],
                "building": selected["building"],
                "weather": selected["weather"],
                "config_path": config_path.relative_to(starter_kit_root).as_posix(),
            },
            "topology": {
                "num_floors": int(metadata["num_floors"]),
                "num_ahus": ahu_count,
                "num_zones": zone_count,
                "ahu_zone_assignments": assignments,
            },
            "observation": {
                "shape": list(observation_shape),
                "dtype": str(observation_array.dtype),
                "field_count": len(field_names),
                "observation_field_names": field_names,
                "normalization_metadata": _json_value(
                    metadata["observation_normalization_metadata"]
                ),
            },
            "action": {
                "spec": {
                    name: _describe_space(space)
                    for name, space in action_spec.items()
                },
                "normalization_metadata": _json_value(
                    metadata["action_normalization_metadata"]
                ),
                "index_groups": _json_value(
                    {
                        "temperature": metadata["temp_indices"],
                        "pressure": metadata["pressure_indices"],
                        "water": metadata["water_indices"],
                        "recirculation": metadata["recirculation_indices"],
                        "zone": metadata["zone_action_indices"],
                    }
                ),
                "layout": _action_layout(env, metadata),
                "shape_contract": shape_contract,
            },
            "smoke_test": {
                "requested_steps": smoke_test_steps,
                "status": "passed" if smoke_test_steps > 0 else "not_run",
                "is_benchmark": False,
            },
        }
    finally:
        close = getattr(env, "close", None)
        if callable(close):
            close()


def build_interface_inventory(
    starter_kit_root: Path,
    inventory_path: Path,
    smoke_test_steps: int = 10,
) -> dict[str, Any]:
    """Load two runtime scenarios and return a deterministic JSON payload."""
    starter_kit_root = starter_kit_root.resolve()
    inventory_path = inventory_path.resolve()
    if not starter_kit_root.is_dir():
        raise InterfaceInventoryError(f"Starter-kit directory not found: {starter_kit_root}")
    if inventory_path.is_relative_to(starter_kit_root):
        raise InterfaceInventoryError("P1.1 inventory must be outside starter-kit/.")
    if smoke_test_steps < 0:
        raise InterfaceInventoryError("--steps must be zero or a positive integer.")
    if not inventory_path.is_file():
        raise InterfaceInventoryError(f"P1.1 inventory not found: {inventory_path}")

    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    expected_commit = inventory.get("source", {}).get("git", {}).get("commit")
    actual_commit = _git_commit(starter_kit_root)
    if expected_commit and expected_commit != actual_commit:
        raise InterfaceInventoryError(
            "P1.1 inventory commit does not match starter-kit HEAD: "
            f"{expected_commit} != {actual_commit}. Regenerate the P1.1 inventory first."
        )

    selected = select_representative_scenarios(inventory)
    status_before = _git_status(starter_kit_root)
    original_cwd = Path.cwd()
    try:
        # The generated gin configs use paths relative to the starter-kit root.
        os.chdir(starter_kit_root)
        create_metadata, load_environment, smoke_test = _runtime_imports(
            starter_kit_root
        )
        scenarios = [
            _inspect_scenario(
                item,
                starter_kit_root,
                create_metadata,
                load_environment,
                smoke_test,
                smoke_test_steps,
            )
            for item in selected
        ]
    finally:
        os.chdir(original_cwd)
    status_after = _git_status(starter_kit_root)
    if status_after != status_before:
        raise InterfaceInventoryError(
            "Starter-kit working tree changed while inspecting runtime metadata. "
            "Review `git -C starter-kit status --short` before continuing."
        )

    import numpy as np

    return {
        "inventory_schema_version": 1,
        "source": {
            "starter_kit_path": "starter-kit",
            "starter_kit_commit": actual_commit,
            "p1_1_inventory": inventory_path.relative_to(PROJECT_ROOT).as_posix()
            if inventory_path.is_relative_to(PROJECT_ROOT)
            else str(inventory_path),
            "runtime_api": [
                "smart_buildings.evaluate.create_building_meta_data",
                "smart_buildings.run_environment.run_smoke_test",
            ],
            "source_tree_unchanged": True,
            "smoke_test_steps_requested": smoke_test_steps,
        },
        "runtime": {
            "python_version": sys.version.split()[0],
            "numpy_version": np.__version__,
        },
        "selection_method": (
            "Select the minimum and maximum zone counts from training buildings "
            "in the P1.1 inventory; use the first matching pair in training_set.yaml."
        ),
        "shape_formulas": {
            "discrete_action": "K + 1",
            "continuous_action": "3K + 2 + 2V",
            "K": "number of AHUs from runtime AHU-to-zone mapping",
            "V": "number of unique zones from runtime AHU-to-zone mapping",
        },
        "scenarios": scenarios,
    }


def write_inventory(
    inventory: Mapping[str, Any],
    output_path: Path,
    starter_kit_root: Path = DEFAULT_STARTER_KIT_ROOT,
) -> Path:
    output_path = output_path.resolve()
    if output_path.is_relative_to(starter_kit_root.resolve()):
        raise InterfaceInventoryError("Output must be outside starter-kit/.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--starter-kit-root",
        type=Path,
        default=DEFAULT_STARTER_KIT_ROOT,
        help="Pinned starter-kit checkout (default: workspace/starter-kit).",
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=DEFAULT_INVENTORY_PATH,
        help="P1.1 JSON inventory used to choose representative buildings.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Output JSON path (must be outside starter-kit/).",
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=10,
        help="Short smoke steps per scenario; use 0 to inspect metadata only.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        inventory = build_interface_inventory(
            args.starter_kit_root,
            args.inventory,
            smoke_test_steps=args.steps,
        )
        output = write_inventory(
            inventory,
            args.output,
            starter_kit_root=args.starter_kit_root,
        )
    except (InterfaceInventoryError, OSError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Wrote runtime interface inventory: {output}")
    for scenario in inventory["scenarios"]:
        topology = scenario["topology"]
        action = scenario["action"]["shape_contract"]
        print(
            f"  {scenario['scenario']['building']}: {topology['num_zones']} zones, "
            f"{topology['num_ahus']} AHUs, observation={scenario['observation']['shape']}, "
            f"actions=(discrete {action['actual_discrete']}, "
            f"continuous {action['actual_continuous']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
