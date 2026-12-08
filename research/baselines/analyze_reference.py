"""Reproduce official P2.3 baseline scores and diagnostic summaries.

The script reads only the frozen manifest, validated result tree, starter-kit
weather inputs, and per-episode evaluator outputs. It does not run simulations
or alter the starter-kit source.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, median
from typing import Any, Iterable

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml


ROOT = Path(__file__).resolve().parents[2]
STARTER_ROOT = ROOT / "starter-kit"
RUN_DIR = ROOT / "experiments/baselines/baseline-reference-30x8640-v1"
OUTPUT_DIR = ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.3"
SCORER = STARTER_ROOT / "score_leaderboard.py"
COMPONENT_FIELDS = (
    "normalized_productivity_regret",
    "normalized_energy_cost",
    "normalized_carbon_emission",
)


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def finite_number(value: Any, context: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Expected numeric value for {context}, got {value!r}") from error
    if not math.isfinite(number):
        raise ValueError(f"Non-finite value for {context}: {value!r}")
    return number


def close(actual: float, expected: float, context: str) -> None:
    if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-6):
        raise ValueError(f"{context} mismatch: {actual} != {expected}")


def parse_timestamp(value: Any, context: str) -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    try:
        return datetime.fromisoformat(str(value)).replace(tzinfo=None)
    except ValueError as error:
        raise ValueError(f"Could not parse timestamp for {context}: {value!r}") from error


def weather_window_stats(
    weather_ids: Iterable[str], scenario_days: dict[str, int]
) -> dict[str, dict[str, Any]]:
    weather_dir = STARTER_ROOT / "smart_buildings/weather"
    weather_cache: dict[Path, list[dict[str, Any]]] = {}
    result: dict[str, dict[str, Any]] = {}

    for weather_id in sorted(set(weather_ids)):
        preset_path = weather_dir / f"{weather_id}.yaml"
        with preset_path.open(encoding="utf-8") as stream:
            preset = yaml.safe_load(stream)
        start = parse_timestamp(preset["start_timestamp"], weather_id)
        csv_path = (weather_dir / preset["weather_csv"]).resolve()
        if csv_path not in weather_cache:
            with csv_path.open(encoding="utf-8-sig", newline="") as stream:
                weather_cache[csv_path] = list(csv.DictReader(stream))

        days = scenario_days[weather_id]
        end = start + timedelta(days=days)
        temperatures: list[float] = []
        for row in weather_cache[csv_path]:
            raw_time = row.get("Time")
            if not raw_time:
                continue
            try:
                timestamp = datetime.strptime(raw_time, "%Y%m%d-%H%M")
            except ValueError as error:
                raise ValueError(f"Bad weather timestamp in {csv_path}: {raw_time}") from error
            if not start <= timestamp < end:
                continue
            if row.get("TempC") not in (None, ""):
                temperature_c = finite_number(row["TempC"], f"{weather_id}.TempC")
            elif row.get("TempF") not in (None, ""):
                temperature_c = (finite_number(row["TempF"], f"{weather_id}.TempF") - 32) * 5 / 9
            else:
                raise ValueError(f"No temperature column values in {csv_path}")
            temperatures.append(temperature_c)

        expected_rows = days * 24
        if len(temperatures) != expected_rows:
            raise ValueError(
                f"{weather_id}: expected {expected_rows} hourly weather values, "
                f"found {len(temperatures)}"
            )
        result[weather_id] = {
            "weather_station": weather_id.rsplit("_", 1)[0],
            "weather_window_hours": len(temperatures),
            "window_oat_mean_c": mean(temperatures),
            "window_oat_min_c": min(temperatures),
            "window_oat_max_c": max(temperatures),
        }
    return result


def load_episode(
    run_dir: Path,
    scenario_key: str,
    policy: str,
    steps_per_episode: int,
) -> dict[str, Any]:
    building, weather = scenario_key.split("/", maxsplit=1)
    episode_dir = run_dir / building / weather / policy
    summary_path = episode_dir / "summary.json"
    components_path = episode_dir / "reward_components.csv"
    if not summary_path.is_file() or not components_path.is_file():
        raise FileNotFoundError(f"Missing episode artifacts for {scenario_key}/{policy}")

    summary = read_json(summary_path)
    if summary.get("policy") != policy:
        raise ValueError(f"Policy mismatch in {summary_path}")
    if int(summary.get("total_steps", -1)) != steps_per_episode:
        raise ValueError(f"Wrong horizon in {summary_path}")

    component_sums = {field: 0.0 for field in COMPONENT_FIELDS}
    total_reward_from_components = 0.0
    row_count = 0
    weights = {
        "productivity": finite_number(summary["productivity_weight"], "productivity weight"),
        "energy": finite_number(summary["energy_weight"], "energy weight"),
        "carbon": finite_number(summary["carbon_weight"], "carbon weight"),
    }
    weight_sum = sum(weights.values())
    if weight_sum <= 0:
        raise ValueError(f"Invalid reward weights in {summary_path}")

    with components_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"agent_reward", *COMPONENT_FIELDS}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing required reward component fields in {components_path}")
        for row in reader:
            values = {
                field: finite_number(row[field], f"{components_path}:{field}")
                for field in COMPONENT_FIELDS
            }
            for field, value in values.items():
                component_sums[field] += value
            agent_reward = finite_number(row["agent_reward"], f"{components_path}:agent_reward")
            reconstructed = (
                values["normalized_productivity_regret"] * weights["productivity"]
                - values["normalized_energy_cost"] * weights["energy"]
                - values["normalized_carbon_emission"] * weights["carbon"]
            ) / weight_sum
            if not math.isclose(agent_reward, reconstructed, rel_tol=1e-6, abs_tol=5e-6):
                raise ValueError(
                    f"Reward formula mismatch for {scenario_key}/{policy} step {row_count}: "
                    f"{agent_reward} != {reconstructed}"
                )
            total_reward_from_components += agent_reward
            row_count += 1

    if row_count != steps_per_episode:
        raise ValueError(f"{components_path}: expected {steps_per_episode} rows, found {row_count}")
    total_reward = finite_number(summary["total_reward"], f"{summary_path}:total_reward")
    close(total_reward_from_components, total_reward, f"component reward total {scenario_key}/{policy}")
    for field, summary_field in (
        ("normalized_productivity_regret", "total_normalized_productivity_regret"),
        ("normalized_energy_cost", "total_normalized_energy_cost"),
        ("normalized_carbon_emission", "total_normalized_carbon_emission"),
    ):
        close(
            component_sums[field],
            finite_number(summary[summary_field], f"{summary_path}:{summary_field}"),
            f"{field} total {scenario_key}/{policy}",
        )

    mean_components = {field: component_sums[field] / steps_per_episode for field in COMPONENT_FIELDS}
    scenario_score = abs(total_reward / steps_per_episode)
    return {
        "scenario_key": scenario_key,
        "building": building,
        "weather": weather,
        "weather_station": weather.rsplit("_", 1)[0],
        "policy": policy,
        "steps": steps_per_episode,
        "total_reward": total_reward,
        "mean_reward_per_step": total_reward / steps_per_episode,
        "scenario_score": scenario_score,
        "avg_occupancy": finite_number(summary.get("avg_occupancy", 0), "avg_occupancy"),
        "avg_zone_temp_k": finite_number(summary.get("avg_zone_temp", 0), "avg_zone_temp"),
        "mean_normalized_productivity_regret_per_step": mean_components["normalized_productivity_regret"],
        "mean_normalized_energy_cost_per_step": mean_components["normalized_energy_cost"],
        "mean_normalized_carbon_emission_per_step": mean_components["normalized_carbon_emission"],
        "mean_productivity_loss_contribution": (
            -mean_components["normalized_productivity_regret"] * weights["productivity"] / weight_sum
        ),
        "mean_energy_penalty_contribution": (
            mean_components["normalized_energy_cost"] * weights["energy"] / weight_sum
        ),
        "mean_carbon_penalty_contribution": (
            mean_components["normalized_carbon_emission"] * weights["carbon"] / weight_sum
        ),
        "summary_path": (episode_dir / "summary.json").relative_to(ROOT).as_posix(),
    }


def score_with_official_scorer(
    policy: str, scenario_count: int, run_dir: Path
) -> tuple[float, str]:
    completed = subprocess.run(
        [
            sys.executable,
            str(SCORER),
            str(run_dir),
            "--policy",
            policy,
            "--baselines",
            "self",
            "--expect",
            str(scenario_count),
        ],
        cwd=STARTER_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    output = completed.stdout + completed.stderr
    if completed.returncode != 0:
        raise RuntimeError(f"Official scorer failed for {policy}:\n{output}")
    match = re.search(
        rf"{re.escape(policy)}: LEADERBOARD SCORE = ([0-9]+\.[0-9]+) over ([0-9]+) scenarios",
        output,
    )
    if not match:
        raise ValueError(f"Could not read official score for {policy}:\n{output}")
    if int(match.group(2)) != scenario_count:
        raise ValueError(f"Scorer used {match.group(2)} scenarios for {policy}")
    return float(match.group(1)), output


def group_summary(records: list[dict[str, Any]], group_field: str) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[(str(record[group_field]), record["policy"])].append(record)

    result: list[dict[str, Any]] = []
    for (group_name, policy), items in sorted(groups.items()):
        worst = max(items, key=lambda item: item["scenario_score"])
        row: dict[str, Any] = {
            group_field: group_name,
            "policy": policy,
            "scenario_count": len(items),
            "mean_scenario_score": mean(item["scenario_score"] for item in items),
            "median_scenario_score": median(item["scenario_score"] for item in items),
            "worst_scenario_score": worst["scenario_score"],
            "worst_scenario_key": worst["scenario_key"],
            "mean_total_reward": mean(item["total_reward"] for item in items),
            "mean_productivity_loss_contribution": mean(
                item["mean_productivity_loss_contribution"] for item in items
            ),
            "mean_energy_penalty_contribution": mean(
                item["mean_energy_penalty_contribution"] for item in items
            ),
            "mean_carbon_penalty_contribution": mean(
                item["mean_carbon_penalty_contribution"] for item in items
            ),
        }
        if group_field == "weather_station":
            rows_by_weather: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for item in items:
                rows_by_weather[item["weather"]].append(item)
            unique_weather_stats = [values[0] for values in rows_by_weather.values()]
            row.update(
                {
                    "weather_strip_count": len(unique_weather_stats),
                    "mean_window_oat_c": mean(item["window_oat_mean_c"] for item in unique_weather_stats),
                    "min_window_oat_c": min(item["window_oat_min_c"] for item in unique_weather_stats),
                    "max_window_oat_c": max(item["window_oat_max_c"] for item in unique_weather_stats),
                }
            )
        result.append(row)
    return result


def transfer_actuation_examples(
    records: list[dict[str, Any]], run_dir: Path
) -> list[dict[str, Any]]:
    transfer_rows = [row for row in records if row["policy"] == "transfer"]
    station_rows = group_summary(transfer_rows, "weather_station")
    cold_station = min(station_rows, key=lambda row: row["mean_window_oat_c"])["weather_station"]
    hottest_station = max(station_rows, key=lambda row: row["max_window_oat_c"])["weather_station"]
    selected = []
    for label, station in (
        ("coldest_mean_oat_station", cold_station),
        ("highest_oat_extreme_station", hottest_station),
    ):
        candidates = [row for row in transfer_rows if row["weather_station"] == station]
        selected.append((label, max(candidates, key=lambda row: row["scenario_score"])))

    examples: list[dict[str, Any]] = []
    seen: set[str] = set()
    for stress_label, record in selected:
        if record["scenario_key"] in seen:
            continue
        seen.add(record["scenario_key"])
        log_path = run_dir / record["building"] / record["weather"] / "transfer" / "ahu_log.csv"
        active_command_steps = 0
        nonzero_flow_steps = 0
        log_rows = 0
        with log_path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            command_fields = [
                name for name in (reader.fieldnames or []) if name.startswith("ahu_run_cmds_")
            ]
            flow_fields = [
                name for name in (reader.fieldnames or []) if name.startswith("ahu_flow_rates_")
            ]
            if not command_fields or not flow_fields:
                raise ValueError(f"Missing AHU command/flow fields in {log_path}")
            for row in reader:
                log_rows += 1
                commands = [
                    finite_number(row[name], f"{log_path}:{name}") for name in command_fields
                ]
                flows = [finite_number(row[name], f"{log_path}:{name}") for name in flow_fields]
                active_command_steps += int(any(value != 0 for value in commands))
                nonzero_flow_steps += int(any(value > 1e-9 for value in flows))
        if log_rows != record["steps"]:
            raise ValueError(f"{log_path}: expected {record['steps']} rows, found {log_rows}")
        examples.append(
            {
                "stress_selection": stress_label,
                "scenario_key": record["scenario_key"],
                "weather_station": record["weather_station"],
                "window_oat_mean_c": record["window_oat_mean_c"],
                "window_oat_min_c": record["window_oat_min_c"],
                "window_oat_max_c": record["window_oat_max_c"],
                "scenario_score": record["scenario_score"],
                "avg_zone_temp_k": record["avg_zone_temp_k"],
                "ahu_active_command_steps": active_command_steps,
                "nonzero_airflow_steps": nonzero_flow_steps,
                "steps": log_rows,
                "ahu_log_path": log_path.relative_to(ROOT).as_posix(),
            }
        )
    return examples


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Refusing to write an empty table: {path}")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_group_plot(
    rows: list[dict[str, Any]],
    group_field: str,
    group_order: list[str],
    policies: list[str],
    destination: Path,
    title: str,
    separate_policy: str,
) -> None:
    lookup = {(row[group_field], row["policy"]): row["mean_scenario_score"] for row in rows}
    positions = list(range(len(group_order)))
    main_policies = [policy for policy in policies if policy != separate_policy]
    width = 0.8 / max(len(main_policies), 1)
    fig, (ax, separate_ax) = plt.subplots(
        2,
        1,
        figsize=(max(10, len(group_order) * 1.4), 7.4),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1]},
    )
    for index, policy in enumerate(main_policies):
        offsets = [position - 0.4 + width * (index + 0.5) for position in positions]
        values = [lookup[(group, policy)] for group in group_order]
        ax.bar(offsets, values, width=width, label=policy)
    separate_values = [lookup[(group, separate_policy)] for group in group_order]
    separate_ax.bar(positions, separate_values, width=0.55, label=separate_policy, color="#8c5bb7")
    ax.set_ylabel("Score contribution\n(lower is better)")
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(title="Policies", ncols=min(len(main_policies), 4))
    separate_ax.set_ylabel(f"{separate_policy}\n(separate scale)")
    separate_ax.set_xticks(positions, group_order, rotation=25, ha="right")
    separate_ax.grid(axis="y", alpha=0.25)
    separate_ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(destination, dpi=160)
    plt.close(fig)


def render_report(
    policy_scores: list[dict[str, Any]],
    component_rows: list[dict[str, Any]],
    station_rows: list[dict[str, Any]],
    building_rows: list[dict[str, Any]],
    transfer_examples: list[dict[str, Any]],
    records: list[dict[str, Any]],
    run_id: str,
    manifest_hash: str,
    scenario_count: int,
    steps_per_episode: int,
) -> str:
    ordered_scores = sorted(policy_scores, key=lambda row: row["official_scorer_score"])
    score_table = "\n".join(
        f"| {index} | `{row['policy']}` | {row['official_scorer_score']:.5f} | {row['scenarios']} |"
        for index, row in enumerate(ordered_scores, 1)
    )
    components_table = "\n".join(
        "| `{policy}` | {score:.5f} | {productivity:.5f} | {energy:.5f} | {carbon:.5f} |".format(
            policy=row["policy"],
            score=row["official_scorer_score"],
            productivity=row["mean_productivity_loss_contribution"],
            energy=row["mean_energy_penalty_contribution"],
            carbon=row["mean_carbon_penalty_contribution"],
        )
        for row in sorted(component_rows, key=lambda item: item["official_scorer_score"])
    )
    transfer = next(row for row in component_rows if row["policy"] == "transfer")
    transfer_component_total = sum(
        transfer[field]
        for field in (
            "mean_productivity_loss_contribution",
            "mean_energy_penalty_contribution",
            "mean_carbon_penalty_contribution",
        )
    )
    transfer_productivity_share = (
        100 * transfer["mean_productivity_loss_contribution"] / transfer_component_total
    )
    transfer_examples_table = "\n".join(
        "| `{scenario}` | {station} | {oat:.2f} | {zone_temp:.2f} | {active}/{steps} | {flow}/{steps} | {score:.5f} |".format(
            scenario=row["scenario_key"],
            station=row["weather_station"],
            oat=row["window_oat_mean_c"],
            zone_temp=row["avg_zone_temp_k"],
            active=row["ahu_active_command_steps"],
            flow=row["nonzero_airflow_steps"],
            steps=row["steps"],
            score=row["scenario_score"],
        )
        for row in transfer_examples
    )
    station_names = sorted(
        {row["weather_station"] for row in station_rows},
        key=lambda station: mean(
            row["mean_window_oat_c"] for row in station_rows if row["weather_station"] == station
        ),
    )
    station_means = {
        row["weather_station"]: row["mean_window_oat_c"]
        for row in station_rows
        if row["policy"] == policy_scores[0]["policy"]
    }
    policy_names = [row["policy"] for row in policy_scores]
    station_table = "\n".join(
        "| {station} | {oat:.2f} | {scores} |".format(
            station=station,
            oat=station_means[station],
            scores=" / ".join(
                f"{next(row['mean_scenario_score'] for row in station_rows if row['weather_station'] == station and row['policy'] == policy):.5f}"
                for policy in policy_names
            ),
        )
        for station in station_names
    )
    worst_rows = []
    for score_row in ordered_scores:
        worst = max(
            (record for record in records if record["policy"] == score_row["policy"]),
            key=lambda record: record["scenario_score"],
        )
        worst_rows.append(
            f"| `{worst['policy']}` | `{worst['scenario_key']}` | "
            f"{worst['scenario_score']:.5f} | {worst['window_oat_mean_c']:.2f} |"
        )

    best = ordered_scores[0]
    worst_policy = ordered_scores[-1]
    station_worst = []
    for policy in policy_names:
        highest = max(
            (row for row in station_rows if row["policy"] == policy),
            key=lambda row: row["mean_scenario_score"],
        )
        station_worst.append(
            f"- `{policy}`: station `{highest['weather_station']}`, "
            f"mean window OAT {highest['mean_window_oat_c']:.2f} °C, "
            f"station-group score {highest['mean_scenario_score']:.5f} "
            f"({highest['scenario_count']} building/scenario pairs)."
        )

    return f"""# P2.3 — Baseline scoring and diagnostics

