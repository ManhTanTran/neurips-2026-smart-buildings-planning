# R3 — Kết quả kiểm định D4

Đã xác minh 54/54 lượt. Có 18/18 ca đủ điểm của tất cả controller. Mỗi lượt chạy đủ 8.640 bước.

| Ca | `incumbent` | `zone_pi_antiwindup` | `zone_p_only` |
|---|---:|---:|---:|
| building_0630/fairbanks_6 | 0.04712 | 0.03267 | 0.04712 |
| building_0630/minneapolis_6 | 0.06600 | 0.04993 | 0.06600 |
| building_0630/singapore_2 | 0.08495 | 0.06734 | 0.08495 |
| building_0631/fairbanks_6 | 0.03052 | 0.02513 | 0.03051 |
| building_0631/minneapolis_6 | 0.03890 | 0.03565 | 0.03890 |
| building_0631/singapore_2 | 0.04776 | 0.04512 | 0.04776 |
| building_0632/fairbanks_6 | 0.02233 | 0.01942 | 0.02233 |
| building_0632/minneapolis_6 | 0.03072 | 0.02963 | 0.03072 |
| building_0632/singapore_2 | 0.04633 | 0.04485 | 0.04633 |
| building_0633/fairbanks_6 | 0.02716 | 0.01679 | 0.02714 |
| building_0633/minneapolis_6 | 0.04287 | 0.02683 | 0.04287 |
| building_0633/singapore_2 | 0.06124 | 0.04390 | 0.06124 |
| building_0740/fairbanks_6 | 0.04107 | 0.03069 | 0.04106 |
| building_0740/minneapolis_6 | 0.06690 | 0.05171 | 0.06690 |
| building_0740/singapore_2 | 0.09675 | 0.07886 | 0.09675 |
| building_0635/fairbanks_6 | 0.03484 | 0.02221 | 0.03483 |
| building_0635/minneapolis_6 | 0.05005 | 0.03437 | 0.05005 |
| building_0635/singapore_2 | 0.06693 | 0.05110 | 0.06693 |

Điểm càng thấp càng tốt. D4 dùng đủ 18 ca để đối chiếu PI với Hybrid P5 và với P theo zone.

### So sánh trên các ca đủ ba controller

| Nhóm ca | Số ca | Hybrid P5 ↓ | P theo zone ↓ | PI có anti-windup ↓ | PI so với P5 |
|---|---:|---:|---:|---:|---:|
| Tất cả ca đã đủ kết quả | 18 | 0.05013 | 0.05013 | 0.03923 | -21.74% |
| fairbanks_6 | 6 | 0.03384 | 0.03383 | 0.02449 | -27.64% |
| minneapolis_6 | 6 | 0.04924 | 0.04924 | 0.03802 | -22.79% |
| singapore_2 | 6 | 0.06732 | 0.06732 | 0.05519 | -18.02% |

Chênh lệch âm nghĩa là PI giảm điểm. Gate dùng đủ 18 ca D4.

### Quyết định

| Đối chứng của PI | Điểm trung bình, cần giảm ≥5% | P90, cho phép tăng ≤5% | Ca xấu nhất, cho phép tăng ≤10% | Gate D4 |
|---|---:|---:|---:|---|
| Hybrid P5 | −21,74% | −22,03% | −18,49% | PASS |
| P theo zone | −21,74% | −22,03% | −18,49% | PASS |

So với Hybrid P5, phần điểm mất do tiện nghi giảm từ 0,03310 xuống 0,02283. Chi phí năng lượng và carbon cũng giảm nhẹ. Số lần đảo chiều nhanh tăng từ 39,85 lên 64,51 trên mỗi 1.000 bước-AHU.

R3 giữ Hybrid P5 vì PI trượt P90 ở D3. [Chẩn đoán và số liệu D4](d4_diagnostics.json) · [Kết quả D3](d3_gate.md) · [Quyết định R3](../r3/decision.json)

### Thời gian chạy đã ghi nhận

Tổng thời gian của 54 lượt đã xác minh là 42.46 giờ khi cộng riêng từng lượt. Trung vị 47.1 phút/lượt, dao động từ 22.5 đến 77.1 phút. Runner chính dùng hai worker. [Theo dõi số lượt song song](d4_parallelism.md)
