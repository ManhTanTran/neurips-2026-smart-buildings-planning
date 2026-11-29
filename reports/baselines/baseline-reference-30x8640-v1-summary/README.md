# Baseline run summary — baseline-reference-30x8640-v1

This folder contains a flat index of the raw per-episode evaluator summaries.
It does not copy the approximately 1.93 GB raw result tree.

## Files

- `episode_results.csv`: one row for each `150` official episode.
- `run_overview.json`: run identity, counts, validation state, and source manifest hash.

## Scope

- 30 frozen building/weather scenario pairs.
- 5 policies; `150` official episodes.
- 8640 control steps per episode; `1296000` steps total.
- Frozen manifest SHA-256: `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`.
- P2.2 validation: `passed=true`.

`episode_results.csv` copies raw fields from each `summary.json`. In particular,
`total_reward` is the evaluator's per-episode return. `tracker_step_seconds` is
`seconds_per_step × total_steps`; the evaluator times `tracker.step()` only,
excluding policy action calculation and output/chart writing.

This is an episode-level raw data index, not a leaderboard score or policy
ranking. No official scorer was run for P2.2. Per-policy rows in
`run_overview.json` report episode counts only.

## Source and regeneration

The detailed outputs remain under
`experiments/baselines/baseline-reference-30x8640-v1/building_<id>/<weather>/<policy>/`.
The frozen manifest and validation report are under that run's root and
`execution/validation.json` respectively.

Regenerate from the workspace root with:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-baseline-ref-v1-env'
uv run --project starter-kit --python 3.12.13 --frozen --no-sync python research/baselines/export_reference_summary.py
```

The script reads only existing JSON summaries and validation metadata. It does
not modify the run outputs, manifest, simulator, or controller.
