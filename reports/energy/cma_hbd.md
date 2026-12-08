# CMA-ES — Xác nhận bộ tham số HBD

Tối ưu 15 tham số qua 4 thế hệ, mỗi thế hệ 10 ứng viên. Trên 5 tòa huấn luyện, cấu hình `g04-06` đổi điểm -1.812% so với `hbd-hotguard`.

Đã chấm 14 cặp 30 ngày, cùng seed 71004. Điểm ứng viên 0.00922580, đổi -1.594% so với `hbd-hotguard` và -1.506% so với ColdTank.

Ứng viên **đạt** điều kiện phát triển.

Đổi điểm thành phần trung bình mỗi bước. Tiện nghi -0.00018235, năng lượng +0.00001781, carbon +0.00001508.

| Khí hậu | Đổi điểm so với bản nền HBD |
| --- | ---: |
| Atlanta | -0.841% |
| Denver | -4.873% |
| Fairbanks | -0.540% |
| Minneapolis | -0.641% |
| Phoenix | -3.008% |
| Singapore | -0.643% |

| Cặp phát triển | Đổi điểm so với bản nền HBD |
| --- | ---: |
| `building_0700/atlanta_4` | -1.188% |
| `building_0700/minneapolis_4` | -1.181% |
| `building_0601/atlanta_4` | -0.645% |
| `building_0601/minneapolis_4` | +0.230% |
| `building_0701/atlanta_4` | -0.565% |
| `building_0701/minneapolis_4` | -0.887% |
| `building_0603/atlanta_4` | -0.709% |
| `building_0603/minneapolis_4` | -0.834% |
| `building_0610/phoenix_7` | -3.433% |
| `building_0611/phoenix_7` | -2.067% |
| `building_0610/denver_1` | -4.873% |
| `building_0630/fairbanks_6` | +0.202% |
| `building_0631/fairbanks_6` | -2.488% |
| `building_0630/singapore_2` | -0.643% |

## Notebook

Notebook dùng HBD có chốt áp suất Phoenix và bộ tham số `g04-06`. Lệnh khớp từng byte với policy Python qua 2.016 bước trên tòa 43 phòng. SHA-256 của notebook là `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b`. [Notebook cục bộ](../../kaggle_submission/energy-hbd-cma.ipynb)
