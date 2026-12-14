# R2.3 — Kết quả benchmark D0

Đủ 30 cặp, 8.640 bước mỗi ca. Điểm thấp hơn là tốt hơn.

| Controller | Mean | Median | P90 | Worst | Comfort regret/bước | Cost/bước | Carbon/bước |
|---|---:|---:|---:|---:|---:|---:|---:|
| `hybrid_p5_selected` | 0.04311 | 0.03392 | 0.06849 | 0.26866 | -0.03892 | 0.05478 | 0.04400 |
| `pid_water` | 0.05787 | 0.03542 | 0.11293 | 0.30178 | -0.05891 | 0.06257 | 0.05006 |
| `reference_zone_pi` | 0.05815 | 0.03678 | 0.11082 | 0.30295 | -0.05885 | 0.06355 | 0.05065 |

P5 và PID Water dùng điểm lịch sử trên cùng các cặp public. D3 mới dùng để khóa controller nền.

[Bảng điểm từng cặp, bootstrap, thời gian, nguồn và checksum](public_comparison.json)

PI theo zone thắng PID Water ở 22/30 ca, nhưng điểm trung bình cao hơn 0.00028. Khoảng bootstrap 95% của chênh lệch theo cụm tòa nhà là [−0.00079, 0.00116], qua 0. So với P5, PI thắng 8/30 ca và có mean cao hơn 34,89%. Khoảng bootstrap cho chênh lệch PI trừ P5 là [0.01005, 0.02060]. Kết quả này áp dụng cho các cặp public D0. R2.5–R2.6 vẫn chấm và chọn controller nền trên 12 cặp D3 độc lập.
