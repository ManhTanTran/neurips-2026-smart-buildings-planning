# R2.5 — Kết quả benchmark D3

Đủ 12 cặp, 8.640 bước mỗi ca. Điểm thấp hơn là tốt hơn.

| Controller | Mean | Median | P90 | Worst | Comfort regret/bước | Cost/bước | Carbon/bước |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hybrid_p5_selected` | 0.05251 | 0.05923 | 0.06254 | 0.06291 | -0.05309 | 0.06184 | 0.04146 |
| `pid_water` | 0.05780 | 0.04156 | 0.11139 | 0.11784 | -0.07112 | 0.04544 | 0.03021 |
| `reference_zone_pi` | 0.05676 | 0.03981 | 0.11090 | 0.11724 | -0.06928 | 0.04557 | 0.03039 |
| `zone_pi_offhours` | 0.05676 | 0.03980 | 0.11090 | 0.11724 | -0.06928 | 0.04556 | 0.03039 |

Controller qua quy trình chọn D3 là `hybrid_p5_selected`.

- `pid_water` — Trượt `mean`, `p90`, `worst`.
- `reference_zone_pi` — Trượt `mean`, `p90`, `worst`.
- `zone_pi_offhours` — Trượt `mean`, `p90`, `worst`.

[Bảng điểm từng cặp, bootstrap, thời gian, nguồn và checksum](d3_comparison.json)
