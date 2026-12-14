"""Đóng băng grouped validation folds từ manifest public của starter-kit."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "starter-kit"
P4_MANIFEST = ROOT / "experiments/controllers/hybrid-p4-v1/manifest.json"
DEFAULT_OUTPUT = ROOT / "configs/validation_folds_v1.yaml"
FINAL_BUILDING_SEED = 500
FINAL_WEATHER = "minneapolis_1"
FROZEN_ON = "2026-11-30"


def configure_utf8_console() -> None:
    """Giữ print tiếng Việt đọc được trên console Windows mặc định."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    # Normalize Windows checkout line endings so provenance matches the Git blob.
    digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def load_training_pairs() -> list[dict[str, str]]:
    path = STARTER / "smart_buildings/training_set.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios") if isinstance(data, dict) else None
    if not isinstance(scenarios, list) or len(scenarios) != 30:
        raise ValueError("training_set.yaml cần đúng 30 cặp scenario public.")
    pairs = [
        {"building": str(row["building"]), "weather": str(row["weather"])}
        for row in scenarios
    ]
    keys = [f"{row['building']}/{row['weather']}" for row in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("training_set.yaml có scenario bị trùng.")
    return pairs


def grouped_folds(
    pairs: list[dict[str, str]], field: str, label: str
) -> list[dict[str, Any]]:
    groups: dict[str, list[str]] = {}
    for pair in pairs:
        group = (
            pair["weather"].rsplit("_", 1)[0]
            if field == "weather_station"
            else pair[field]
        )
        groups.setdefault(group, []).append(
            f"{pair['building']}/{pair['weather']}"
        )
    folds = [
        {
            "fold_id": f"{label}-{group}",
            "held_out_group": group,
            "scenario_keys": sorted(keys),
        }
        for group, keys in sorted(groups.items())
    ]
    seen = [key for fold in folds for key in fold["scenario_keys"]]
    expected = sorted(
        f"{pair['building']}/{pair['weather']}" for pair in pairs
    )
    if sorted(seen) != expected or len(seen) != len(set(seen)):
        raise ValueError(f"Các fold {label} không phân hoạch đủ 30 scenario.")
    return folds


def build_manifest() -> dict[str, Any]:
    p4 = json.loads(P4_MANIFEST.read_text(encoding="utf-8"))
    pairs = load_training_pairs()
    keys = [f"{row['building']}/{row['weather']}" for row in pairs]
    if keys != p4["dataset"]["scenario_keys"]:
        raise ValueError("Training pairs khác frozen manifest P4.")

    unused_weather: dict[str, list[str]] = {}
    all_weather = sorted(
        path.stem for path in (STARTER / "smart_buildings/weather").glob("*.yaml")
    )
    used_weather = {row["weather"] for row in pairs}
    stations = sorted({row["weather"].rsplit("_", 1)[0] for row in pairs})
    for station in stations:
        unused_weather[station] = [
            weather
            for weather in all_weather
            if weather.startswith(f"{station}_") and weather not in used_weather
        ]

    return {
        "schema_version": 1,
        "split_id": "smart-buildings-grouped-v1",
        "frozen_on": FROZEN_ON,
        "source": {
            "starter_kit_commit": p4["provenance"]["starter_kit_commit"],
            "training_set_sha256": sha256(
                STARTER / "smart_buildings/training_set.yaml"
            ),
            "p4_manifest_sha256": sha256(P4_MANIFEST),
        },
        "unit": "whole (building, weather strip) episode; never split timesteps",
        "scenario_keys": keys,
        "scenario_count": len(keys),
        "leave_one_building_out": grouped_folds(pairs, "building", "lobo"),
        "leave_one_weather_station_out": grouped_folds(
            pairs,
            "weather_station",
            "lowso",
        ),
        "unused_same_station_weather_strips": unused_weather,
        "screening_scenarios": [
            "building_train_1/fairbanks_1",
            "building_train_2/phoenix_6",
        ],
        "final_transfer_check": {
            "building_seed": FINAL_BUILDING_SEED,
            "weather": FINAL_WEATHER,
            "steps": 8640,
            "selection_or_tuning_use": False,
        },
        "protocol": {
            "selection_metric": "equal-weight mean of abs(total_reward / 8640)",
            "lower_is_better": True,
            "group_folds_are_diagnostics_after_repeated_selection": True,
            "final_transfer_is_run_once_after_config_freeze": True,
        },
    }


def main() -> int:
    configure_utf8_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    manifest = build_manifest()
    text = yaml.safe_dump(
        manifest,
        allow_unicode=True,
        sort_keys=False,
        width=100,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8", newline="\n")
    print(
        f"Đã đóng băng {manifest['scenario_count']} scenario thành "
        f"{len(manifest['leave_one_building_out'])} fold theo building và "
        f"{len(manifest['leave_one_weather_station_out'])} fold theo trạm thời tiết."
    )
    print(f"Tệp fold: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
