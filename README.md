# NeurIPS 2026 Smart Buildings — HVAC policy research

This repository tracks the research code, reproducibility metadata, reports, and implementation plan for a controller for the NeurIPS 2026 Smart Buildings competition. The official simulator is kept as a separate checkout and is not modified or vendored here.

<!-- hvac-versions:start -->
## Các phiên bản HVAC từ HBD

Bản tốt nhất hiện tại · `v0` đạt **0.00953** trên Kaggle. [Lịch sử phiên bản](docs/VERSIONS.md)
<!-- hvac-versions:end -->

## Current status

- **Phase 1 — Data inventory and EDA:** complete. Inventory, runtime interface, weather/building analysis, and figures are in `reports/eda/`.
- **Phase 2 — Baseline evaluation:** complete. The official reference run and its score/component diagnostics are summarized under `reports/baselines/`.
- **Phase 3 — Feature engineering:** complete. Observation access, per-zone features, AHU aggregation, temporal features, and variable-size topology tests are in the starter-kit overlay.
- **Phase 4 — Hybrid HVAC controller:** P4.1–P4.5 deliverables and the full public 30-scenario evaluation are complete. The hybrid score is **0.04653**, compared with **0.05787** for the best reference, `pid_water` (lower is better). Grouped holdout/generalization acceptance is still open; the public training score is not holdout evidence.
- **Next planned task:** P5.1 — separate tunable parameters and freeze grouped validation folds before optimization. See `docs/implementation_plan.md`.

## What is in the repository

- `docs/` — repository audit, experiment strategy, and phase-by-phase implementation plan/checklist.
- `research/eda/` — reproducible data inventory, runtime interface inspection, and EDA plotting tools.
- `research/baselines/` — baseline run, validation, reconciliation, and hybrid evaluator wrapper.
- `research/controllers/` — frozen-manifest preparation, resumable full-horizon runner, ablation/report tools, and the project-owned starter-kit overlay.
- `research/controllers/starter-kit-overlay/` — P3 feature code and P4 hybrid policy/tests that can be copied into a compatible official starter-kit checkout.
- `tests/` — EDA tests. The P3/P4 policy tests live beside their overlay source.
- `reports/` — compact EDA, baseline, ablation, and full-hybrid summaries and per-scenario tables.
- `experiments/` — only compact run manifests, scorer outputs, status, and validation metadata are tracked. Raw trajectories and plots remain local because they are large.
- `.agents/skills/` — project-local Matt Pocock engineering skills.

## Setup

Use Python 3.12.13 and the dependency lock instructions recorded in the run manifest. Clone the official starter kit at the audited revision, then install the project-owned overlay:

```powershell
git clone https://github.com/smart-buildings-2026/starter-kit.git starter-kit
git -C starter-kit checkout -b codex/local-dev 1fb75606d12e016463fbc63de704967c5b2bf9d5
powershell -ExecutionPolicy Bypass -File research/controllers/prepare_starter_kit_overlay.ps1
```

The overlay script verifies the starter-kit commit. It copies only the project policy/helper/test files when the destination is absent, leaves byte-identical files in place, and stops if a destination already contains different content. It does not replace simulator files.

## Tests and reproducing results

Run policy tests from `starter-kit/` after applying the overlay:

```powershell
python -m pytest smart_buildings/baselines/hybrid_policy_test.py smart_buildings/baselines/policy_features_test.py -q
```

Run project tests and regenerate the report from saved artifacts at the workspace root:

```powershell
python -m pytest tests research/controllers/test_analyze_hybrid_full_run.py -q
python research/controllers/analyze_hybrid_full_run.py
```

To resume/reproduce the official P4.5 run (30 pairs × 8,640 steps; one worker is recommended for memory use), use the Python 3.12 environment from the manifest:

```powershell
python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1
```

The runner skips validated episodes, validates the full manifest, and invokes the official scorer only after all 30 episodes pass. It writes raw results locally under `experiments/controllers/hybrid-p4-v1/`; those large trajectories are excluded from Git. The committed report and scenario CSV preserve the aggregate result.

## Competition and validation limits

The score above uses the official equal-weight metric over the 30 public training scenario pairs. It does not establish performance on hidden evaluation, generated buildings, or held-out weather/building groups. See `reports/controllers/hybrid-p4-v1.md` and `docs/experiment_strategy.md` for grouped-validation requirements and known weak cases.