## Scope and provenance

- Run: `{run_id}`; manifest SHA-256: `{manifest_hash}`.
- Official starter-kit scorer: `starter-kit/score_leaderboard.py`, called with `--baselines self --expect {scenario_count}` for each policy.
- Frozen run validation passed before scoring; all {len(records)} episodes have {steps_per_episode} reward-component rows and match their `summary.json` totals.
- This is a local score on public training scenarios. It is not a hidden-test result or a Kaggle leaderboard submission.

The scorer computes `mean_s(abs(total_reward_s / {steps_per_episode}))` over the {scenario_count} manifest scenarios, with equal weight per scenario. Lower is better. The four shipped reference methods and `transfer` were scored from the same full run. The `transfer` value is the same local metric applied to that run policy; it is not one of the scorer's four built-in reference entries.

## Official scorer results

| Rank | Policy | Score (lower is better) | Scenarios |
|---:|---|---:|---:|
{score_table}

The best local score is `{best['policy']}` at **{best['official_scorer_score']:.5f}**. The highest is `{worst_policy['policy']}` at **{worst_policy['official_scorer_score']:.5f}**. These results describe only this public training set.

## Reward-component diagnostics

The columns below are mean **weighted loss contribution per control step** across scenario episodes. They are reconstructed from the normalized components and weights in `reward_components.csv`; the three loss terms sum to the official score up to scorer display rounding. They are normalized reward terms, not physical kWh, dollars, or kg CO₂.

