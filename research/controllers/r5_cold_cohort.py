"""Khóa nhóm ca lạnh R5 từ thời tiết, trước khi đọc điểm."""

import re

import numpy as np
import pandas as pd
import yaml
from smart_buildings.smart_control.simulator import weather_controller

from evaluate_iteration2 import FULL_STEPS, ROOT, SPLIT, STARTER, sha256
from evaluate_structural_iteration2 import scenario_inventory, verify_checksum


def freeze_cold_cohorts():
    split = yaml.safe_load(SPLIT.read_text(encoding="utf-8"))
    evidence = {
        "split_sha256": verify_checksum(SPLIT), "base_temperature_c": 18.0, "groups": {},
        "weather_reader_sha256": sha256(STARTER / "smart_buildings/smart_control/simulator/weather_controller.py"),
    }
    for group in ("D2", "D3", "D4"):
        pairs, directory, receipt = scenario_inventory(group, "scored", None)
        strips = {}
        for pair in pairs:
            name = pair.split("/")[1]
            config = (directory / pair / "config.gin").read_text(encoding="utf-8")
            date, = re.findall(r"(?m)^start_timestamp\s*=\s*['\"]([^'\"]+)['\"]\s*$", config)
            weather_path, = re.findall(r"(?m)^weather_csv_path\s*=\s*['\"]([^'\"]+)['\"]\s*$", config)
            identity = {"receipt_start_timestamp": date, "weather_csv": weather_path}
            if name in strips:
                if any(strips[name][key] != value for key, value in identity.items()):
                    raise ValueError(f"Cặp cùng dải {name} dùng thời tiết khác nhau.")
                continue
            csv = STARTER / weather_path
            source_hash = sha256(csv)
            if split["source_sha256"][csv.relative_to(ROOT).as_posix()] != source_hash:
                raise ValueError(f"Thời tiết không khớp khóa: {weather_path}")
            weather = weather_controller.ReplayWeatherController(local_weather_path=str(csv))
            dates = pd.date_range(pd.Timestamp(date), periods=FULL_STEPS, freq="5min")
            temperatures = np.array([weather.get_current_temp(timestamp) for timestamp in dates])
            if not np.isfinite(temperatures).all():
                raise ValueError(f"Dải {name} chứa nhiệt độ không hữu hạn.")
            strips[name] = {
                **identity, "weather_csv_sha256": source_hash,
                "outdoor_mean_c": float(np.mean(temperatures) - 273.15),
                "heating_degree_hours_18c": float(np.maximum(291.15 - temperatures, 0).sum() / 12),
            }
        coldest = max(sorted(strips), key=lambda name: strips[name]["heating_degree_hours_18c"])
        evidence["groups"][group] = {
            "strip": coldest, "pairs": [pair for pair in pairs if pair.split("/")[1] == coldest],
            "all_strips": strips, "scenario_receipt_sha256": sha256(receipt),
        }
    return evidence
