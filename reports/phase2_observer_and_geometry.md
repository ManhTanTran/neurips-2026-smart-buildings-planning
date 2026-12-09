# Báo cáo Phase 2 — Đặc trưng Hình học & Chẩn đoán `ZoneObserver` Gốc

**Ngày lập:** 2026-12-07  
**Module & Script:** [geometry.py](file:///c:/neurips-2026-smart-buildings-planning/research/features/geometry.py), [test_geometry.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_geometry.py), [diagnose_observer.py](file:///c:/neurips-2026-smart-buildings-planning/research/diagnostics/diagnose_observer.py), [plot_phase2.py](file:///c:/neurips-2026-smart-buildings-planning/research/diagnostics/plot_phase2.py)  
**Dữ liệu thô:** [geometry_summary.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase2/geometry_summary.json), [observer_diagnosis.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase2/observer_diagnosis.json)

---

## 1. Module Trích xuất Đặc trưng Hình học & Topology (`geometry.py`)

Xây dựng `extract_building_geometry(building_meta_data, cv_size_m=0.2)` thuần `NumPy + SciPy` (không cần OpenCV, chạy `< 0.5 s` ngay cả trên tòa 85 phòng, không dùng bất kỳ building ID nào):

- **Nhận dạng phòng & fallback an toàn:** Ánh xạ chính xác các thành phần liên thông 4-hướng từ `zone_map` (sau khi pad biên tường tiếp xúc ngoài) sang thứ tự tự nhiên `VAV_1..VAV_nz`.
- **Phát hiện tường ngoài & tường ngăn liên phòng:** Tái tạo mở rộng tường ngoài `2 CV` (`is_ext_wall`), ưu tiên kiểm tra xuyên tường ngăn `1–3 CV` để lập **ma trận diện tích tiếp xúc liên phòng đối xứng `shared_wall_m (nz × nz)`** và ma trận trọng số hàng xóm chuẩn hóa `neighbor_weights`.
- **23 đặc trưng vật lý cấp zone (`FEATURE_NAMES`):** `area_m2`, `log_area_m2`, `ext_wall_length_m`, `ext_ratio_inv_m` (`ext_wall / area`), `int_wall_length_m`, `int_ratio_inv_m`, `total_perimeter_m`, `perimeter_to_area`, `ext_perimeter_frac`, `num_exposed_sides`, `is_interior`, `is_corner`, `neighbor_degree`, `bbox_w_m`, `bbox_h_m`, `aspect_ratio`, `rectangularity`, `ahu_zone_count`, `ahu_area_share`, `building_num_floors`, `building_ext_ratio`, `building_total_area_m2`, `log_building_area`.

### Kiểm chứng Unit Tests (`pytest tests/test_geometry.py -v`) — **8/8 PASS**
- Khớp diện tích từng phòng với `room_dict` của simulator sai số `< 1e-9 m²` (`used_fallback = False`) trên **6/6 tòa nhà huấn luyện**.
- Ma trận `shared_wall_m` đối xứng tuyệt đối, đường chéo `0`, tổng hàng `neighbor_weights = 1.0`.
- Test lưới tổng hợp `2×2` và test fallback khi `zone_map=None` đều pass hoàn toàn.

| Tòa nhà | `V` | Interior (0 mặt) | Perimeter (1 mặt) | Corner (2+ mặt) | `ext_ratio` TB / Max (m⁻¹) | Bậc lân cận TB | Tổng diện tích (m²) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `building_train_1` | 39 | 5 | 9 | 25 | 0.144 / 0.391 | 3.79 | 5,668.3 |
| `building_train_2` | 85 | 40 | 37 | 8 | 0.066 / 0.288 | 4.75 | 9,232.4 |
| `building_train_4` | 54 | 8 | 21 | 25 | 0.130 / 0.558 | 3.89 | 7,896.8 |
| `building_train_5` | 79 | 19 | 22 | 38 | 0.143 / 0.789 | 4.18 | 6,944.7 |
| `building_train_7` | 36 | 12 | 10 | 14 | 0.123 / 0.414 | 4.33 | 3,481.2 |
| `building_train_8` | 30 | 5 | 14 | 11 | 0.140 / 0.526 | 3.87 | 3,083.5 |

![Hồ sơ hình học và mức tiếp xúc tường ngoài trên 6 tòa nhà](file:///c:/neurips-2026-smart-buildings-planning/reports/phase2/figures/geometry_zones_profile.png)

---

## 2. Chẩn đoán `ZoneObserver` Gốc của HBD (7 Kịch bản × 1.440 bước, seed `72001`)

### 2.1. Sai số 1 bước, Cold-Start Ngày 1, Bước đổi Mode & Rollout mở (`h = 1, 3, 6, 12`)

| Kịch bản | 1-step MAE (K) | Day 1 MAE (K) | Days 2–5 MAE (K) | Mode-change MAE (K) | `h=3` (15p) MAE (K) | `h=6` (30p) MAE (K) | `h=12` (60p) MAE / RMSE (K) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `building_train_8/atlanta_1` | 0.00687 | **0.01032** | 0.00601 | 0.02872 | 0.02153 | 0.04475 | 0.08916 / 0.21336 |
| `building_train_8/denver_6` | 0.00844 | 0.00756 | 0.00866 | 0.04020 | 0.02762 | 0.05811 | 0.12144 / 0.17240 |
| `building_train_8/fairbanks_8` | **0.01478** | 0.01102 | 0.01571 | **0.09220** | 0.04378 | 0.09294 | **0.18970 / 0.39457** |
| `building_train_8/phoenix_4` | 0.01205 | 0.01261 | 0.01191 | 0.05051 | 0.04105 | 0.08484 | **0.16875 / 0.25520** |
| `building_train_8/singapore_7` | 0.00605 | 0.00670 | 0.00588 | 0.02510 | 0.02089 | 0.04172 | 0.08011 / 0.14690 |
| `building_train_1/fairbanks_1` | **0.01351** | 0.00693 | 0.01515 | **0.14307** | 0.04634 | 0.08794 | **0.17572 / 0.44323** |
| `building_train_7/phoenix_3` | 0.00982 | **0.01172** | 0.00934 | 0.03580 | 0.03472 | 0.07290 | 0.15282 / 0.24443 |

### 2.2. Phân rã theo Mức tiếp xúc Tường ngoài & Tương quan Phần dư Vật lý

| Kịch bản | `interior` MAE (K) | `perimeter_1side` MAE (K) | `corner_2plus` MAE (K) | Tỷ lệ Corner / Interior | `corr(err, ext·(OAT-T))` | `corr(err, dOAT_1h)` | `corr(err, T_nbr-T)` | `corr(err, M-T)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `building_train_8/atlanta_1` | 0.00515 | 0.00555 | 0.00932 | 1.81× | +0.004 (`|err|`: **+0.262**) | +0.051 | -0.001 | -0.140 |
| `building_train_8/denver_6` | 0.00329 | 0.00664 | **0.01308** | **3.97×** | **+0.406** | **+0.415** | +0.080 | +0.027 |
| `building_train_8/fairbanks_8` | 0.00980 | 0.01110 | **0.02173** | **2.22×** | +0.015 (`|err|`: **+0.203**) | -0.004 | +0.014 | -0.005 |
| `building_train_8/phoenix_4` | 0.00650 | 0.00972 | **0.01752** | **2.70×** | +0.086 | +0.144 | +0.124 | +0.101 |
| `building_train_8/singapore_7` | 0.00423 | 0.00486 | 0.00837 | 1.98× | +0.032 | +0.034 | +0.040 | +0.032 |
| `building_train_1/fairbanks_1` | 0.00841 | 0.00742 | **0.01673** | 1.99× | +0.040 (`|err|`: **+0.218**) | +0.026 | +0.051 | **+0.243** |
| `building_train_7/phoenix_3` | 0.00286 | 0.00873 | **0.01655** | **5.78×** | +0.137 (`|err|`: **+0.286**) | **+0.534** | **+0.177** | **+0.220** |

![Chẩn đoán sai số ZoneObserver gốc trên 7 kịch bản](file:///c:/neurips-2026-smart-buildings-planning/reports/phase2/figures/observer_error_diagnosis.png)

---

## 3. Ba phát hiện cốt lõi bàn giao cho Phase 3 (Hướng 3)

1. **Phòng góc (`corner_2plus`) sai số cao gấp 1.8×–5.8× phòng lõi (`interior`):** Do `ZoneObserver` bỏ qua truyền nhiệt qua vỏ ngoài `ext_ratio · (OAT - T_z)` và bỏ qua trao đổi nhiệt liên phòng `T_nbr - T_z`. Phần dư `error` và `|error|` tương quan mạnh với `ext_ratio · (OAT - T_z)` (`r` tới `+0.406` ở Denver), tốc độ đổi `OAT` (`+0.534` ở Phoenix-B7, `+0.415` ở Denver) và `T_nbr - T_z` (`+0.177`).
2. **Tham số khối nhiệt cố định (`MASS_W_PER_M2K = 8.0`) gây trễ pha ở tòa `materials` khác nhau:** Phần dư tương quan rõ với `T_mass - T_z` trên `building_train_1/fairbanks_1` (`+0.243`, khối nhiệt nặng `32.3`) và `building_train_7/phoenix_3` (`+0.220`, `facade_u = 2.08`, khối nhiệt `35.7`).
3. **Đỉnh lỗi ở `05–07h` (`0.062–0.080 K` 1-step) & bước đổi mode (`0.092–0.143 K`), kéo trôi `h=12` lên `0.17–0.19 K` (`RMSE 0.44 K`):** Khởi tạo bằng **Geometry ML Prior** (`area`, `ext_ratio`, `neighbor_degree`, `ahu_area_share`, ...) + **Online RLS Observer** ước lượng đồng thời `(hvac_gain, u_ext·ext_ratio·(OAT - T_z), k_mass·(M_z - T_z), k_nbr·(T_nbr - T_z), mode_step_z, load_z)` và dùng **phương sai hậu nghiệm $\hat{\sigma}_z^2$ cho Stochastic Risk Margin** sẽ trực tiếp triệt tiêu đúng các nguồn sai số đo được này.
