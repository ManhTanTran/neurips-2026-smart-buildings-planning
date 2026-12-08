# P2.2 reproducible baseline execution

This workflow runs only the five policies and 30 explicit building/weather
pairs frozen in `experiments/baselines/baseline-reference-30x8640-v1/manifest.json`.
It does not construct a building-by-weather cross product, run `all_off`, train
models, or invoke the scorer.

## Environment

From the workspace root in PowerShell:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv sync --project starter-kit --python 3.12.13 --frozen --no-install-project
```

The runner uses the same external uv environment and starts the official
`smart_buildings.evaluate` module from the frozen starter-kit checkout. It
checks the starter-kit commit, clean working tree, and manifest source hashes
before running. It does not modify files under `starter-kit/` or the frozen
manifest.

## Smoke and pilot outputs

Smoke results are kept separately at
`experiments/baselines/baseline-reference-30x8640-v1-smoke/`. The cold pair is
`building_train_1/fairbanks_1`, and the hot pair is
`building_train_1/phoenix_5`; both are selected from the manifest. The smoke
horizon is 288 steps and is not comparable to, or scored against, full runs.

Full-horizon pilot outputs use the sibling
`experiments/baselines/baseline-reference-30x8640-v1-pilot/` directory and are
also excluded from official results and scoring. They are run with
`research/baselines/run_pilot_monitor.py`; `process-resource-samples.csv` records
evaluator child-process CPU/RAM samples, and `pilot_execution.json` records
the validated episode runtimes and extrapolated resource estimate. The
`launcher_resource_samples.csv` file is a diagnostic of the Windows Python
launcher and is not the authoritative evaluator resource measurement.

## Full evaluation

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/run_reference.py --workers 3
```

`--workers` defaults to 2 and accepts 1–4. The P2.2 execution uses 3 workers,
based on the measured pilot memory headroom. Each worker evaluates one exact
scenario pair with the five frozen policies. A scenario pair is promoted into
the official result tree only after every policy has a valid 8,640-step
summary and matching `timeseries.csv`, `reward_components.csv`, and
`ahu_log.csv`. Failed or interrupted work stays under `_staging/`; it is not
counted as complete. Re-running the same command skips valid pairs and retries
incomplete ones. Prior incomplete official directories, if any, are preserved
under `execution/quarantine/` before a replacement is promoted.

For long Windows runs, `research/baselines/keep_machine_awake.ps1` can hold the
system-awake execution state while the runner lock exists. It does not change
the power plan and releases the request automatically when the runner exits.

The frozen manifest remains unchanged. Execution commands and per-pair status
are recorded under `execution/` (`events.jsonl`, `logs/`, and `status.json`).

## Validation

Validate the complete official run without scoring:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/validate_reference.py --write-json experiments/baselines/baseline-reference-30x8640-v1/execution/validation.json
```

The validator checks exact manifest pairs and policies, duplicates and
unexpected outputs, episode and CSV row counts, finite summary/reward values,
starter-kit HEAD/cleanliness, and frozen source hashes. It exits nonzero unless
all 150 episodes pass. Smoke or pilot subsets can be validated with repeated
`--scenario BUILDING/WEATHER` and `--policy POLICY` flags plus
`--expected-steps 288` or `8640`. Use repeated
`--episode BUILDING/WEATHER/POLICY` flags when the subset is not a full
scenario-policy cross product.

Scoring and baseline analysis belong to P2.3 and must be run separately after
full P2.2 validation passes.
