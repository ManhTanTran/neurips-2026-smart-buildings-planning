"""Reconcile the pilot supervisor record with sampled evaluator-process metrics."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path
from typing import Any


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("samples", type=Path)
    args = parser.parse_args()

    report: dict[str, Any] = json.loads(args.report.read_text(encoding="utf-8"))
    with args.samples.open("r", encoding="utf-8-sig", newline="") as stream:
        samples = list(csv.DictReader(stream))
    if not samples:
        raise SystemExit("No process-resource samples were recorded")

    cpu_total = 0.0
    for label, episode in report["episodes"].items():
        cpu_column = f"{label}_cpu_seconds"
        peak_column = f"{label}_peak_working_set_bytes"
        cpu_values = [float(row[cpu_column]) for row in samples if row.get(cpu_column)]
        peak_values = [float(row[peak_column]) for row in samples if row.get(peak_column)]
        if not cpu_values or not peak_values:
            raise SystemExit(f"Missing process samples for pilot episode: {label}")
        cpu_seconds = max(cpu_values)
        wall_seconds = float(episode["wall_seconds"])
        episode["cpu_seconds"] = round(cpu_seconds, 2)
        episode["cpu_utilization_one_core_percent"] = (
            round(100 * cpu_seconds / wall_seconds, 2) if wall_seconds > 0 else None
        )
        episode["peak_working_set_mb"] = round(max(peak_values) / (1024**2), 2)
        episode["resource_measurement_pid"] = int(samples[-1][f"{label}_pid"])
        cpu_total += cpu_seconds

    free_values = [
        int(row["free_physical_bytes"])
        for row in samples
        if row.get("free_physical_bytes")
    ]
    makespan = float(report["makespan_seconds"])
    if isinstance(report.get("started_at_utc"), dict):
        starts = [
            episode.get("started_at_utc")
            for episode in report["episodes"].values()
            if episode.get("started_at_utc")
        ]
        report["started_at_utc"] = min(starts) if starts else None
    logical_cpus = int(report["logical_cpu_count"])
    report["aggregate_cpu_utilization_all_logical_percent"] = (
        round(100 * cpu_total / (makespan * logical_cpus), 2)
        if makespan > 0 and logical_cpus > 0
        else None
    )
    report["minimum_free_physical_memory_mb"] = (
        round(min(free_values) / (1024**2), 2) if free_values else None
    )
    report["resource_samples_csv"] = str(args.samples.resolve())
    report["resource_measurement_source"] = (
        "PowerShell Get-Process samples of the evaluator child PIDs at 10-second intervals; "
        "system available memory sampled from Win32_OperatingSystem."
    )
    report["resource_sampling_passed"] = True
    validation_path = args.report.parent / "validation.json"
    if validation_path.is_file():
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        report["validation"] = {
            "passed": validation.get("passed"),
            "expected_episode_count": validation.get("expected_episode_count"),
            "completed_episode_count": validation.get("completed_episode_count"),
            "missing_episode_count": validation.get("missing_episode_count"),
            "output_bytes": validation.get("output_bytes"),
        }
    manifest_path = args.report.parents[2] / report["run_id"] / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_episode_count = int(manifest["outputs"]["expected_summary_count"])
    pilot_output_bytes = sum(
        int(episode["output_bytes"]) for episode in report["episodes"].values()
    )
    mean_episode_output = pilot_output_bytes / max(len(report["episodes"]), 1)
    report["storage_estimate"] = {
        "pilot_total_output_bytes": pilot_output_bytes,
        "pilot_mean_output_bytes_per_episode": round(mean_episode_output, 2),
        "expected_full_episode_count": expected_episode_count,
        "projected_full_output_bytes_by_pilot_mean": round(
            mean_episode_output * expected_episode_count
        ),
        "projection_note": (
            "Extrapolates two pilot episodes on building_train_1; other buildings have "
            "different zone/AHU widths, so treat as an order-of-magnitude estimate."
        ),
        "free_disk_bytes_at_report_time": shutil.disk_usage(args.report.parent).free,
    }
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
