"""Export a flat, raw-episode summary for the frozen P2.2 baseline run.

This utility does not run the simulator or leaderboard scorer. It reads the
existing per-episode summary.json files and writes a compact CSV/JSON index.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUN_DIR = ROOT / "experiments/baselines/baseline-reference-30x8640-v1"
DEFAULT_OUTPUT_DIR = ROOT / "reports/baselines/baseline-reference-30x8640-v1-summary"

SUMMARY_FIELDS = (
    "total_reward",
    "avg_reward",
    "avg_occupancy",
    "avg_zone_temp",
    "productivity_weight",
    "energy_weight",
    "carbon_weight",
    "total_normalized_productivity_regret",
    "total_normalized_energy_cost",
    "total_normalized_carbon_emission",
    "seconds_per_step",
    "n_discrete_action",
    "n_continuous_action",
    "num_zone_temp_features",
    "num_ahus",
)
CSV_COLUMNS = (
    "building",
    "weather",
    "scenario_key",
    "policy",
    "total_steps",
    *SUMMARY_FIELDS,
    "tracker_step_seconds",
    "summary_path",
)


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def render_readme(overview: dict[str, Any]) -> str:
    return f"""# Baseline run summary — {overview['run_id']}

This folder contains a flat index of the raw per-episode evaluator summaries.
It does not copy the approximately 1.93 GB raw result tree.

## Files

- `episode_results.csv`: one row for each `{overview['expected_episode_count']}` official episode.
- `run_overview.json`: run identity, counts, validation state, and source manifest hash.

## Scope

- {overview['scenario_count']} frozen building/weather scenario pairs.
- {overview['policy_count']} policies; `{overview['episode_count']}` official episodes.
- {overview['steps_per_episode']} control steps per episode; `{overview['total_control_steps']}` steps total.
- Frozen manifest SHA-256: `{overview['manifest_sha256']}`.
- P2.2 validation: `passed={str(overview['validation_passed']).lower()}`.

`episode_results.csv` copies raw fields from each `summary.json`. In particular,
`total_reward` is the evaluator's per-episode return. `tracker_step_seconds` is
`seconds_per_step × total_steps`; the evaluator times `tracker.step()` only,
excluding policy action calculation and output/chart writing.

This is an episode-level raw data index, not a leaderboard score or policy
ranking. No official scorer was run for P2.2. Per-policy rows in
`run_overview.json` report episode counts only.

## Source and regeneration

The detailed outputs remain under
`experiments/baselines/{overview['run_id']}/building_<id>/<weather>/<policy>/`.
The frozen manifest and validation report are under that run's root and
`execution/validation.json` respectively.
For execution/runtime details, see `../baseline-reference-30x8640-v1.md`.

Regenerate from the workspace root with:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/export_reference_summary.py
```

The script reads only existing JSON summaries and validation metadata. It does
not modify the run outputs, manifest, simulator, or controller.
"""


def export_summary(run_dir: Path, output_dir: Path) -> dict[str, Any]:
    run_dir = run_dir.resolve()
    output_dir = output_dir.resolve()
    manifest_path = run_dir / "manifest.json"
    validation_path = run_dir / "execution/validation.json"
    if not manifest_path.is_file() or not validation_path.is_file():
        raise FileNotFoundError("Run manifest or final validation.json is missing")

    manifest = load_json(manifest_path)
    validation = load_json(validation_path)
    manifest_sha256 = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    scenarios = manifest["dataset"]["scenario_keys"]
    policies = manifest["policies"]["run_together"]
    expected_steps = manifest["simulation"]["steps_per_scenario"]
    expected = {(scenario, policy) for scenario in scenarios for policy in policies}

    rows: list[dict[str, Any]] = []
    observed: set[tuple[str, str]] = set()
    for summary_path in sorted(run_dir.glob("building_*/*/*/summary.json")):
        relative = summary_path.relative_to(run_dir)
        building, weather, policy = relative.parts[:3]
        scenario_key = f"{building}/{weather}"
        summary = load_json(summary_path)
        key = (scenario_key, policy)
        if key not in expected:
            raise ValueError(f"Unexpected episode in result tree: {relative}")
        if key in observed:
            raise ValueError(f"Duplicate episode in result tree: {relative}")
        if summary.get("policy") != policy:
            raise ValueError(f"Policy mismatch in {relative}")
        if summary.get("total_steps") != expected_steps:
            raise ValueError(
                f"Expected {expected_steps} steps in {relative}, "
                f"found {summary.get('total_steps')!r}"
            )

        row: dict[str, Any] = {
            "building": building,
            "weather": weather,
            "scenario_key": scenario_key,
            "policy": policy,
            "total_steps": summary["total_steps"],
        }
        for field in SUMMARY_FIELDS:
            row[field] = summary.get(field)
        seconds_per_step = summary.get("seconds_per_step")
        row["tracker_step_seconds"] = (
            seconds_per_step * summary["total_steps"]
            if seconds_per_step is not None
            else None
        )
        row["summary_path"] = relative.as_posix()
        rows.append(row)
        observed.add(key)

    missing = sorted(expected - observed)
    if missing:
        raise ValueError(f"Missing {len(missing)} expected episodes: {missing[:5]}")
    if len(rows) != validation.get("expected_episode_count"):
        raise ValueError(
            "Summary count does not match final validation.json: "
            f"{len(rows)} vs {validation.get('expected_episode_count')}"
        )
    if not validation.get("passed"):
        raise ValueError("The official full-run validator did not pass")
    if validation.get("manifest_sha256") != manifest_sha256:
        raise ValueError("Manifest file hash does not match the frozen validation hash")

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "episode_results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)

    overview = {
        "run_id": manifest["run_id"],
        "run_dir": run_dir.as_posix(),
        "manifest_sha256": manifest_sha256,
        "scenario_count": len(scenarios),
        "policy_count": len(policies),
        "expected_episode_count": len(expected),
        "episode_count": len(rows),
        "steps_per_episode": expected_steps,
        "total_control_steps": len(rows) * expected_steps,
        "validation_passed": bool(validation["passed"]),
        "validation_errors": validation["errors"],
        "raw_output_bytes": validation["output_bytes"],
        "official_score_computed": False,
        "policy_episode_counts": {
            policy: sum(row["policy"] == policy for row in rows)
            for policy in policies
        },
    }
    overview_path = output_dir / "run_overview.json"
    overview_path.write_text(
        json.dumps(overview, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (output_dir / "README.md").write_text(render_readme(overview), encoding="utf-8")
    return overview


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    overview = export_summary(args.run_dir, args.output_dir)
    print(json.dumps(overview, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
