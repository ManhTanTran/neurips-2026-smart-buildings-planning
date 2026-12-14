# R3 — Tiến độ sàng lọc D2

Đã xác minh 72/72 lượt. Có 8/8 ca đủ điểm của tất cả controller. Mỗi lượt chạy đủ 8.640 bước.

| Ca | `incumbent` | `zone_p_only` | `zone_pi_antiwindup` | `mixed_demand_coord` | `adaptive_damper` | `hybrid_agg_max` | `hybrid_agg_p90` | `hybrid_agg_top_quartile` | `hybrid_agg_mean_p90_blend` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| building_0700/atlanta_4 | 0.07723 | 0.07723 | 0.06044 | 0.07723 | 0.07699 | 0.07701 | 0.07665 | 0.07677 | 0.07663 |
| building_0700/minneapolis_4 | 0.05621 | 0.05629 | 0.04172 | 0.05578 | 0.05608 | 0.05370 | 0.05421 | 0.05411 | 0.05444 |
| building_0601/atlanta_4 | 0.06781 | 0.06781 | 0.05085 | 0.06781 | 0.06754 | 0.06736 | 0.06745 | 0.06739 | 0.06742 |
| building_0601/minneapolis_4 | 0.05229 | 0.05231 | 0.03715 | 0.05189 | 0.05212 | 0.05015 | 0.05057 | 0.05055 | 0.05090 |
| building_0701/atlanta_4 | 0.04148 | 0.04148 | 0.04216 | 0.04148 | 0.04101 | 0.03806 | 0.03919 | 0.03917 | 0.04015 |
| building_0701/minneapolis_4 | 0.03208 | 0.03210 | 0.03117 | 0.03198 | 0.03187 | 0.02909 | 0.02996 | 0.02988 | 0.03072 |
| building_0603/atlanta_4 | 0.05039 | 0.05039 | 0.03987 | 0.05039 | 0.05016 | 0.04754 | 0.04847 | 0.04842 | 0.04908 |
| building_0603/minneapolis_4 | 0.03870 | 0.03873 | 0.02631 | 0.03798 | 0.03866 | 0.03510 | 0.03627 | 0.03609 | 0.03689 |

Điểm càng thấp càng tốt. Gate sàng lọc áp dụng khi đủ các lượt đã khóa cho từng ứng viên.

### Thời gian chạy đã ghi nhận

Tổng thời gian của 72 lượt đã xác minh là 44.59 giờ khi cộng riêng từng lượt. Trung vị 37.3 phút/lượt, dao động từ 21.1 đến 80.4 phút. Runner chạy song song tối đa hai lượt.
