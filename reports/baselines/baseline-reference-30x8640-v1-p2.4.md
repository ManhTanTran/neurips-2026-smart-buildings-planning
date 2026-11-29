# P2.4 — Reconcile measured outputs with shipped baseline returns

## Provenance and method

- Run: `baseline-reference-30x8640-v1`; manifest SHA-256 `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`.
- Starter-kit commit: `1fb75606d12e016463fbc63de704967c5b2bf9d5`; validation passed before comparison.
- Shipped reference: `starter-kit/baseline_returns.json`, SHA-256 `2c5b597bc4844850ccdec2a312117d85a434dc16581f694f440e3418e65fb8ca`.
- Scorer: `starter-kit/score_leaderboard.py`, SHA-256 `2a0a0f03d5e39de44c8bc644f9bed29357c1b7a11c804bb45a0188a0010404fb`.
- Scorer invocation: one call per reference policy with `--expect 30` and the default shipped reference file (`default shipped baseline_returns.json`).
- Compared the four policies named by the frozen manifest on exactly the 30 manifest scenario keys, at 8640 steps per episode. `transfer` is an additional comparator and is absent from `baseline_returns.json`, so it is not part of this reconciliation.

For each scenario-policy pair, `return_difference = measured_total_reward - shipped_total_reward`. The table's score difference is the measured equal-weight mean absolute per-step score minus the same score computed from the shipped reference returns. Negative means the measured run is lower/better; positive means higher/worse. Both scores use the frozen starter-kit formula, and the shipped values are comparator outputs, not a separate scoring term.

## Reconciliation results

0/120 return pairs match exactly. Differences are quantified below; their magnitude must be considered against the recorded runtime/source provenance. The measured score is higher (worse) than its shipped-reference score for all four methods.

| Policy | Scenarios | Shipped score | Measured score | Score difference | Exact return matches | Mean absolute return difference | Maximum absolute return difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| `bang_bang` | 30 | 0.22520 | 0.24150 | +0.01629 | 0/30 | 144.83612031 | 569.97132869 |
| `fixed_setpoint` | 30 | 0.06592 | 0.06708 | +0.00116 | 0/30 | 51.58933314 | 402.68377170 |
| `pid` | 30 | 0.06736 | 0.07068 | +0.00332 | 0/30 | 41.60732742 | 223.13856280 |
| `pid_water` | 30 | 0.05414 | 0.05787 | +0.00373 | 0/30 | 60.90328379 | 778.50923341 |

Largest per-scenario return difference for each policy:

| Policy | Scenario | Shipped return | Measured return | Difference |
|---|---|---:|---:|---:|
| `bang_bang` | `building_train_1/denver_7` | -667.02591472 | -1236.99724340 | -569.97132869 |
| `fixed_setpoint` | `building_train_2/phoenix_6` | -1434.16093291 | -1836.84470462 | -402.68377170 |
| `pid` | `building_train_8/atlanta_1` | -546.01964013 | -769.15820292 | -223.13856280 |
| `pid_water` | `building_train_1/fairbanks_1` | -1828.90355753 | -2607.41279094 | -778.50923341 |

The full 120-row scenario-policy comparison is in `baseline_returns_comparison.csv`; the reproducible official scorer stdout is in `official_scorer_output.txt`.

## Investigation of the differences

Git history shows `baseline_returns.json` has this file history:

- `3bb6c32 2026-10-13 Smart Buildings 2026 starter kit`

No later update to the shipped return file appears in its path history. The current pinned starter-kit is newer and includes the following simulator changes after that reference file was introduced:

- `9567419 2026-10-17 Fix simulation tracker querying occupancy with VAV IDs` — occupancy tracker stopped querying with VAV IDs; the old path consumed random draws and changed trajectories.
- `1a2ec6b 2026-11-16 Energy-balanced hot-water tank (#2)` — boiler/hot-water system added an energy-balanced tank model.
- `1fb7560 2026-11-16 Mix return air by airflow, not floor area (#3)` — return-air mixing changed from area-weighted to airflow-weighted.

The occupancy-tracker change explicitly documents that querying occupancy with VAV IDs created fictitious populations and consumed random draws, changing subsequent simulator trajectories. The later hot-water energy-balance and airflow-weighted return-air changes also alter plant state and costs. These source-history differences are the strongest explanation for the consistent return/score drift; P2.4 does not replay the old commit, so it does not apportion each score delta to an individual change. The current 150-episode run was independently validated against the frozen, newer source hashes, and the P2.3 scorer reproduces its measured scores from the result tree.

## Validation and limitations

- All four scorer calls returned successfully and scored 30/30 scenarios each.
- The measured scenario keys exactly match the frozen manifest and shipped reference keys; each measured summary has the frozen 8,640-step horizon.
- The shipped return file is historical and not regenerated after the listed simulator changes; exact equality is not an acceptance criterion for the current pinned source. Do not replace it or change the frozen manifest as part of P2.4.
- Frozen manifest, starter-kit source hashes, P2.2 result tree, and P2.3 score table were not modified by reconciliation.
- The comparison covers public training scenarios only. It does not estimate hidden-test performance or prove generalization.
- P2.4 compares return artifacts and their derived local scores; it does not change scorer methodology, edit the baseline returns, rerun the simulator, or tune a policy.

## Reproduction

From the workspace root:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/reconcile_reference_returns.py
```
