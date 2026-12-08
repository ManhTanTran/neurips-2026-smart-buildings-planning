# Phase 7 — Generalization and MPC decision

**Decision state:** complete. Phase 6 gate **FAIL**; stop MPC and retain the locked P5 hybrid controller for the submission notebook.

## Existing grouped-holdout evidence

M4 ran 54 full episodes (18 grouped holdout pairs × 3 controllers, 8,640 steps each). The P4 gate passed against `pid_water` in both held-out cohorts. The locked P5 selection was also scored on the exact same scenarios and improved the group mean further.

| Holdout cohort | P5 selected | `pid_water` | P5 mean improvement |
|---|---:|---:|---:|
| Generated building groups (6 pairs) | 0.053265 | 0.069862 | 23.75% |
| Unseen Minneapolis weather strips (12 pairs) | 0.048442 | 0.063295 | 23.47% |

Lower scores are better. The metric is `mean(abs(total_reward / 8640))` with equal scenario weights. The building cohort uses generated buildings `building_0501`, `_0502`, `_0504` with Fairbanks and Phoenix weather. The weather cohort uses `minneapolis_2` and `_3` on six training building IDs.

## Scenario tails and transfer limits

- P5 does not win every generated-building scenario. It loses to `pid_water` on all three Phoenix pairs in M4; on the corresponding Fairbanks pairs, it scores lower. These cases remain a meaningful weather-specific weakness despite the lower cohort average.
- The worst P5 M4 holdout score is `0.09896` on `building_train_7/minneapolis_2`; `pid_water` scores `0.11315` on the same pair.
- The one generated transfer proxy `building_0500/minneapolis_1` scored `0.15956` after the P5 config was locked. There is no matched P4/PID run for that scenario, so it cannot establish improvement.
- P5 public-set score is `0.04311` over 30 scenarios, but the selection used those public scenarios. The M4 groups are the relevant evidence for transfer; neither set reveals hidden competition performance.

## Variable topology and action safety

The notebook adapter has been exercised with the official local simulator on eight scenarios spanning six building groups, 30–85 zones, 3–9 AHUs, and cold/hot weather. The corresponding action shapes ranged from 71–199 continuous entries and 4–10 discrete entries. Every tested action passed dynamic-shape, finite-value, and action-bound checks. The full P5 scorer run also covers 30 public full-horizon episodes.

## Phase 6 held-out dynamics gate

The frozen `dynamics-p6-v1` run collected 30 public scenario pairs (15 P5, 15 `pid_water`), totaling 259,200 five-minute transitions. Model fitting used grouped folds that held out `building_train_8` (5 scenarios) and Singapore weather (6 scenarios). The table reports equal-scenario-weight MAE in Kelvin.

| Holdout fold | One-step persistence | One-step Ridge | One-step HGB | 6-step persistence | 6-step Ridge | 6-step HGB | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| Leave building out | 0.48861 | 0.42191 | **0.25504** | **0.71360** | 1.47713 | 0.79528 | **FAIL** |
| Leave weather station out | 0.52026 | 0.35527 | **0.17434** | **0.47802** | 1.21790 | 0.48414 | **FAIL** |

HGB beats both baselines on one-step prediction in both folds. It misses the required six-step gate: it is worse than persistence by 0.08168 K on the building holdout and 0.00612 K on the weather holdout. Because the predeclared gate requires HGB to beat both persistence and Ridge at both horizons on both folds, the result is a fail.

The rollout diagnostic replays the simulator's future actions, weather, schedules, and non-zone observations while recursively predicting only zone temperatures. It is not a closed-loop policy rollout, so it cannot establish an MPC score. The failed gate means there is no basis to spend the remaining phase budget on an MPC prototype; no MPC, GNN, or residual-RL policy was added. Phase 7 closes with a STOP decision and the P5 policy remains selected.

Detailed coverage, per-climate/per-zone results, additional horizons, and hashes are in `reports/model/dynamics_validation.md` and `experiments/model/dynamics-p6-v1/validation_metrics.json`.

## Observed Kaggle submission result

The user-provided Kaggle submissions screenshot shows `Machine learning - Version 2` as **Succeeded** with score **0.05893**. The supplied notebook's embedded policy source hashes match the locked P5 source exactly. Numerically, 0.05893 is 36.7% above P5's local training score of 0.04311, but the two scores come from different evaluation scenarios and are not an apples-to-apples estimate of the same episodes. The Kaggle result is consistent with a transfer gap; current evidence cannot isolate the specific hidden scenarios or climate that caused it.

The local `pid_water` score of 0.05787 is also measured on the 30 public training pairs. There is no matched Kaggle `pid_water` submission in the evidence, so this figure cannot be used to claim that the Kaggle P5 submission beat or lost to PID on the competition evaluation. The screenshot/file provenance and caveats are recorded in `reports/submission/kaggle_result.json`.

## Evidence

- M4 full grouped-holdout scores and per-scenario tails: `reports/controllers/hybrid-m4-grouped-holdout-v1.md`.
- P5 selection and generated transfer proxy: `reports/tuning/hybrid-p5-v1.md`.
- P6 collection ledger, model metrics, and the frozen STOP decision: `reports/model/dynamics_validation.md`.
- Notebook interface checks: `reports/submission/notebook_validation.json`.