| Policy | Official score | Productivity loss | Energy penalty | Carbon penalty |
|---|---:|---:|---:|---:|
{components_table}

## Building and weather diagnostics

These group means are diagnostic only; they do not replace the equal-weight score over all 30 scenario pairs.

![Score by weather station](baseline-reference-30x8640-v1-p2.3/score_by_weather_station.png)

Figure 1. Mean scenario-score contribution grouped by weather-station prefix; the OAT column is the mean across the station's selected hourly windows. Each bar summarizes six manifest pairs. The four shipped reference methods use the upper axis; the highest-scoring method (`{max(policy_scores, key=lambda row: row['official_scorer_score'])['policy']}`) is on a separate lower axis so differences among the reference methods remain legible. Grouping is descriptive and the weather windows vary within a station.

Weather groups, ordered by their measured mean OAT; score columns follow the policy order `{', '.join(policy_names)}`:

| Weather station | Mean window OAT (°C) | Scores in policy order |
|---|---:|---|
{station_table}

![Score by building](baseline-reference-30x8640-v1-p2.3/score_by_building.png)

Figure 2. Mean scenario-score contribution by building; each bar summarizes its five manifest weather pairings. The highest-scoring method is on a separate lower axis. This is a diagnostic grouping, not the primary metric.

### Worst scenario per policy

