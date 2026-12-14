"""Định vị zone nóng/lạnh cùng lúc theo mapping AHU của trace gốc."""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from smart_buildings import evaluate

from analyze_iteration2_failures import M4, STARTER as TRAINING, check_timestamps, schedule_from_config
from evaluate_iteration2 import ROOT, STARTER, read_json, sha256
from run_hybrid import atomic_json


def assess(temperatures, occupied, windows, zone_ids, assignments):
    index = {zone: n for n, zone in enumerate(zone_ids)}
    flat = [zone for rooms in assignments.values() for zone in rooms]
    if len(index) != len(zone_ids) or len(flat) != len(set(flat)) or set(flat) != set(index):
        raise ValueError("Mapping VAV/AHU không khớp các cột nhiệt độ.")
    cold = temperatures < windows[:, :1]
    hot = temperatures > windows[:, 1:]
    any_ahu = np.zeros(len(temperatures), dtype=bool)
    counts = {}
    for ahu, rooms in assignments.items():
        slots = [index[room] for room in rooms]
        within_ahu = cold[:, slots].any(axis=1) & hot[:, slots].any(axis=1) & occupied
        counts[ahu] = int(within_ahu.sum())
        any_ahu |= within_ahu
    building_mix = cold.any(axis=1) & hot.any(axis=1) & occupied
    return {
        "occupied_comfort_steps": int(occupied.sum()),
        "building_mixed_steps": int(building_mix.sum()),
        "within_ahu_mixed_steps": int(any_ahu.sum()),
        "within_ahu_by_device": counts,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    coverage = read_json(ROOT / "reports/research_iteration_2/r1_1/coverage.json")
    traces = [
        row for row in coverage if row["scenario"] == args.scenario and row["coverage"] == "trace"
    ]
    if not traces:
        raise ValueError("Không có trace hợp lệ cho kịch bản.")
    config = M4 / args.scenario / "config.gin"
    if not config.is_file():
        config = TRAINING / args.scenario / "config.gin"
    original = Path.cwd()
    os.chdir(STARTER)
    env = None
    try:
        env = evaluate.load_hybrid_environment(config)
        hvac = env.building.simulator._hvac
        # SimulationTracker saves one temperature per hvac._vavs.values() in
        # dict insertion order, with column names zone_{index}_temp.
        zone_ids = list(hvac._vavs)
        assignments = {}
        for zone, vav in hvac._vavs.items():
            assignments.setdefault(vav._air_handler.device_id(), []).append(zone)
        metadata_assignments = evaluate.get_ahu_zone_assignments(env, rename_rooms_to_vavs=True)
        if {k: set(v) for k, v in assignments.items()} != {k: set(v) for k, v in metadata_assignments.items()}:
            raise ValueError("Mapping VAV từ simulator không khớp metadata policy.")
    finally:
        if env is not None:
            env.close()
        os.chdir(original)
    schedule = schedule_from_config(config)
    output = {"scenario": args.scenario, "config_sha256": sha256(config), "policies": {}}
    for row in traces:
        summary = ROOT / row["summary_path"]
        path = summary.with_name("timeseries.csv")
        digest = sha256(path)
        if digest != row["files"][path.name]["sha256"]:
            raise ValueError(f"SHA-256 trace không khớp: {path}")
        frame = pd.read_csv(path)
        t = check_timestamps(frame["timestamp"])
        if len(t) != 8640:
            raise ValueError(f"Thiếu bước ở {path}.")
        windows = np.array([schedule.get_temperature_window(ts) for ts in t])
        occupied = (frame["occupancy"].to_numpy() > 0) & [schedule.is_comfort_mode(ts) for ts in t]
        columns = [f"zone_{i}_temp" for i in range(len(zone_ids))]
        if set(frame.filter(regex=r"^zone_\d+_temp$").columns) != set(columns):
            raise ValueError(f"Cột nhiệt độ trace không khớp topology: {path}")
        output["policies"][row["policy"]] = {
            "trace_sha256": digest, **assess(frame[columns].to_numpy(), occupied, windows, zone_ids, assignments),
        }
    atomic_json(args.output, output)
    print(f"Đã kiểm mixed demand theo AHU của {args.scenario}.")


if __name__ == "__main__":
    main()
