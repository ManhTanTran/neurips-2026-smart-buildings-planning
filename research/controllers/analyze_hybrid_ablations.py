"""Summarize measured P4 ablations on the same full-horizon scenario subset."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
P2_RUN = ROOT / "experiments/baselines/baseline-reference-30x8640-v1"
DEFAULT_PILOT = ROOT / "experiments/controllers/hybrid-p4-v1-pilot"
DEFAULT_ABLATIONS = ROOT / "experiments/controllers/hybrid-p4-v1-ablations"
DEFAULT_OUTPUT = ROOT / "reports/controllers"
BASELINES = ("bang_bang", "fixed_setpoint", "pid", "pid_water")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def summarize_run(run_dir: Path, expected_keys: list[str]) -> dict[str, Any]:
    manifest = read_json(run_dir / "manifest.json")
    status = read_json(run_dir / "execution/status.json")
    validation = status.get("validation", {})
    if status.get("status") != "completed" or not validation.get("passed"):
        raise RuntimeError(f"run has not passed validation: {run_dir}")
    if manifest.get("dataset", {}).get("scenario_keys") != expected_keys:
        raise RuntimeError(f"scenario subset differs from pilot: {run_dir}")
    steps = manifest.get("simulation", {}).get("steps_per_scenario")
    if steps != 8640:
        raise RuntimeError(f"ablation must use 8,640 steps: {run_dir}")

    scenario_rows: dict[str, dict[str, Any]] = {}
    for key in expected_keys:
        building, weather = key.split("/", 1)
        summary_path = run_dir / building / weather / "hybrid/summary.json"
        summary = read_json(summary_path)
        reward = summary.get("total_reward")
        if (
            summary.get("policy") != "hybrid"
            or summary.get("total_steps") != steps
            or not isinstance(reward, (int, float))
            or isinstance(reward, bool)
            or not math.isfinite(float(reward))
        ):
            raise RuntimeError(f"invalid full-horizon summary: {summary_path}")
        scenario_rows[key] = {
            "total_reward": float(reward),
            "score": abs(float(reward)) / steps,
            "seconds_per_step": summary.get("seconds_per_step"),
        }
    return {
        "run_id": manifest["run_id"],
        "run_dir": run_dir,
        "manifest": manifest,
        "scenario_rows": scenario_rows,
    }


def load_baseline_scores(keys: list[str], steps: int) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for key in keys:
        building, weather = key.split("/", 1)
        result[key] = {}
        for policy in BASELINES:
            summary = read_json(
                P2_RUN / building / weather / policy / "summary.json"
            )
            if summary.get("total_steps") != steps:
                raise RuntimeError(f"baseline horizon mismatch for {key}/{policy}")
            reward = float(summary["total_reward"])
            if not math.isfinite(reward):
                raise RuntimeError(f"non-finite baseline reward for {key}/{policy}")
            result[key][policy] = abs(reward) / steps
    return result


def discover_ablations(root: Path) -> list[Path]:
    return sorted(
        path.parent
        for path in root.glob("*/manifest.json")
        if path.parent.is_dir()
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-dir", type=Path, default=DEFAULT_PILOT)
    parser.add_argument("--ablations-dir", type=Path, default=DEFAULT_ABLATIONS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    pilot_manifest = read_json(args.pilot_dir / "manifest.json")
    scenario_keys = pilot_manifest["dataset"]["scenario_keys"]
    if len(scenario_keys) != 2:
        parser.error("the P4.4 diagnostic table expects the frozen two-scenario pilot subset")
    runs = [summarize_run(args.pilot_dir, scenario_keys)]
    runs.extend(
        summarize_run(path, scenario_keys)
        for path in discover_ablations(args.ablations_dir)
    )
    if len(runs) < 2:
        parser.error("no completed ablation runs found")

    baseline_scores = load_baseline_scores(scenario_keys, 8640)
    default = runs[0]
    default_average = sum(
        default["scenario_rows"][key]["score"] for key in scenario_keys
    ) / len(scenario_keys)

    rows: list[dict[str, Any]] = []
    for run in runs:
        config = run["manifest"]["policy"]["config"]
        for key in scenario_keys:
            item = run["scenario_rows"][key]
            default_score = default["scenario_rows"][key]["score"]
            rows.append(
                {
                    "variant": run["run_id"],
                    "scenario": key,
                    "total_reward": item["total_reward"],
                    "score": item["score"],
                    "delta_vs_default": item["score"] - default_score,
                    "seconds_per_step": item["seconds_per_step"],
                    "config_json": json.dumps(config, sort_keys=True),
                    **{
                        f"baseline_{policy}_score": baseline_scores[key][policy]
                        for policy in BASELINES
                    },
                }
            )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "hybrid-p4-v1-ablations.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary_rows: list[dict[str, Any]] = []
    for run in runs:
        values = [run["scenario_rows"][key]["score"] for key in scenario_keys]
        average = sum(values) / len(values)
        summary_rows.append(
            {
                "variant": run["run_id"],
                "average_score": average,
                "delta_vs_default": average - default_average,
                "config": run["manifest"]["policy"]["config"],
            }
        )
    baseline_average = {
        policy: sum(baseline_scores[key][policy] for key in scenario_keys)
        / len(scenario_keys)
        for policy in BASELINES
    }

    report = [
        "# P4.4 — Controller Ablations",
        "",
        "All values below use the same two public training pairs and 8,640 steps per episode. The subset contains one small/cold and one large/hot case. Scores are `abs(total_reward) / 8640`; lower is better. These results are diagnostic only and do not replace the 30-scenario P4.5 metric.",
        "",
        f"Scenarios: `{scenario_keys[0]}`, `{scenario_keys[1]}`.",
        "",
        "| Variant | Mean score (2 cases) | Δ vs default | Config change |",
        "|---|---:|---:|---|",
    ]
    for item in summary_rows:
        config = item["config"]
        changes = {
            key: value
            for key, value in config.items()
            if value != default["manifest"]["policy"]["config"].get(key)
        }
        label = "default (pilot)" if item["variant"] == default["run_id"] else item["variant"]
        report.append(
            f"| `{label}` | {item['average_score']:.5f} | {item['delta_vs_default']:+.5f} | `{json.dumps(changes, sort_keys=True) if changes else 'none'}` |"
        )
    report.extend(
        [
            "",
            "## Measured P2 references on the same two pairs",
            "",
            "| Baseline | Mean score (2 cases) |",
            "|---|---:|",
        ]
    )
    report.extend(
        f"| `{policy}` | {score:.5f} |"
        for policy, score in sorted(baseline_average.items(), key=lambda item: item[1])
    )
    report.extend(
        [
            "",
            "## Interpretation limits",
            "",
            "- Each ablation changes one config field relative to the default controller; exact configs and per-scenario rewards are in the CSV and per-run manifests.",
            "- The two-case subset is too small to select a winning controller. No parameter was selected from these diagnostic results.",
            "- Predictive control remains disabled in the P4.5 default. The predictive-on run is an explicitly causal trend/comfort-soon diagnostic; any decision to retain it requires grouped validation in P5.",
            "- Smoke-test results are not included in this table.",
        ]
    )
    markdown_path = args.output_dir / "hybrid-p4-v1-ablations.md"
    markdown_path.write_text("\n".join(report) + "\n", encoding="utf-8")

    pilot_status = read_json(args.pilot_dir / "execution/status.json")
    pilot_times = {
        item["scenario"]: item["wall_seconds"]
        for item in pilot_status["scenario_results"]
    }
    resource_path = args.pilot_dir / "execution/resource_samples.jsonl"
    samples = [
        json.loads(line)
        for line in resource_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if resource_path.is_file() else []
    worker_memory = [
        process["working_set_gb"]
        for sample in samples
        for process in sample.get("evaluator_processes", [])
        if process.get("working_set_gb", 0) > 0.1
    ]
    baseline_total_seconds = 0.0
    baseline_ratios = []
    for key, hybrid_seconds in pilot_times.items():
        building, weather = key.split("/", 1)
        summary = read_json(
            P2_RUN / building / weather / "pid_water/summary.json"
        )
        baseline_seconds = float(summary["total_steps"]) * float(
            summary["seconds_per_step"]
        )
        baseline_ratios.append(hybrid_seconds / baseline_seconds)
    all_scenario_dirs = [
        path
        for building_dir in P2_RUN.glob("building_*")
        for path in building_dir.iterdir()
        if (path / "pid_water/summary.json").is_file()
    ]
    baseline_total_seconds = sum(
        float((read_json(path / "pid_water/summary.json"))["total_steps"])
        * float((read_json(path / "pid_water/summary.json"))["seconds_per_step"])
        for path in all_scenario_dirs
    )
    ratio = sum(baseline_ratios) / len(baseline_ratios)
    pilot_metrics = {
        "pilot_run_id": pilot_status["run_id"],
        "pilot_scenario_wall_seconds": pilot_times,
        "pilot_elapsed_wall_seconds": (
            dt.datetime.fromisoformat(pilot_status["finished_at_utc"])
            - dt.datetime.fromisoformat(pilot_status["started_at_utc"])
        ).total_seconds(),
        "pilot_output_bytes": pilot_status["validation"]["output_bytes"],
        "observed_max_evaluator_working_set_gb": max(worker_memory) if worker_memory else None,
        "sampled_min_free_ram_gb": min(
            (sample["free_ram_gb"] for sample in samples), default=None
        ),
        "p2_pid_water_30_episode_estimate_hours": baseline_total_seconds / 3600,
        "hybrid_to_pid_water_runtime_ratio_on_two_pilot_cases": ratio,
        "estimated_full_run_hours_at_one_worker": baseline_total_seconds * ratio / 3600,
        "estimate_note": "Projected from P2 measured per-episode runtimes scaled by hybrid/pid_water ratio on two full-horizon representative scenarios; not a measured 30-scenario runtime.",
    }
    (args.output_dir / "hybrid-p4-v1-pilot-metrics.json").write_text(
        json.dumps(pilot_metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "ablation_csv": str(csv_path),
                "ablation_report": str(markdown_path),
                "pilot_metrics": pilot_metrics,
                "variant_count": len(runs),
                "scenario_count_per_variant": len(scenario_keys),
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
