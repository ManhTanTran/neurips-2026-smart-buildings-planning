# Submission package and local validation

**Artifact:** `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb` (lưu tại máy)  
**Package state:** local validation passed; the user then submitted the corresponding P5 policy on Kaggle. The supplied submissions screenshot shows **Succeeded** with score **0.05893** for `Machine learning - Version 2`. Machine-readable summary: `reports/submission/final_results.json`.

## Policy selected

The notebook embeds the locked Phase 5 configuration `trial-01-reheat_mode-binary` and the exact `hybrid_policy.py` / `policy_features.py` source hashes recorded in the full P5 run manifest. Its official local score is **0.04311** on the equal-weight metric `mean(abs(total_reward / 8640))`, where lower is better. This is a 7.36% improvement over the P4 default score of 0.046534 on the same 30 public scenario pairs.

The selected finalist completed **30/30 full scenarios × 8,640 steps = 259,200 steps** under the official local evaluator/scorer. Sum of per-scenario evaluator wall times was **21,920.36 seconds (6.09 hours)**. This is a local profile, not a guarantee of Kaggle runtime on a different machine.

## Kaggle result supplied by the user

The Kaggle submission page screenshot shows `Machine learning - Version 2`, status **Succeeded**, score **0.05893**. The user supplied `machine-learning.ipynb`; its embedded `policy_features.py` and `hybrid_policy.py` SHA-256 values match the locked P5 policy source, and its config is `trial-01-reheat_mode-binary`. This confirms the submitted controller is the P5 hybrid policy despite the Kaggle notebook title.

The Kaggle score is **36.7% higher** than the local P5 training-set score of 0.04311 if compared numerically. These are different evaluation sets, so the difference is a train-to-evaluation gap, not a same-scenario regression measurement. P5 scored 0.05327 on M4's generated-building holdout and 0.04844 on its Minneapolis weather holdout, while known tails include all three generated Phoenix pairs where P5 loses to `pid_water`. These transfer results make a higher Kaggle score plausible, but the available evidence does not identify the specific hidden scenario(s) responsible.

For context, local `pid_water` scored 0.05787 on the same 30 public training pairs. There is no matched `pid_water` Kaggle submission in the project evidence; comparing that local number directly with Kaggle's 0.05893 would mix evaluation sets. The figure **0.02** is not the aggregate PID score in the saved reports; `ki=0.02` is the controller's integral-gain parameter, not a score.

## Phases 6 and 7 decision

The 30-episode P6 transition dataset is complete and has a locked manifest. HistGradientBoosting beats persistence and Ridge on one-step MAE in both grouped folds, but misses the required six-step free-rollout gate against persistence: **0.79528 K vs 0.71360 K** on leave-building-out and **0.48414 K vs 0.47802 K** on leave-weather-out. The six-step gate therefore fails, so P7 stops before MPC implementation and keeps the already validated P5 controller for this notebook. The rollout replays future observed actions/context and is not a closed-loop MPC score. Full details are in [`reports/model/dynamics_validation.md`](../model/dynamics_validation.md) and [`reports/generalization.md`](../generalization.md).

## Notebook validation

- All three code cells compile, and the validator executes the package extraction cell with local path substitution. It verifies the embedded source hashes against the notebook manifest.
- The adapter was instantiated against the official local simulator for **8 scenarios**: six building groups and both Fairbanks/Phoenix weather cases. Continuous action lengths ranged from 71 to 199; discrete lengths ranged from 4 to 10. Every returned action passed shape, finite-value, and bound checks.
- The full official P5 evaluation separately exercised the same controller source across 30 complete public scenarios, including action validation at every step.
- The [competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview) lists a nine-hour notebook limit. Local aggregate episode time is below that limit; Kaggle hardware and hidden evaluation duration can differ.
- The [competition Data tab](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/data) and public [TransferPolicy Notebook](https://www.kaggle.com/code/ayushrai1114/transferpolicy-notebook) specify a policy notebook implementing `Policy(building_meta_data, action_spec)` and `get_action(obs)`. The artifact returns continuous/discrete arrays through that interface; it does not create a prediction CSV.

## Validation artifacts

- `reports/submission/interface.md` — competition contract and packaging choices.
- `reports/submission/notebook_validation.json` — code-cell and 8-scenario action validation.
- `reports/submission/final_results.json` — consolidated P5/M4/P6/P7/P8 metrics, hashes, decisions, and limits.
- `kaggle_submission/policy_source_manifest.json` — embedded source hashes, locked config, score, and notebook SHA-256.
- `reports/tuning/hybrid-p5-v1.md` — full Phase 5 selection and scorer provenance.

The Kaggle inference-server package and hidden scenarios are available only in the competition notebook environment. Local validation uses a small `Policy` base-class stub and the official local simulator. The user-provided screenshot records a successful Kaggle run, but no Kaggle API response, per-scenario hidden-evaluation outputs, or matched PID submission was available for this report. The source/hash reconciliation and score evidence are summarized in `reports/submission/kaggle_result.json`.
