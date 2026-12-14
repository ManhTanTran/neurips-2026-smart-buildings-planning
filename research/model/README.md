# Phase 6 — HVAC dynamics

This workstream records simulator transitions, fits pooled zone-temperature models, and evaluates them with grouped building/weather holdouts. Console messages and output reports support Vietnamese.

## Reproduce

Use the pinned Python 3.12 environment and the audited `starter-kit` checkout. From the project root:

```powershell
python research/model/run_transition_collection.py --workers 2 --steps 8640
python research/model/train_dynamics.py
python research/model/report_dynamics.py
```

The collection runner resumes verified episodes and freezes the 30-pair scenario/policy manifest. Raw `.npz` transition arrays and fitted models are large local artifacts and are ignored by Git; checksums, execution events, status, and validation metrics are retained.

The collection alternates 15 locked P5 hybrid episodes and 15 `pid_water` episodes. It records all 5-minute steps and validates action shapes, finite values, and bounds. Training deterministically downsamples only the fit rows; each validation fold holds out complete scenario groups. See `../../configs/dynamics-p6-v1.yaml` for the frozen features, model settings, horizons, splits, and P6 acceptance gate.

The policy should not consume learned dynamics unless the gate in `reports/model/dynamics_validation.md` passes. The rollout diagnostic replays observed future actions and exogenous context, so it is not a closed-loop policy evaluation.
