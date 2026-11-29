# P2.3 — Baseline scoring and diagnostics

## Scope and provenance

- Run: `baseline-reference-30x8640-v1`; manifest SHA-256: `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`.
- Official starter-kit scorer: `starter-kit/score_leaderboard.py`, called with `--baselines self --expect 30` for each policy.
- Frozen run validation passed before scoring; all 150 episodes have 8640 reward-component rows and match their `summary.json` totals.
- This is a local score on public training scenarios. It is not a hidden-test result or a Kaggle leaderboard submission.

The scorer computes `mean_s(abs(total_reward_s / 8640))` over the 30 manifest scenarios, with equal weight per scenario. Lower is better. The four shipped reference methods and `transfer` were scored from the same full run. The `transfer` value is the same local metric applied to that run policy; it is not one of the scorer's four built-in reference entries.

## Official scorer results

| Rank | Policy | Score (lower is better) | Scenarios |
|---:|---|---:|---:|
| 1 | `pid_water` | 0.05787 | 30 |
| 2 | `fixed_setpoint` | 0.06708 | 30 |
| 3 | `pid` | 0.07068 | 30 |
| 4 | `bang_bang` | 0.24150 | 30 |
| 5 | `transfer` | 1.10618 | 30 |

The best local score is `pid_water` at **0.05787**. The highest is `transfer` at **1.10618**. These results describe only this public training set.

## Reward-component diagnostics

The columns below are mean **weighted loss contribution per control step** across scenario episodes. They are reconstructed from the normalized components and weights in `reward_components.csv`; the three loss terms sum to the official score up to scorer display rounding. They are normalized reward terms, not physical kWh, dollars, or kg CO₂.

| Policy | Official score | Productivity loss | Energy penalty | Carbon penalty |
|---|---:|---:|---:|---:|
| `pid_water` | 0.05787 | 0.03535 | 0.01251 | 0.01001 |
| `fixed_setpoint` | 0.06708 | 0.03461 | 0.01816 | 0.01431 |
| `pid` | 0.07068 | 0.04460 | 0.01488 | 0.01121 |
| `bang_bang` | 0.24150 | 0.12424 | 0.06526 | 0.05200 |
| `transfer` | 1.10618 | 1.10613 | 0.00001 | 0.00004 |

## Building and weather diagnostics

These group means are diagnostic only; they do not replace the equal-weight score over all 30 scenario pairs.

![Score by weather station](baseline-reference-30x8640-v1-p2.3/score_by_weather_station.png)

Figure 1. Mean scenario-score contribution grouped by weather-station prefix; the OAT column is the mean across the station's selected hourly windows. Each bar summarizes six manifest pairs. The four shipped reference methods use the upper axis; the highest-scoring method (`transfer`) is on a separate lower axis so differences among the reference methods remain legible. Grouping is descriptive and the weather windows vary within a station.

Weather groups, ordered by their measured mean OAT; score columns follow the policy order `bang_bang, fixed_setpoint, pid, pid_water, transfer`:

| Weather station | Mean window OAT (°C) | Scores in policy order |
|---|---:|---|
| fairbanks | -0.40 | 0.21139 / 0.07719 / 0.07645 / 0.10112 / 1.39866 |
| denver | 13.64 | 0.21501 / 0.07206 / 0.05322 / 0.03756 / 0.21993 |
| atlanta | 17.83 | 0.24684 / 0.03116 / 0.05062 / 0.03027 / 0.73202 |
| phoenix | 26.61 | 0.25451 / 0.12390 / 0.09571 / 0.07557 / 1.81034 |
| singapore | 27.87 | 0.27973 / 0.03109 / 0.07740 / 0.04483 / 1.36997 |

![Score by building](baseline-reference-30x8640-v1-p2.3/score_by_building.png)

Figure 2. Mean scenario-score contribution by building; each bar summarizes its five manifest weather pairings. The highest-scoring method is on a separate lower axis. This is a diagnostic grouping, not the primary metric.

### Worst scenario per policy

| Policy | Scenario | Score contribution | Window mean OAT (°C) |
|---|---|---:|---:|
| `pid_water` | `building_train_1/fairbanks_1` | 0.30178 | -21.41 |
| `fixed_setpoint` | `building_train_2/phoenix_6` | 0.21260 | 33.15 |
| `pid` | `building_train_5/singapore_4` | 0.18761 | 28.73 |
| `bang_bang` | `building_train_8/phoenix_4` | 0.32777 | 34.37 |
| `transfer` | `building_train_1/fairbanks_1` | 5.07162 | -21.41 |

### Highest-scoring station group per policy

- `bang_bang`: station `singapore`, mean window OAT 27.87 °C, station-group score 0.27973 (6 building/scenario pairs).
- `fixed_setpoint`: station `phoenix`, mean window OAT 26.61 °C, station-group score 0.12390 (6 building/scenario pairs).
- `pid`: station `phoenix`, mean window OAT 26.61 °C, station-group score 0.09571 (6 building/scenario pairs).
- `pid_water`: station `fairbanks`, mean window OAT -0.40 °C, station-group score 0.10112 (6 building/scenario pairs).
- `transfer`: station `phoenix`, mean window OAT 26.61 °C, station-group score 1.81034 (6 building/scenario pairs).

The observed station and scenario patterns identify where follow-up inspection is useful; they do not establish that outdoor temperature alone caused the failure. Building, occupancy schedule, weather-strip trajectory, and policy behavior vary together. P2.3 does not tune or modify any controller.

### `transfer` zero-action failure evidence

The starter-kit `transfer` example returns all-zero action vectors (`starter-kit/smart_buildings/baselines/transfer_policy.py`). In the worst `transfer` episodes within the coldest and highest-OAT station groups, the full-horizon AHU logs show:

| Scenario | Station | Window mean OAT (°C) | Mean zone temperature (K) | AHU active-command steps | Nonzero-airflow steps | Score |
|---|---|---:|---:|---:|---:|---:|
| `building_train_1/fairbanks_1` | fairbanks | -21.41 | 266.38 | 0/8640 | 0/8640 | 5.07162 |
| `building_train_2/phoenix_6` | phoenix | 33.15 | 322.86 | 0/8640 | 0/8640 | 5.04616 |

Across the 30 episodes, productivity regret accounts for 100.00% of `transfer`'s reward-loss decomposition; weighted energy and carbon penalties make up the small remainder. This matches the observed zero-action example leaving zones far outside comfortable temperatures. These checks identify the placeholder policy's failure mode; they do not indicate a tuned controller's behavior.

## Data checks and limitations

- Official scorer succeeded for all five policies and reported 30/30 scenarios each.
- Each episode's component CSV has exactly 8640 rows; its reward sum and three normalized-component sums match the evaluator's `summary.json` within floating-point tolerance.
- The policy-level reward formula reconstructed from components and weights matches the saved `agent_reward` values.
- Weather-window OAT statistics were read from each manifest weather preset's source CSV over its configured 30-day window (720 hourly observations); the simulator control step is five minutes and weather is interpolated by the starter kit.
- Only the 30 public training pairs are scored. Group means use small, non-independent subsets and support diagnosis only; they cannot establish generalization or hidden-test rank.
- No simulator, baseline/controller, frozen manifest, or official scoring code was modified. No benchmark or model training was run for this analysis.

## Reproduction

From the workspace root:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/analyze_reference.py
```

The script writes the score and diagnostic CSVs, scorer stdout, plots, and this report under `reports/baselines/baseline-reference-30x8640-v1-p2.3/`.
