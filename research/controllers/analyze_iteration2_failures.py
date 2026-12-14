"""Phân tích comfort và reward trên các trace đã kiểm kê."""

import argparse
import ast
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from smart_buildings.smart_control.simulator.setpoint_schedule import SetpointSchedule

from audit_rollout_artifacts import ROOT, digest

M4 = ROOT / "experiments/controllers/hybrid-m4-grouped-holdout-v1/scenarios"
STARTER = ROOT / "starter-kit/smart_buildings/training_scenarios"
STEPS = 8640


def schedule_from_config(path: Path) -> SetpointSchedule:
    source = path.read_text(encoding="utf-8")
    if re.search(r"^\s*holidays\s*=", source, re.M):
        raise ValueError(f"Cần đọc holiday binding trong {path}")

    def setting(name):
        matches = re.findall(fr"^{name}\s*=\s*(.+)$", source, re.M)
        if len(matches) != 1:
            raise ValueError(f"Không đọc được một giá trị {name} trong {path}")
        return ast.literal_eval(matches[0])

    return SetpointSchedule(
        setting("morning_start_hour"),
        setting("evening_start_hour"),
        (setting("heating_setpoint_day"), setting("cooling_setpoint_day")),
        (setting("heating_setpoint_night"), setting("cooling_setpoint_night")),
        time_zone=setting("time_zone"),
    )


def check_timestamps(*values):
    indexes = [pd.DatetimeIndex(pd.to_datetime(col, utc=True)) for col in values]
    timestamps = indexes[0]
    if timestamps.hasnans or timestamps.has_duplicates or not timestamps.is_monotonic_increasing:
        raise ValueError("Timestamp thiếu, trùng hoặc sai thứ tự.")
    if any(not i.equals(timestamps) for i in indexes[1:]):
        raise ValueError("Timestamp giữa các trace không khớp.")
    if len(timestamps) > 1 and not (np.diff(timestamps.asi8) == 300_000_000_000).all():
        raise ValueError("Bước thời gian phải là 5 phút.")
    return timestamps


def degree_hours(temperatures, low, high):
    cold = np.maximum(np.asarray(low)[:, None] - temperatures, 0.0)
    hot = np.maximum(temperatures - np.asarray(high)[:, None], 0.0)
    return cold / 12, hot / 12


def startup_mask(comfort, horizon=12):
    result = np.zeros(len(comfort), dtype=bool)
    for ix in np.flatnonzero(comfort[1:] & ~comfort[:-1]) + 1:
        result[ix:ix + horizon] = True
    return result & comfort


def analyze(entry):
    ids = entry["scenario"], entry["policy"]
    folder = (ROOT / entry["summary_path"]).parent
    tables = []
    for name in ("timeseries.csv", "reward_components.csv", "ahu_log.csv"):
        path = folder / name
        if digest(path) != entry["files"][name]["sha256"]:
            raise ValueError(f"SHA-256 thay đổi: {path}")
        tables.append(pd.read_csv(path))
    series, components, ahu = tables
    t = check_timestamps(*(frame["timestamp"] for frame in tables))
    if len(t) != STEPS:
        raise ValueError(f"Thiếu bước ở {ids}.")
    regret = -components["normalized_productivity_regret"].to_numpy()
    energy = components["normalized_energy_cost"].to_numpy()
    carbon = components["normalized_carbon_emission"].to_numpy()
    reward = series["reward"].to_numpy()
    if not np.allclose(reward, components["agent_reward"].to_numpy(), atol=1e-9):
        raise ValueError(f"Reward giữa log không khớp: {ids}")
    if not np.allclose(-reward, 0.6 * regret + 0.2 * energy + 0.2 * carbon, atol=1e-9):
        raise ValueError(f"Reward components không khớp: {ids}")
    if not math.isclose(abs(float(reward.mean())), entry["score"], abs_tol=1e-9):
        raise ValueError(f"Điểm từ trace không khớp: {ids}")
    config = M4 / ids[0] / "config.gin"
    if not config.is_file():
        config = STARTER / ids[0] / "config.gin"
    schedule = schedule_from_config(config)
    comfort = np.array([schedule.is_comfort_mode(x) for x in t])
    windows = np.array([schedule.get_temperature_window(x) for x in t])
    temp = series.filter(regex=r"^zone_\d+_temp$").to_numpy()
    cold, hot = degree_hours(temp, *windows.T)
    occupied = (series["occupancy"].to_numpy() > 0) & comfort
    startup = startup_mask(comfort)
    run = ahu.filter(regex=r"^ahu_run_cmds_\d+$").to_numpy()
    cold_hot = (cold > 0).any(axis=1) & (hot > 0).any(axis=1)
    occupied_deviation = (cold + hot)[occupied] * 12
    case = {
        "scenario": ids[0], "policy": ids[1], "score": entry["score"],
        "weighted_comfort_loss": float(0.6 * regret.mean()),
        "weighted_energy_loss": float(0.2 * energy.mean()),
        "weighted_carbon_loss": float(0.2 * carbon.mean()),
        "occupied_comfort_steps": int(occupied.sum()),
        "startup_loss_per_step": float(-reward[startup].mean()) if startup.any() else None,
        "offhours_loss_per_step": float(-reward[~comfort].mean()) if (~comfort).any() else None,
        "cold_zone_degree_hours": float(cold[occupied].sum()),
        "hot_zone_degree_hours": float(hot[occupied].sum()),
        "p90_zone_deviation_k": float(np.quantile(occupied_deviation, .90)) if occupied.any() else None,
        "worst_zone_deviation_k": float(occupied_deviation.max()) if occupied.any() else None,
        "mixed_zone_steps": int((cold_hot & occupied).sum()),
        "ahu_nonzero_run_fraction": float((run != 0).mean()),
        "ahu_run_changes": int((run[1:] != run[:-1]).sum()),
        "config_sha256": digest(config),
    }
    timeline = pd.DataFrame({
        "scenario": ids[0], "policy": ids[1], "timestamp": t,
        "loss": -reward, "comfort_loss": .6 * regret, "energy_loss": .2 * energy,
        "carbon_loss": .2 * carbon, "comfort_window": comfort,
        "startup_window": startup, "occupancy_total": series["occupancy"],
        "cold_zone_degree_hours": cold.sum(axis=1), "hot_zone_degree_hours": hot.sum(axis=1),
        "outdoor_air_k": ahu["outside_air"],
    })
    return case, timeline


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    entries = json.loads(args.coverage.read_text(encoding="utf-8"))
    reports, timelines = zip(*(analyze(x) for x in entries if x["coverage"] == "trace"))
    previous = {}
    for timeline in timelines:
        scenario = timeline["scenario"].iat[0]
        timestamps = timeline["timestamp"].array
        if scenario in previous and not timestamps.equals(previous[scenario]):
            raise ValueError(f"Các controller lệch timestamp ở {scenario}.")
        previous[scenario] = timestamps
    args.output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(reports).to_csv(args.output / "case_metrics.csv", index=False)
    pd.concat(timelines, ignore_index=True).to_csv(args.output / "step_metrics.csv.gz", index=False)
    print(f"Đã phân tích {len(reports)} trace và đối chiếu điểm với summary.")


if __name__ == "__main__":
    main()