| Policy | Scenario | Score contribution | Window mean OAT (°C) |
|---|---|---:|---:|
{chr(10).join(worst_rows)}

### Highest-scoring station group per policy

{chr(10).join(station_worst)}

The observed station and scenario patterns identify where follow-up inspection is useful; they do not establish that outdoor temperature alone caused the failure. Building, occupancy schedule, weather-strip trajectory, and policy behavior vary together. P2.3 does not tune or modify any controller.

### `transfer` zero-action failure evidence

The starter-kit `transfer` example returns all-zero action vectors (`starter-kit/smart_buildings/baselines/transfer_policy.py`). In the worst `transfer` episodes within the coldest and highest-OAT station groups, the full-horizon AHU logs show:

| Scenario | Station | Window mean OAT (°C) | Mean zone temperature (K) | AHU active-command steps | Nonzero-airflow steps | Score |
|---|---|---:|---:|---:|---:|---:|
{transfer_examples_table}

Across the 30 episodes, productivity regret accounts for {transfer_productivity_share:.2f}% of `transfer`'s reward-loss decomposition; weighted energy and carbon penalties make up the small remainder. This matches the observed zero-action example leaving zones far outside comfortable temperatures. These checks identify the placeholder policy's failure mode; they do not indicate a tuned controller's behavior.

