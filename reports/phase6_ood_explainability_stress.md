# Báo cáo Phase 6: Đánh giá Tổng quát hóa OOD, Giải thích Mô hình & Kiểm thử Chịu lỗi

## 1. Tóm tắt Điều hành (Executive Summary)

Phase 6 mở khóa **bộ đánh giá Out-of-Distribution (OOD) Holdout duy nhất 1 lần** trên 4 tòa nhà hỗn hợp (`composite`) hoàn toàn mới (`seed >= 500`, chưa từng xuất hiện khi huấn luyện Ridge Prior hay EntityMLP) ghép cặp với 8 dải thời tiết OOD khóa cứng từ [validation_folds.yaml](file:///c:/neurips-2026-smart-buildings-planning/configs/validation_folds.yaml) (`minneapolis_1/4/7` + 5 dải khí hậu chưa sử dụng `fairbanks_3`, `denver_1`, `phoenix_2`, `atlanta_4`, `singapore_2`), với tổng cộng **`8 × 8,640 = 69,120` bước mô phỏng** (`seed=73001`, tuyệt đối **zero tuning** sau khi mở khóa).

- **Thứ hạng OOD tổng thể (`overall_8`, 8 kịch bản 30 ngày):**
  - Baseline Phase 1 (`hbd`): **`0.007767`**
  - Phase 4 ([HBDAlignedDeployPolicy](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_aligned_policy.py) — `hbd_aligned_v2`): **`0.007760`** (`-0.09%` so với `hbd`)
  - **Phase 5 ([HBDValueDeployPolicy](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_value_policy.py) — `hbd_value_v3`):** **`0.007741`** (**`-0.34%` so với `hbd`**, **`-0.25%` so với `hbd_aligned_v2`**; **`0` bước guarded**, `sense_dead = False`).
- **Mức độ bứt phá theo nhóm khí hậu OOD:**
  - Trên proxy khí hậu thi đấu **`minneapolis` (3 dải):** `0.009997` → `0.009995` (`-0.02%`) → **`0.009988`** (`-0.09%`).
  - Trên **5 dải thời tiết chưa dùng (`unused_5_strips`):** `0.006430` → `0.006419` (`-0.16%`) → **`0.006393`** (`-0.58%` so với `hbd`, **`-0.42%`** so với `hbd_aligned_v2`).
  - Các kịch bản nắng ấm/chênh lệch nhiệt ngày-đêm lớn cải thiện rõ nét: **`phoenix_2` giảm `-8.09%`** (`0.001960 → 0.001802`), **`minneapolis_4` giảm `-2.70%`** (`0.002565 → 0.002496`), **`minneapolis_7` giảm `-1.62%`**, **`atlanta_4` giảm `-0.93%`**.
- **Độ tin cậy & An toàn Triển khai:** Toàn bộ **`3/3` stress test bơm lỗi** trong [test_stress_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_stress_phase6.py) đều PASS (`24.96s`); suy luận của `hbd_value_v3` trên tòa quy mô thi đấu (`nz=27..81`) chỉ tốn `4.40–7.19 ms/step` (`4.2%–5.6%` tổng chi phí bước mô phỏng) và tối đa `446.4 MB` Python RAM (`tracemalloc`).

---

## 2. Thiết lập Bộ Kiểm chứng OOD Kép (Competition-Scale vs Mega-Scale)

Trong quá trình khởi tạo bằng [prepare_ood_scenarios.py](file:///c:/neurips-2026-smart-buildings-planning/research/ood/prepare_ood_scenarios.py), cấu hình mặc định `DEFAULT_RANGES` của `run_floor_generator` (`width=400..700, height=300..500 ft`) tạo ra 4 tòa **mega-scale** (`building_0500..0504`, `45–120` zone, diện tích `15,664–32,179 m²`, tốc độ `978–3,071 ms/step` — tương đương tới 7.4 giờ cho một episode 8,640 bước). Để vừa đảm bảo đánh giá đủ 30 ngày một lượt cho cả 3 chính sách, vừa đo sức chịu tải ở quy mô cực lớn, bộ OOD được chia làm 2 tầng minh bạch:

1. **Tầng Đánh giá Thi đấu (`eval_suite`, [ood_eval_manifest.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/ood_scenarios/eval_suite/ood_eval_manifest.json)):** Dò `seed >= 500` theo đúng phổ kích thước của `building_train_1..8` (`width=(315,415), height=(185,275), num_floors=(2,3), min_room_size=(25,35)`). Hai seed `500, 501` bị loại tự động do có zone hẹp `< 20 m²` (`5.76 m²` và `15.60 m²`), thu được 4 tòa hợp lệ:
   - `ood_0502` (`nz=27, na=3, area=5,170 m²`): ghép `minneapolis_1` (`OAT [-24.4, -8.6, 5.0] °C`, `46.0–51.4 ms/step`) và `fairbanks_3` (`[-23.3, -1.7, 13.3] °C`).
   - `ood_0503` (`nz=65, na=7, area=7,361 m²`): ghép `minneapolis_4` (`OAT [0.9, 20.0, 35.0] °C`, swing `10.7 K`) và `denver_1` (`[-18.3, -0.9, 19.4] °C`, swing `12.9 K`).
   - `ood_0504` (`nz=81, na=9, area=7,447 m²`): ghép `minneapolis_7` (`OAT [1.6, 14.2, 32.8] °C`, swing `10.1 K`) và `phoenix_2` (`[7.8, 20.6, 32.8] °C`, swing `15.0 K`).
   - `ood_0505` (`nz=50, na=5, area=5,664 m²`): ghép `atlanta_4` (`OAT [15.8, 26.2, 34.4] °C`) và `singapore_2` (`[23.1, 28.3, 34.0] °C`, swing `6.6 K`).
2. **Tầng Profiling Mega-Scale ([ood_manifest.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/ood_scenarios/ood_manifest.json)):** Giữ lại `building_0500` (`nz=120, na=12`) và `building_0501` (`nz=104, na=11`) để đo độ trễ p95/p99 và RAM đỉnh ở mục 5.

---

## 3. Kết quả Đánh giá OOD Holdout Một Lượt (`8,640` bước, `seed=73001`)

Tổng hợp từ [summarize_ood_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/research/ood/summarize_ood_phase6.py) và [ood_comparison_summary.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase6/ood_eval/ood_comparison_summary.json):

### 3.1. Bảng so sánh chi tiết từng kịch bản (6 chữ số thập phân)

| Kịch bản OOD | `nz / na` | `hbd` | `hbd_aligned_v2` | `hbd_value_v3` | `val vs hbd` | `val vs aln` | Policy ms/step (`v3`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ood_0502/minneapolis_1` | `27 / 3` | `0.025384` | `0.025459` | `0.025459` | `+0.29%` | `+0.00%` | `4.42 ms` |
| `ood_0503/minneapolis_4` | `65 / 7` | `0.002565` | `0.002524` | **`0.002496`** | **`-2.70%`** | **`-1.10%`** | `8.58 ms` |
| `ood_0504/minneapolis_7` | `81 / 9` | `0.002041` | **`0.002002`** | `0.002008` | `-1.62%` | `+0.28%` | `10.65 ms` |
| `ood_0502/fairbanks_3` | `27 / 3` | `0.013319` | `0.013359` | `0.013359` | `+0.30%` | `+0.00%` | `4.49 ms` |
| `ood_0503/denver_1` | `65 / 7` | `0.004719` | `0.004725` | `0.004725` | `+0.12%` | `+0.00%` | `8.04 ms` |
| `ood_0504/phoenix_2` | `81 / 9` | `0.001960` | `0.001916` | **`0.001802`** | **`-8.09%`** | **`-5.98%`** | `10.67 ms` |
| `ood_0505/atlanta_4` | `50 / 5` | `0.005482` | `0.005451` | **`0.005431`** | **`-0.93%`** | **`-0.36%`** | `5.56 ms` |
| `ood_0505/singapore_2` | `50 / 5` | `0.006669` | `0.006646` | **`0.006646`** | `-0.34%` | `+0.00%` | `5.21 ms` |

### 3.2. Phân tích thành phần Comfort / Energy / Carbon & Điểm mạnh / Hạn chế

| Nhóm tổng hợp | Chính sách | `Mean MAE-to-0` | `Comfort (0.6)` | `Energy (0.2)` | `Carbon (0.2)` | `Guarded / Dead` |
|---|---|---:|---:|---:|---:|---|
| **`overall_8`** | `hbd` | `0.007767` | `-0.239632` | `-28.657483` | `-38.213819` | `0 / False` |
| **`overall_8`** | `hbd_aligned_v2` | `0.007760` (`-0.09%`) | `-0.251634` | `-28.601992` | `-38.195258` | `0 / False` |
| **`overall_8`** | **`hbd_value_v3`** | **`0.007741`** (**`-0.34%`**) | `-0.267029` | **`-28.451642`** | **`-38.161463`** | **`0 / False`** |
| **`minneapolis_3`** | `hbd` | `0.009997` | `-0.312949` | `-29.389713` | `-56.670658` | `0 / False` |
| **`minneapolis_3`** | `hbd_value_v3` | **`0.009988`** (`-0.09%`) | `-0.320622` | **`-29.272593`** | `-56.701022` | `0 / False` |
| **`unused_5_strips`** | `hbd` | `0.006430` | `-0.195641` | `-28.218146` | `-27.139716` | `0 / False` |
| **`unused_5_strips`** | **`hbd_value_v3`** | **`0.006393`** (**`-0.58%`**) | `-0.234873` | **`-27.959072`** | **`-27.037728`** | `0 / False` |

![OOD Generalization Comparison](phase6/figures/ood_generalization_comparison.png)

- **Lý giải thắng lợi ở các khí hậu ấm & dao động ngày-đêm lớn:** Trên `phoenix_2` (`swing=15.0 K`), `minneapolis_4` (`swing=10.7 K`), và `atlanta_4`, cổng Bellman economizer $g^*_{\text{vg}}$ và pre-flush giúp `hbd_value_v3` giảm mạnh chi phí điện (`-13.35 → -12.30` trên `phoenix_2`) lẫn carbon (`-3.58 → -3.22`), qua đó giảm `8.09%` so với `hbd` và `5.98%` ngay cả khi đặt cạnh `hbd_aligned_v2`.
- **Phân tích trung thực suy thoái nhẹ ở vùng rét đậm (`+0.12%` đến `+0.30%`):** Ở `minneapolis_1`, `fairbanks_3`, và `denver_1`, `hbd_value_v3` cho điểm **giống hệt `0.00%` sai khác so với `hbd_aligned_v2`**, chứng tỏ cổng `net_cooling_regime` đã khóa an toàn việc kích hoạt nhầm giá trị bóng làm mát trong mùa đông. Độ chênh `+0.12%..+0.30%` so với `hbd` gốc xuất phát hoàn toàn từ lớp `AlignedDispatch` (`margin_rls` rộng hơn và lưới HWS bảo thủ hơn một chút khi sưởi ấm ở các góc phòng lạnh).

---

## 4. Phân tích Giải thích Mô hình (Explainability)

Chạy bằng [explain_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/research/diagnostics/explain_phase6.py), dữ liệu lưu tại [explainability_summary.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase6/explainability_summary.json):

![Explainability Feature Importance](phase6/figures/explainability_importance.png)

1. **Permutation Feature Importance (5 lần lặp trên 39,000 mẫu của [value_dataset_r0_b8.npz](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase5/value_dataset_r0_b8.npz)):**
   - Với baseline `lam_mae = 2.20948` và `val_mae = 98.72808` của [value_model_v1.json](file:///c:/neurips-2026-smart-buildings-planning/research/models/value_model_v1.json), các đặc trưng dẫn dắt độ dốc giá trị bóng $\lambda_z = \partial V / \partial T_z$ mạnh nhất đều có ý nghĩa vật lý-kinh tế rõ ràng:
     1. `now_flag` (`Δlam_mae = +17.641 ± 0.074`) & `is_weekday` (`+6.505 ± 0.068`): Phân tách chế độ đang chiếm dụng vs nghỉ đêm/cuối tuần.
     2. `d_mass` (`+5.715 ± 0.023`, đồng thời tăng `val_mae +43.607`): Nắm bắt **quán tính nhiệt của kết cấu khối nặng**, giải thích vì sao cùng một nhiệt độ không khí nhưng sàn lạnh hơn có giá trị lưu nhiệt cao hơn.
     3. `hours_to_start` (`+5.055 ± 0.051`) & `hours_to_end` (`+2.903 ± 0.065`): Xác định tầm nhìn còn lại tới giờ mở cửa / đóng cửa.
     4. `elec_weight_peak_delta` (`+3.374 ± 0.019`) & `elec_weight_now` (`+1.887 ± 0.039`): Tín hiệu chênh lệch biểu giá điện ToU tương lai để tích trữ lạnh miễn phí.
     5. `s_hi` (`+1.959 ± 0.025`), `d_oat` (`+1.670`), `ext_perim_ratio` (`+1.486`), `econ_headroom` (`+1.358`): Biên trên vùng thoải mái và khả năng thông gió miễn phí theo hình học vùng.
2. **Trọng số Ridge chuẩn hóa trong [geometry_prior_v1.json](file:///c:/neurips-2026-smart-buildings-planning/research/models/geometry_prior_v1.json):**
   - `cap_j_per_m2k` bị chi phối bởi `is_interior` (`-32.649`), `ext_perimeter_frac` (`+31.819`), `int_wall_length_m` (`-27.613`), `ext_ratio_inv_m` (`+26.151`).
   - `u_int_per_m` phụ thuộc `is_interior` (`-0.314`), `ext_ratio_inv_m` (`-0.314`), `ext_perimeter_frac` (`-0.302`); trong khi `k_mass_per_m2` dẫn dắt bởi `building_num_floors` (`+1.159`), `building_ext_ratio` (`+0.718`).
3. **Diễn biến ngày thứ 2 (bước `288..576`) trên kịch bản OOD `ood_0503/minneapolis_4`:**
   - **Phân hóa $\lambda_z$ góc vs lõi:** Trung bình ngày 2, vùng góc ngoài có `corner_lam_raw = -8.917` (âm vào ban đêm/sáng sớm vì thất thoát nhiệt qua vách kính làm giảm `T` có hại cho tải sưởi), trong khi vùng lõi giữ `interior_lam_raw = +0.620` (dương vì giữ nội nhiệt).
   - **Thích nghi 2D Bayesian RLS trên tòa nhà chưa từng thấy:** Bộ lọc trực tuyến tự hiệu chỉnh hệ số truyền nhiệt vỏ `beta_ext: 0.745 → 0.822` và truyền nhiệt liên vùng `beta_int: 0.886 → 0.975`.
   - Đáng chú ý, chỉ số `free_economizer_hours` toàn tòa (`sum(coil) <= 1 W`) đo bằng `0.00 h` trong ngày 2 do tòa 65-zone có cả vùng lõi làm mát lẫn vùng góc lạnh cần sưởi cục bộ đồng thời, khiến tổng công suất reheat toàn tòa không triệt tiêu về 0 dù từng AHU/nhánh lõi vẫn mở economizer.

---

## 5. Kiểm thử Chịu lỗi (Stress Test), Mega-Scale Profiling & Dự toán 9h Kaggle

Chạy bằng [stress_test_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/research/diagnostics/stress_test_phase6.py), dữ liệu tại [stress_test_results.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase6/stress_test_results.json):

![Day-2 Shadow Price & Latency Profiling](phase6/figures/ood_lambda_and_profiling.png)

### 5.1. Kết quả Bơm lỗi (`144` bước trên `ood_0502/minneapolis_1` + `pytest`)
- `nan_temp_oat_5pct`: Bơm `182` giá trị `NaN` ngẫu nhiên (xác suất 5%) vào cảm biến nhiệt độ vùng & OAT — `HBDValueDeployPolicy` cho ra hành động hữu hạn (`max |cont| = 1.0`), qua `validate_action` 100% (`passed=True`).
- `corrupt_occupancy_sensor`: Bơm `[NaN, -5.0, 3.7]` từ bước 10 → cờ an toàn `sense_dead` **chốt ngay tại bước 10**, `released_after_fault = 0` (`passed=True`).
- `missing_zone_map_fallback`: Xóa bỏ hoàn toàn `zone_map` & `floor_plan` khỏi metadata → policy fallback hình học trơn tru, hoạt động ổn định cho cả `nz=27, na=3` (`passed=True`).
- Bộ kiểm thử tự động [test_stress_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_stress_phase6.py) trên `building_train_8/denver_6` đạt **`3 passed in 24.96s`**.

### 5.2. Hồ sơ Độ trễ, RAM & Dự toán Quỹ 9h Kaggle (`540` phút)

| Tòa nhà / Chế độ | `nz / na` | Policy `mean / p95 / p99` (ms) | Env `mean` (ms) | Overhead Policy | RAM đỉnh (`tracemalloc`) |
|---|---|---:|---:|---:|---:|
| `ood_0502/minneapolis_1` *(thi đấu)* | `27 / 3` | `4.40 / 5.85 / 7.29` | `73.9` | `5.61%` | `274.1 MB` |
| `ood_0505/atlanta_4` *(thi đấu)* | `50 / 5` | `5.67 / 7.45 / 9.53` | `107.4` | `5.01%` | `331.6 MB` |
| `ood_0503/minneapolis_4` *(thi đấu)* | `65 / 7` | `6.49 / 8.08 / 11.60` | `138.6` | `4.47%` | `361.5 MB` |
| `ood_0504/minneapolis_7` *(thi đấu)* | `81 / 9` | `7.19 / 8.59 / 11.11` | `162.9` | `4.23%` | `446.4 MB` |
| `building_0501/minneapolis_4` *(mega-scale)* | `104 / 11` | `8.09 / 9.08 / 9.17` | `285.9` | `2.75%` | `1,145.9 MB` |
| `building_0500/minneapolis_1` *(mega-scale)* | `120 / 12` | `11.73 / 15.71 / 16.95` | `542.3` | `2.12%` | `1,774.4 MB` |

- **Dự toán quỹ 9 giờ (`540` phút) trên Kaggle:**
  - *Đo dưới `tracemalloc` (có overhead theo dõi từng cấp phát Python):* trung bình `126.7 ms/step` (`18.24 phút/kịch bản`), tương ứng `547.2 phút` cho 30 kịch bản trên 1 CPU hoặc `273.6 phút` với 2 worker.
  - *Đo thực tế không bật `tracemalloc` từ [hbd_value_v3_manifest.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase6/ood_eval/hbd_value_v3_manifest.json):* trung bình **`1,027.6 s = 17.13 phút/kịch bản`** (`env = 101.7 ms`, `policy = 7.20 ms`), tức chỉ **`513.8 phút` cho 30 kịch bản trên 1 CPU (dư `26.2 phút`)** và **`256.9 phút` trên 2 worker (dư `283.1 phút`)**. Chi phí thuần của thuật toán `HBDValueDeployPolicy` chỉ chiếm **`~1.04 phút` cho cả 8,640 bước (`< 6.5%` tổng runtime)**.

---

## 6. Bàn giao sang Phase 7

1. **Ứng viên nộp chính thức:** [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) (`HBDValueDeployPolicy`), đã chứng minh cải thiện đồng thời trên `dev_full_5` (`0.008342`, `-0.91%` vs `hbd`) lẫn OOD holdout 8 tòa-khí hậu mới (`0.007741`, `-0.34%` vs `hbd`, `-8.09%` trên `phoenix_2`, `0` lỗi an toàn).
2. **Ứng viên dự phòng an toàn:** [hbd-aligned-v2.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-aligned-v2.ipynb) (`HBDAlignedDeployPolicy`, `0.007760` trên OOD, nhẹ hơn chút ở `5.80 ms/step`).
3. **Việc cần hoàn tất ở Phase 7:** Rà soát đóng gói `smart_buildings_inference_server` cho submission cuối cùng, xác nhận kích thước/license Apache-2.0 HBD, và tổng hợp báo cáo/slide cuối khóa.
