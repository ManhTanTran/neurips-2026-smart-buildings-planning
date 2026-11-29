# P4.4 — Controller Ablations

All values below use the same two public training pairs and 8,640 steps per episode. The subset contains one small/cold and one large/hot case. Scores are `abs(total_reward) / 8640`; lower is better. These results are diagnostic only and do not replace the 30-scenario P4.5 metric.

Scenarios: `building_train_8/fairbanks_8`, `building_train_2/phoenix_6`.

| Variant | Mean score (2 cases) | Δ vs default | Config change |
|---|---:|---:|---|
| `default (pilot)` | 0.08593 | +0.00000 | `none` |
| `aggregation-max` | 0.09846 | +0.01254 | `{"aggregation": "max"}` |
| `aggregation-p90` | 0.09761 | +0.01168 | `{"aggregation": "p90"}` |
| `binary-reheat` | 0.07029 | -0.01564 | `{"reheat_mode": "binary"}` |
| `no-hysteresis` | 0.09323 | +0.00730 | `{"hysteresis_enabled": false}` |
| `predictive-on` | 0.32032 | +0.23440 | `{"predictive_enabled": true}` |

## Measured P2 references on the same two pairs

| Baseline | Mean score (2 cases) |
|---|---:|
| `pid` | 0.08790 |
| `pid_water` | 0.08970 |
| `fixed_setpoint` | 0.14523 |
| `bang_bang` | 0.24665 |

## Interpretation limits

- Each ablation changes one config field relative to the default controller; exact configs and per-scenario rewards are in the CSV and per-run manifests.
- The two-case subset is too small to select a winning controller. No parameter was selected from these diagnostic results.
- Predictive control remains disabled in the P4.5 default. The predictive-on run is an explicitly causal trend/comfort-soon diagnostic; any decision to retain it requires grouped validation in P5.
- Smoke-test results are not included in this table.