## Data checks and limitations

- Official scorer succeeded for all five policies and reported {scenario_count}/{scenario_count} scenarios each.
- Each episode's component CSV has exactly {steps_per_episode} rows; its reward sum and three normalized-component sums match the evaluator's `summary.json` within floating-point tolerance.
- The policy-level reward formula reconstructed from components and weights matches the saved `agent_reward` values.
- Weather-window OAT statistics were read from each manifest weather preset's source CSV over its configured {steps_per_episode // 288}-day window ({steps_per_episode // 12} hourly observations); the simulator control step is five minutes and weather is interpolated by the starter kit.
- Only the 30 public training pairs are scored. Group means use small, non-independent subsets and support diagnosis only; they cannot establish generalization or hidden-test rank.
- No simulator, baseline/controller, frozen manifest, or official scoring code was modified. No benchmark or model training was run for this analysis.

## Reproduction

From the workspace root:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/analyze_reference.py
```

The script writes the score and diagnostic CSVs, scorer stdout, plots, and this report under `reports/baselines/baseline-reference-30x8640-v1-p2.3/`.
"""


def main() -> int:
    manifest_path = RUN_DIR / "manifest.json"
    validation_path = RUN_DIR / "execution/validation.json"
    manifest = read_json(manifest_path)
    validation = read_json(validation_path)
    manifest_hash = sha256(manifest_path)
    if not validation.get("passed"):
        raise ValueError("Full-run validation did not pass")
    if validation.get("manifest_sha256") != manifest_hash:
        raise ValueError("The validation record does not match the current frozen manifest")

    expected_source_hash = manifest["provenance"]["source_sha256"].get("score_leaderboard.py")
    if expected_source_hash and sha256(SCORER) != expected_source_hash:
        raise ValueError("Starter-kit scorer hash differs from the frozen manifest")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=STARTER_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != manifest["provenance"]["starter_kit_commit"]:
        raise ValueError(f"Starter-kit HEAD mismatch: {head}")
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=STARTER_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    if status:
        raise ValueError(f"Starter-kit working tree is not clean:\n{status}")

    scenario_keys = manifest["dataset"]["scenario_keys"]
    policies = manifest["policies"]["run_together"]
    steps_per_episode = int(manifest["simulation"]["steps_per_scenario"])
    if len(scenario_keys) != validation["expected_episode_count"] // len(policies):
        raise ValueError("Manifest scenario count and validation episode count disagree")

    scenario_days: dict[str, int] = {}
    for scenario_key in scenario_keys:
        building, weather = scenario_key.split("/", maxsplit=1)
        config_path = STARTER_ROOT / "smart_buildings/training_scenarios" / building / weather / "config.yaml"
        with config_path.open(encoding="utf-8") as stream:
            config = yaml.safe_load(stream)
        scenario_days[weather] = int(config["simulation"]["num_days_in_episode"])
    weather_stats = weather_window_stats(
        [key.split("/", maxsplit=1)[1] for key in scenario_keys], scenario_days
    )

    records = [
        load_episode(RUN_DIR, scenario_key, policy, steps_per_episode)
        for scenario_key in scenario_keys
        for policy in policies
    ]
    expected_pairs = {(key, policy) for key in scenario_keys for policy in policies}
    actual_pairs = {(row["scenario_key"], row["policy"]) for row in records}
    if actual_pairs != expected_pairs or len(records) != len(expected_pairs):
        raise ValueError("Observed episode pairs do not exactly match the frozen manifest")
    for record in records:
        record.update(weather_stats[record["weather"]])

    scorer_outputs: list[str] = []
    policy_scores = []
    for policy in policies:
        scorer_score, scorer_output = score_with_official_scorer(policy, len(scenario_keys), RUN_DIR)
        scorer_outputs.append(f"### {policy}\n{scorer_output.rstrip()}\n")
        raw_formula_score = mean(
            row["scenario_score"] for row in records if row["policy"] == policy
        )
        close(scorer_score, round(raw_formula_score, 5), f"official score {policy}")
        policy_scores.append(
            {
                "policy": policy,
                "official_scorer_score": scorer_score,
                "raw_formula_score_full_precision": raw_formula_score,
                "scenarios": sum(row["policy"] == policy for row in records),
                "steps_per_episode": steps_per_episode,
            }
        )

    component_rows = []
    for score_row in policy_scores:
        policy_records = [row for row in records if row["policy"] == score_row["policy"]]
        component_rows.append(
            {
                **score_row,
                "mean_productivity_loss_contribution": mean(
                    row["mean_productivity_loss_contribution"] for row in policy_records
                ),
                "mean_energy_penalty_contribution": mean(
                    row["mean_energy_penalty_contribution"] for row in policy_records
                ),
                "mean_carbon_penalty_contribution": mean(
                    row["mean_carbon_penalty_contribution"] for row in policy_records
                ),
                "mean_normalized_productivity_regret_per_step": mean(
                    row["mean_normalized_productivity_regret_per_step"] for row in policy_records
                ),
                "mean_normalized_energy_cost_per_step": mean(
                    row["mean_normalized_energy_cost_per_step"] for row in policy_records
                ),
                "mean_normalized_carbon_emission_per_step": mean(
                    row["mean_normalized_carbon_emission_per_step"] for row in policy_records
                ),
            }
        )
        reconstructed_score = sum(
            component_rows[-1][field]
            for field in (
                "mean_productivity_loss_contribution",
                "mean_energy_penalty_contribution",
                "mean_carbon_penalty_contribution",
            )
        )
        close(
            reconstructed_score,
            score_row["raw_formula_score_full_precision"],
            f"component decomposition {score_row['policy']}",
        )

    building_rows = group_summary(records, "building")
    station_rows = group_summary(records, "weather_station")
    transfer_examples = transfer_actuation_examples(records, RUN_DIR)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUTPUT_DIR / "policy_scores.csv", policy_scores)
    write_csv(OUTPUT_DIR / "component_diagnostics.csv", component_rows)
    write_csv(OUTPUT_DIR / "scenario_diagnostics.csv", records)
    write_csv(OUTPUT_DIR / "building_diagnostics.csv", building_rows)
    write_csv(OUTPUT_DIR / "weather_station_diagnostics.csv", station_rows)
    write_csv(OUTPUT_DIR / "transfer_actuation_examples.csv", transfer_examples)
    (OUTPUT_DIR / "official_scorer_output.txt").write_text(
        "\n".join(scorer_outputs) + "\n", encoding="utf-8"
    )

    station_order = sorted(
        {row["weather_station"] for row in station_rows},
        key=lambda station: mean(
            row["mean_window_oat_c"] for row in station_rows if row["weather_station"] == station
        ),
    )
    building_order = list(dict.fromkeys(key.split("/", maxsplit=1)[0] for key in scenario_keys))
    separated_policy = max(policy_scores, key=lambda row: row["official_scorer_score"])["policy"]
    save_group_plot(
        station_rows,
        "weather_station",
        station_order,
        policies,
        OUTPUT_DIR / "score_by_weather_station.png",
        "P2.3: Baseline score by training weather station",
        separated_policy,
    )
    save_group_plot(
        building_rows,
        "building",
        building_order,
        policies,
        OUTPUT_DIR / "score_by_building.png",
        "P2.3: Baseline score by training building",
        separated_policy,
    )

    report = render_report(
        policy_scores,
        component_rows,
        station_rows,
        building_rows,
        transfer_examples,
        records,
        manifest["run_id"],
        manifest_hash,
        len(scenario_keys),
        steps_per_episode,
    )
    report_path = ROOT / "reports/baselines/baseline-reference-30x8640-v1-p2.3.md"
    report_path.write_text(report, encoding="utf-8")

    metadata = {
        "run_id": manifest["run_id"],
        "manifest_sha256": manifest_hash,
        "starter_kit_commit": head,
        "validation_passed": bool(validation["passed"]),
        "validation_errors": validation["errors"],
        "scenario_count": len(scenario_keys),
        "policy_count": len(policies),
        "episode_count": len(records),
        "steps_per_episode": steps_per_episode,
        "scorer": "starter-kit/score_leaderboard.py",
        "scorer_sha256": sha256(SCORER),
        "scorer_baselines_mode": "self",
        "scoring_method": "mean_s(abs(total_reward_s / steps_per_episode))",
        "source_data_scope": "public training manifest scenarios only",
        "starter_kit_working_tree_clean": True,
        "all_component_checks_passed": True,
        "outputs": [
            "policy_scores.csv",
            "component_diagnostics.csv",
            "scenario_diagnostics.csv",
            "building_diagnostics.csv",
            "weather_station_diagnostics.csv",
            "transfer_actuation_examples.csv",
            "official_scorer_output.txt",
            "score_by_weather_station.png",
            "score_by_building.png",
            "../baseline-reference-30x8640-v1-p2.3.md",
        ],
    }
    (OUTPUT_DIR / "p2.3_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({"scores": policy_scores, "report": report_path.as_posix(), "output_dir": OUTPUT_DIR.as_posix()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
