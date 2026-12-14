# R3 — Kết quả benchmark

**Kết luận** — Giữ incumbent.

Điểm thấp hơn là tốt hơn. D2 sàng lọc và D3/D4 quyết định có thay incumbent hay không.

| Ứng viên | Mean D2 | Mean incumbent D2 | D3 | D4 |
|---|---:|---:|---|---|
| `zone_p_only` | 0.05204 | 0.05202 | – | – |
| `zone_pi_antiwindup` | 0.04121 | 0.05202 | STOP | PASS |
| `mixed_demand_coord` | 0.05182 | 0.05202 | – | – |
| `adaptive_damper` | 0.05180 | 0.05202 | – | – |
| `hybrid_agg_max` | 0.04975 | 0.05202 | – | – |
| `hybrid_agg_p90` | 0.05035 | 0.05202 | – | – |
| `hybrid_agg_top_quartile` | 0.05030 | 0.05202 | – | – |
| `hybrid_agg_mean_p90_blend` | 0.05078 | 0.05202 | – | – |

Dừng trước D2 `hybrid_agg_capacity_weighted`.

Các gate, điểm từng cặp, bootstrap và hash nguồn nằm trong [quyết định](decision.json).
