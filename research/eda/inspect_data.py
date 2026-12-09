"""Phase 1 EDA inventory script:
Validates training_set.yaml, 6 building YAMLs, 48 weather strips + 6 station CSVs,
30 materialized scenarios, and shipped baseline_returns.json (8,640 steps).
Writes structured inventory to reports/eda/data_inventory.json.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT_DIR = REPO_ROOT / "starter-kit"
SB_DIR = STARTER_KIT_DIR / "smart_buildings"
if str(STARTER_KIT_DIR) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT_DIR))

from smart_buildings.smart_control.utils.materials import envelope_capacity, facade_u


def inspect_training_set() -> tuple[list[dict[str, str]], dict[str, Any]]:
    ts_path = SB_DIR / "training_set.yaml"
    data = yaml.safe_load(ts_path.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    assert len(scenarios) == 30, f"Expected 30 scenarios, got {len(scenarios)}"

    pairs: set[tuple[str, str]] = set()
    used_weathers: set[str] = set()
    buildings: set[str] = set()
    stations: set[str] = set()
    required_files = ["config.gin", "config.yaml", "floor_plan.npy", "zone_map.npy"]
    missing_artifacts: list[str] = []

    for row in scenarios:
        b = str(row["building"])
        w = str(row["weather"])
        station = w.rsplit("_", 1)[0]
        assert (b, w) not in pairs, f"Duplicate pair {(b, w)}"
        assert w not in used_weathers, f"Reused weather strip {w}"
        pairs.add((b, w))
        used_weathers.add(w)
        buildings.add(b)
        stations.add(station)

        s_dir = SB_DIR / "training_scenarios" / b / w
        for fname in required_files:
            if not (s_dir / fname).exists():
                missing_artifacts.append(f"{b}/{w}/{fname}")

    assert len(buildings) == 6, f"Expected 6 buildings, got {len(buildings)}"
    assert len(stations) == 5, f"Expected 5 stations, got {len(stations)}"
    assert not missing_artifacts, f"Missing artifacts: {missing_artifacts}"

    summary = {
        "num_scenarios": len(scenarios),
        "buildings": sorted(buildings),
        "stations": sorted(stations),
        "duplicate_pairs": 0,
        "reused_weather_strips": 0,
        "missing_artifacts": missing_artifacts,
    }
    return scenarios, summary


def inspect_buildings() -> list[dict[str, Any]]:
    buildings_dir = SB_DIR / "buildings"
    out: list[dict[str, Any]] = []
    for yml in sorted(buildings_dir.glob("building_train_*.yaml")):
        cfg = yaml.safe_load(yml.read_text(encoding="utf-8"))
        fp = cfg["floor_plan"]
        mats = cfg["materials"]
        # Read actual zone/AHU count and room areas from first materialized scenario
        scen_dirs = sorted((SB_DIR / "training_scenarios" / cfg["name"]).iterdir())
        first_scen = scen_dirs[0]
        zm = np.load(first_scen / "zone_map.npy")
        fp_arr = np.load(first_scen / "floor_plan.npy")
        gin_text = (first_scen / "config.gin").read_text(encoding="utf-8")

        # Count AHUs and rooms from config.gin
        ahu_lines = [ln for ln in gin_text.splitlines() if ln.startswith("ahu_") and "_rooms =" in ln]
        out.append(
            {
                "name": cfg["name"],
                "seed": int(cfg["seed"]),
                "width_ft": int(fp["width"]),
                "height_ft": int(fp["height"]),
                "num_floors": int(fp["num_floors"]),
                "min_room_size": int(fp["min_room_size"]),
                "max_room_size": int(fp["max_room_size"]),
                "building_shape": str(fp["building_shape"]),
                "shape_ratio": float(fp["shape_ratio"]),
                "composite_coverage": float(fp["composite_coverage"]),
                "config_num_ahus_floor": int(cfg["ahu"]["num_ahus"]),
                "actual_ahus": len(ahu_lines),
                "max_zones_per_ahu": int(cfg["ahu"]["max_zones_per_ahu"]),
                "occupants_per_zone": int(cfg["simulation"]["occupants_per_zone"]),
                "zone_map_shape": list(zm.shape),
                "floor_plan_shape": list(fp_arr.shape),
                "materials": {k: float(v) for k, v in mats.items()},
                "facade_u_w_m2k": float(facade_u(mats)),
                "envelope_capacity_mj_m3k": float(envelope_capacity(mats) / 1e6),
            }
        )
    return out


def inspect_weather(used_strips: set[str]) -> dict[str, Any]:
    weather_dir = SB_DIR / "weather"
    csv_cache: dict[str, pd.DataFrame] = {}
    strips: list[dict[str, Any]] = []
    by_station: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for yml in sorted(weather_dir.glob("*.yaml")):
        cfg = yaml.safe_load(yml.read_text(encoding="utf-8"))
        name = str(cfg["name"])
        station = name.rsplit("_", 1)[0]
        csv_rel = str(cfg["weather_csv"])
        if csv_rel not in csv_cache:
            df = pd.read_csv(weather_dir / csv_rel)
            df["dt"] = pd.to_datetime(df["Time"], format="%Y%m%d-%H%M")
            for col in ["TempC", "DewPointC", "WindspeedKmph", "Humidity", "TempF"]:
                df[col] = pd.to_numeric(df[col], errors="raise")
            csv_cache[csv_rel] = df
        df = csv_cache[csv_rel]

        start_ts = pd.to_datetime(cfg["start_timestamp"])
        end_ts = start_ts + pd.Timedelta(days=30)
        win = df[(df["dt"] >= start_ts) & (df["dt"] < end_ts)]
        assert len(win) == 720, f"Expected 720 hourly rows for {name}, got {len(win)}"

        rec = {
            "name": name,
            "station": station,
            "in_training_set": name in used_strips,
            "is_ood_station_proxy": station == "minneapolis",
            "convection_coefficient": float(cfg["convection_coefficient"]),
            "start_timestamp": start_ts.strftime("%Y-%m-%d %H:%M"),
            "start_weekday": start_ts.day_name(),
            "n_hours": int(len(win)),
            "min_temp_c": float(win["TempC"].min()),
            "p05_temp_c": float(win["TempC"].quantile(0.05)),
            "mean_temp_c": float(win["TempC"].mean()),
            "p95_temp_c": float(win["TempC"].quantile(0.95)),
            "max_temp_c": float(win["TempC"].max()),
            "mean_humidity_pct": float(win["Humidity"].mean()),
            "mean_windspeed_kmph": float(win["WindspeedKmph"].mean()),
        }
        strips.append(rec)
        by_station[station].append(rec)

    station_summary: dict[str, Any] = {}
    for station, rows in sorted(by_station.items()):
        df_csv = csv_cache[f"csv/{station}.csv"]
        station_summary[station] = {
            "num_presets": len(rows),
            "num_in_training": sum(1 for r in rows if r["in_training_set"]),
            "is_ood_proxy": station == "minneapolis",
            "annual_min_c": float(df_csv["TempC"].min()),
            "annual_mean_c": float(df_csv["TempC"].mean()),
            "annual_max_c": float(df_csv["TempC"].max()),
            "strip_mean_c_range": [
                float(min(r["mean_temp_c"] for r in rows)),
                float(max(r["mean_temp_c"] for r in rows)),
            ],
            "strip_min_c": float(min(r["min_temp_c"] for r in rows)),
            "strip_max_c": float(max(r["max_temp_c"] for r in rows)),
            "mean_humidity_pct": float(np.mean([r["mean_humidity_pct"] for r in rows])),
        }

    return {
        "num_presets": len(strips),
        "num_csv_stations": len(csv_cache),
        "strips": strips,
        "station_summary": station_summary,
    }


def inspect_shipped_baselines() -> dict[str, Any]:
    raw = json.loads((STARTER_KIT_DIR / "baseline_returns.json").read_text(encoding="utf-8"))
    steps = 8640
    policies = ["bang_bang", "fixed_setpoint", "pid", "pid_water"]

    overall: dict[str, float] = {}
    by_station: dict[str, dict[str, float]] = defaultdict(dict)
    by_building: dict[str, dict[str, float]] = defaultdict(dict)
    b8_subset: dict[str, float] = {}

    for pol in policies:
        vals = [abs(float(raw[k][pol])) / steps for k in sorted(raw)]
        overall[pol] = float(np.mean(vals))

        # Per station
        st_map: dict[str, list[float]] = defaultdict(list)
        b_map: dict[str, list[float]] = defaultdict(list)
        for k, d in raw.items():
            b_name, w_name = k.split("/")
            st = w_name.rsplit("_", 1)[0]
            score = abs(float(d[pol])) / steps
            st_map[st].append(score)
            b_map[b_name].append(score)
        for st, arr in sorted(st_map.items()):
            by_station[st][pol] = float(np.mean(arr))
        for b_name, arr in sorted(b_map.items()):
            by_building[b_name][pol] = float(np.mean(arr))
        b8_subset[pol] = by_building["building_train_8"][pol]

    per_scenario = {
        k: {pol: abs(float(d[pol])) / steps for pol in policies}
        for k, d in sorted(raw.items())
    }
    return {
        "horizon_steps": steps,
        "num_scenarios": len(raw),
        "overall_mae_to_0": overall,
        "building_train_8_mae_to_0": b8_subset,
        "by_station_mae_to_0": dict(by_station),
        "by_building_mae_to_0": dict(by_building),
        "per_scenario_mae_to_0": per_scenario,
    }


def main() -> None:
    scenarios, ts_summary = inspect_training_set()
    used_strips = {str(s["weather"]) for s in scenarios}
    buildings = inspect_buildings()
    weather = inspect_weather(used_strips)
    baselines = inspect_shipped_baselines()

    out_dir = REPO_ROOT / "reports" / "eda"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "data_inventory.json"
    payload = {
        "training_set": ts_summary,
        "buildings": buildings,
        "weather": weather,
        "shipped_baselines": baselines,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=== Training Set Verified ===")
    print(f"  Scenarios: {ts_summary['num_scenarios']} | Buildings: {len(ts_summary['buildings'])} | Stations: {ts_summary['stations']}")
    print("\n=== Weather Stations Summary (48 presets) ===")
    for st, info in weather["station_summary"].items():
        tag = " [OOD PROXY]" if info["is_ood_proxy"] else ""
        print(
            f"  {st:12s}{tag:12s}: presets={info['num_presets']} train={info['num_in_training']} "
            f"strip_temp=[{info['strip_min_c']:.1f}, {info['strip_max_c']:.1f}]C "
            f"mean_range=[{info['strip_mean_c_range'][0]:.1f}, {info['strip_mean_c_range'][1]:.1f}]C"
        )
    print("\n=== Shipped Baselines (30 scenarios, 8640 steps, seed 17321) ===")
    for pol, score in sorted(baselines["overall_mae_to_0"].items(), key=lambda x: x[1]):
        print(f"  {pol:15s}: {score:.5f} (building_train_8: {baselines['building_train_8_mae_to_0'][pol]:.5f})")
    print(f"\nSaved inventory to {out_path}")


if __name__ == "__main__":
    main()
