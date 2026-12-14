# R3 — Tiến độ kiểm định D3

Đã xác minh 90/90 lượt. Có 30/30 ca đủ điểm của tất cả controller. Mỗi lượt chạy đủ 8.640 bước.

| Ca | `incumbent` | `zone_pi_antiwindup` | `zone_p_only` |
|---|---:|---:|---:|
| building_0610/denver_1 | 0.06212 | 0.06864 | 0.07060 |
| building_0610/phoenix_7 | 0.06291 | 0.04844 | 0.06291 |
| building_0610/minneapolis_5 | 0.06203 | 0.04777 | 0.06203 |
| building_0611/denver_1 | 0.05825 | 0.06472 | 0.06476 |
| building_0611/phoenix_7 | 0.03365 | 0.03229 | 0.03364 |
| building_0611/minneapolis_5 | 0.03346 | 0.03225 | 0.03345 |
| building_0720/denver_1 | 0.06259 | 0.07107 | 0.07154 |
| building_0720/phoenix_7 | 0.03853 | 0.02721 | 0.03854 |
| building_0720/minneapolis_5 | 0.03849 | 0.02777 | 0.03848 |
| building_0613/denver_1 | 0.05734 | 0.05920 | 0.06231 |
| building_0613/phoenix_7 | 0.06056 | 0.04520 | 0.06056 |
| building_0613/minneapolis_5 | 0.06020 | 0.04462 | 0.06020 |
| building_0721/denver_1 | 0.02334 | 0.02324 | 0.02464 |
| building_0721/phoenix_7 | 0.03827 | 0.03632 | 0.03827 |
| building_0721/minneapolis_5 | 0.03818 | 0.03616 | 0.03818 |
| building_0615/denver_1 | 0.05773 | 0.05974 | 0.06232 |
| building_0615/phoenix_7 | 0.05501 | 0.03956 | 0.05501 |
| building_0615/minneapolis_5 | 0.05465 | 0.03937 | 0.05465 |
| building_0616/denver_1 | 0.07567 | 0.08395 | 0.08450 |
| building_0616/phoenix_7 | 0.04615 | 0.03191 | 0.04615 |
| building_0616/minneapolis_5 | 0.04583 | 0.03130 | 0.04582 |
| building_0617/denver_1 | 0.03886 | 0.03926 | 0.04258 |
| building_0617/phoenix_7 | 0.04695 | 0.03127 | 0.04695 |
| building_0617/minneapolis_5 | 0.04690 | 0.03123 | 0.04690 |
| building_0722/denver_1 | 0.10430 | 0.11433 | 0.11577 |
| building_0722/phoenix_7 | 0.05780 | 0.04499 | 0.05781 |
| building_0722/minneapolis_5 | 0.05784 | 0.04456 | 0.05783 |
| building_0723/denver_1 | 0.04436 | 0.04777 | 0.04911 |
| building_0723/phoenix_7 | 0.03799 | 0.03279 | 0.03799 |
| building_0723/minneapolis_5 | 0.03796 | 0.03299 | 0.03795 |

Điểm càng thấp càng tốt. D3 dùng đủ 30 ca để đối chiếu PI với Hybrid P5 và với P theo zone. Quyết định cuối còn cần D4.

### So sánh trên các ca đủ ba controller

| Nhóm ca | Số ca | Hybrid P5 ↓ | P theo zone ↓ | PI có anti-windup ↓ | PI so với P5 |
|---|---:|---:|---:|---:|---:|
| Tất cả ca đã đủ kết quả | 30 | 0.05126 | 0.05338 | 0.04566 | -10.92% |
| denver_1 | 10 | 0.05846 | 0.06481 | 0.06319 | +8.10% |
| phoenix_7 | 10 | 0.04778 | 0.04778 | 0.03700 | -22.57% |
| minneapolis_5 | 10 | 0.04756 | 0.04755 | 0.03680 | -22.61% |

Chênh lệch âm nghĩa là PI giảm điểm. Gate dùng đủ 30 ca D3.

### Thời gian chạy đã ghi nhận

Tổng thời gian của 90 lượt đã xác minh là 59.33 giờ khi cộng riêng từng lượt. Trung vị 35.4 phút/lượt, dao động từ 19.6 đến 77.6 phút. Runner chạy song song tối đa hai lượt.
