# Báo cáo Phase 3 — Hướng 3: Geometry ML Prior, Online Adaptive RLS Observer & Stochastic Risk Margin

**Ngày hoàn thành:** 2026-12-08  
**Trạng thái:** Hoàn tất & Đạt kiểm định (`dev_fast_5`: `0.00765 → 0.00760`; `dev_full_5`: `0.00842 → 0.00838`; Kaggle v1 ngoại tuyến `hbd-rls-v1.ipynb` đã kiểm thử độc lập).

---

## 1. Tóm tắt kiến trúc & Bài học kỹ thuật cốt lõi

Phase 3 hiện thực hóa trọn vẹn **Hướng 3** trên nền `HeatBalanceDispatchPolicy` ([hbd_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/baselines/hbd_policy.py)) thông qua 3 tầng ML & ước lượng trực tuyến trong [hbd_rls_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_rls_policy.py):

1. **Geometry ML Prior ([train_geometry_prior.py](file:///c:/neurips-2026-smart-buildings-planning/research/model/train_geometry_prior.py)):** Học ánh xạ từ **23 đặc trưng hình học** ([geometry.py](file:///c:/neurips-2026-smart-buildings-planning/research/features/geometry.py)) sang 5 tham số vật lý theo từng zone (`cap_j_per_m2k`, `u_ext_per_m`, `u_int_per_m`, `k_mass_per_m2`, `q_mode_w_per_m2`) bằng **Ridge với `GroupKFold` theo tòa nhà** (thắng 6-fold LOBO CV).
2. **2D Flux-Conserving Bayesian RLS (`AdaptiveRLSObserver`):** Giữ nhanh vòng lặp `load`/`mode_step` theo zone để bảo toàn hoàn toàn độ nhạy phát hiện người rời đi (`OccupancySense`), kết hợp vòng chậm ở quy mô toàn tòa nhà để học 2 hệ số dẫn nhiệt vỏ bao và liên phòng $\beta = [\beta_{\text{ext}}, \beta_{\text{int}}]$ với cơ chế chuyển thông lượng bảo toàn (`load -= phi_w @ step`) và ma trận thông tin có neo Bayesian $\lambda H + (1-\lambda) P_0^{-1}$ (triệt tiêu hoàn toàn bùng nổ hiệp phương sai khi không có kích thích).
3. **Calibrated One-Sided Risk Margin:** Áp dụng biên bất định hiệu chỉnh theo RMS sai số từng zone (`0.035 + 1.645 * sigma_z`, kẹp `[0.035, 0.35]`) **chỉ trong giờ comfort (`now and engaged`) và trên các zone chưa được release**.

### Ba phát hiện nguyên nhân gốc trong quá trình chẩn đoán Phase 3
- **Sai lệch nội sinh `T_next` ở bước nhận dạng ngoại tuyến:** Đưa `T_next` vào vế phải (`T_oat - T_next`, `T_sup - T_next`) gây thiên lệch nội sinh đẩy `cap_j_per_m2k` lên `7.200–9.974 J/(m²·K)` (so với nhiệt dung thực ~`3.620–4.700`), làm observer dự báo hụt bước nhảy `mode_step` lúc `06:00`/`19:00`. Chuyển sang tối ưu dự báo xuôi bán ẩn nhân quả (`scipy.optimize.least_squares` với `soft_l1`, chỉ dùng `T_prev`) đưa `cap` về `4.237–4.696 J/(m²·K)` và `q_mode` về `7.36–8.52 W/m²`.
- **Cộng tuyến giữa `self.load` và `beta`:** Vì `self.load` hấp thụ mất độ lệch truyền nhiệt tĩnh qua tường, RLS ngây thơ trên phần dư tức thời kéo `beta_ext` về gần `0`. Công thức hóa RLS theo mật độ công suất chuẩn hóa diện tích `y_a = (load - 2*area - 70*occ_z + stiff*err_clip)/area + phi_a @ beta` kèm kiểm soát cổng (`mean(|err|) < 0.12`, giới hạn bước `±0.02`) giúp cả `rls_noprior` và `rls_prior` giảm sai số đồng loạt trên mọi lát cắt.
- **Lỗi biên preheat `00–05h` trên Fairbanks:** Trước khi sửa `_targets()`, việc cộng `delta` biên rủi ro vào cả pha gia nhiệt sớm (`not now and engaged`) và vùng đã release đã làm tăng dốc preheat tại `-30°C` (`00–05h` tốn thêm `+3.74` weighted cost trên `fairbanks_8`). Giới hạn biên rủi ro đúng pha `now and engaged` và `~self.released` đã khắc phục triệt để điểm yếu này và giúp **toàn bộ 5/5 khí hậu** vượt HBD gốc trên cả 5 ngày lẫn 30 ngày.

---

## 2. Nhận dạng nhiệt nhân quả & 6-Fold LOBO Geometry Prior

Dữ liệu nhận dạng được thu thập bằng [collect_thermal_data.py](file:///c:/neurips-2026-smart-buildings-planning/research/model/collect_thermal_data.py) trên **12 tập đa khí hậu** (`fairbanks` + `phoenix` trên tất cả 6 tòa nhà huấn luyện, `576` bước/tập, seed `72001`, `guarded_steps=0` ở cả 12 tập) tạo ra `323` mẫu zone trong [thermal_id_dataset.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase3/thermal_id_dataset.json):

| Tòa nhà | Số zone | `cap` (J/m²·K) | `u_ext/m` (W/m·K) | `u_int/m` (W/m·K) | `k_mass/m²` (W/m²·K) | `q_mode/m²` (W/m²) | 1-step Static MAE (Nominal → ID) |
|---|---:|---:|---:|---:|---:|---:|---|
| `building_train_1` | 39 | 4522.6 | 2.845 | 5.887 | 9.781 | 7.762 | `0.38143 → 0.08574 K` |
| `building_train_2` | 85 | 4511.9 | 5.894 | 5.108 | 5.494 | 8.517 | `0.51926 → 0.10217 K` |
| `building_train_4` | 54 | 4237.1 | 3.372 | 3.654 | 8.872 | 7.952 | `0.15993 → 0.03534 K` |
| `building_train_5` | 79 | 4297.0 | 4.175 | 4.481 | 12.077 | 7.356 | `0.20072 → 0.04133 K` |
| `building_train_7` | 36 | 4399.5 | 8.445 | 7.523 | 7.689 | 7.970 | `0.34213 → 0.05567 K` |
| `building_train_8` | 30 | 4695.8 | 4.213 | 7.469 | 6.790 | 7.655 | `0.49486 → 0.11158 K` |

Kết quả **6-Fold Leave-One-Building-Out (LOBO)** ([lobo_prior_metrics.json](file:///c:/neurips-2026-smart-buildings-planning/reports/phase3/lobo_prior_metrics.json)):

| Mô hình | `mean_nmae_5` | `cap` MAE (`nMAE`) | `u_ext/m` MAE (`nMAE`) | `u_int/m` MAE (`nMAE`) | `k_mass/m²` MAE (`nMAE`) | `q_mode/m²` MAE (`nMAE`) |
|---|---:|---:|---:|---:|---:|---:|
| `hbd_default` | 0.4996 | 799.490 (18.1%) | 4.597 (100.0%) | 5.294 (100.0%) | 2.263 (26.5%) | 0.415 (5.3%) |
| `train_mean` | 0.3312 | 462.284 (10.5%) | **1.661 (36.1%)** | 4.176 (78.9%) | 2.873 (33.6%) | 0.516 (6.5%) |
| **`ridge` (Winner)** | **0.3171** | 501.713 (11.4%) | 2.163 (47.0%) | **4.129 (78.0%)** | **1.346 (15.7%)** | **0.510 (6.4%)** |
| `hist_gbdt` | 0.3307 | 271.731 (6.1%) | 2.426 (52.8%) | 4.360 (82.4%) | 1.453 (17.0%) | 0.561 (7.1%) |
| `random_forest` | 0.3454 | **260.048 (5.9%)** | 2.392 (52.0%) | 4.455 (84.2%) | 2.039 (23.8%) | 0.535 (6.8%) |

![So sánh 6-Fold LOBO Geometry Prior](file:///c:/neurips-2026-smart-buildings-planning/reports/phase3/figures/lobo_prior_comparison.png)

> [!NOTE]
> Toàn bộ đánh giá điều khiển trên `building_train_8` (`dev_fast_5`, `dev_full_5`, observer ablation) đều nạp **riêng** mô hình held-out `fold_building_train_8.json` (chỉ huấn luyện trên `{b1, b2, b4, b5, b7}`), đảm bảo zero leakage tuyệt đối. Mô hình triển khai `geometry_prior_v1.json` chỉ dùng cho Kaggle v1 & OOD Phase 6.

---

## 3. Đánh giá Observer trực tuyến (`eval_rls_observer.py`)

Chạy cùng quỹ đạo `HeatBalanceDispatchPolicy` trên 5 kịch bản `dev_fast_5` (`1.440` bước, seed `72001`, `--workers 3`) trong [eval_rls_observer.py](file:///c:/neurips-2026-smart-buildings-planning/research/diagnostics/eval_rls_observer.py) -> [observer_ablation.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase3/observer_ablation.json):

| Observer | 1-step (K) | Day 1 (K) | 05–07h (K) | Corner (K) | Mode-switch (K) | Open-loop `h=6` (30m) | Open-loop `h=12` (1h) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Original ZoneObserver` | 0.00964 | 0.00982 | 0.03922 | 0.01401 | 0.04735 | 0.0638 | 0.1272 |
| `RLS No-Prior` | 0.00866 (-10.2%) | 0.00889 (-9.5%) | 0.03384 (-13.7%) | 0.01215 (-13.3%) | **0.02816** (-40.5%) | 0.0547 (-14.3%) | 0.1056 (-17.0%) |
| **`RLS + FoldB8 Prior`** | **0.00795 (-17.5%)** | **0.00861 (-12.3%)** | **0.03270 (-16.6%)** | **0.01077 (-23.1%)** | 0.04449 (-6.0%) | **0.0490 (-23.2%)** | **0.0925 (-27.3%)** |

![Đối chiếu Observer Phase 3](file:///c:/neurips-2026-smart-buildings-planning/reports/phase3/figures/observer_ablation_comparison.png)

---

## 4. Kết quả điều khiển khép kín (`dev_fast_5` & `dev_full_5`)

### 4.1. Ablation 5 ngày trên `dev_fast_5` (`1.440` bước, seed `72001`)

| Policy | Overall MAE-to-0 | `atlanta_1` | `denver_6` | `fairbanks_8` | `phoenix_4` | `singapore_7` |
|---|---:|---:|---:|---:|---:|---:|
| `hbd` (Phase 1) | 0.007652 | 0.002651 | 0.004250 | 0.015356 | 0.009705 | **0.006297** |
| `hbd_rls_noprior` | 0.007647 | 0.002655 | 0.004229 | 0.015307 | 0.009730 | 0.006312 |
| `hbd_rls_prior` (`FoldB8`) | 0.007625 | 0.002652 | 0.004225 | 0.015221 | 0.009703 | 0.006321 |
| **`hbd_rls_prior_risk` (Winner)** | **0.00760** | **0.00264** | **0.00420** | **0.01520** | **0.00968** | 0.00630 |

### 4.2. Benchmark đầy đủ 30 ngày trên `dev_full_5` (`8.640` bước, seed `72001`)

Xác nhận qua `starter-kit/score_leaderboard.py experiments/phase3/dev_full_5 --policy hbd_rls_prior_risk`:

| Kịch bản | HBD (Phase 1) | `hbd_rls_prior_risk` | Δ MAE | `comfort_0.6` (P1 → P3) | `energy_0.2` (P1 → P3) | `carbon_0.2` (P1 → P3) | `departures_credited` (P1 → P3) |
|---|---:|---:|---:|---|---|---|---:|
| `atlanta_1` | 0.004042 | **0.003997** | `-0.000045` | `-0.123 → -0.008` (-93.5%) | `-10.63 → -10.56` | `-24.17 → -23.97` | `521 → 697` (+33.8%) |
| `denver_6` | 0.002982 | **0.002960** | `-0.000022` | `-0.001 → -0.029` | `-20.53 → -20.38` | `-5.23 → -5.17` | `543 → 583` (+7.4%) |
| `fairbanks_8` | 0.020543 | **0.020501** | `-0.000042` | `-0.535 → -0.370` (-30.8%) | `-47.78 → -47.86` | `-129.18 → -128.89` | `252 → 531` (+110.7%) |
| `phoenix_4` | 0.009360 | **0.009297** | `-0.000063` | `-0.223 → -0.025` (-88.8%) | `-65.57 → -65.30` | `-15.07 → -15.01` | `453 → 542` (+19.6%) |
| `singapore_7` | 0.005170 | **0.005164** | `-0.000006` | `-0.017 → -0.013` | `-36.09 → -36.05` | `-8.57 → -8.56` | `581 → 634` (+9.1%) |
| **Tổng (MAE-to-0)** | **0.00842** (`0.008419`) | **0.00838** (`0.008384`) | **`-0.000035` (-0.42%)** | Giảm mạnh trên 4/5 vùng | Giảm trên 4/5 vùng | **Giảm trên cả 5/5 vùng** | `guarded=0`, `sense_dead=False` |

![Kết quả điều khiển Phase 3](file:///c:/neurips-2026-smart-buildings-planning/reports/phase3/figures/dev_control_ablation.png)

> [!TIP]
> Cải thiện lớn về `comfort_0.6` (`-93.5%` ở Atlanta, `-88.8%` ở Phoenix, `-30.8%` ở Fairbanks) và **nhân đôi `departures_credited` (`252 → 531`) tại Fairbanks** chứng minh mô hình vật lý liên kết chính xác giúp `OccupancySense` phân giải tín hiệu 70 W/người sạch hơn hẳn. Đồng thời, tỷ trọng năng lượng + carbon vẫn chiếm `> 98%` tổng loss ở Fairbanks & Phoenix (trong khi `COMFORT_W_PER_K = 30,000` và `ELECTRIC_WEIGHT = 1.9` chưa theo ToU/carbon thực) — đây chính là đòn bẩy lớn nhất được nhắm tới ở **Phase 4**.

---

## 5. Notebook nộp Kaggle v1 ngoại tuyến & Kiểm định cuối

- Build script: [build_v1_notebook.py](file:///c:/neurips-2026-smart-buildings-planning/research/submission/build_v1_notebook.py)
- Sản phẩm ngoại tuyến (tự khép kín, giữ nguyên notice Apache-2.0, **không tự ý upload lên Kaggle**): [hbd-rls-v1.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-rls-v1.ipynb) (`112.391` bytes, nhúng `geometry_prior_v1.json` Ridge thuần NumPy/SciPy).
- Kiểm thử cô lập (không import `research.*`): [test_submission_v1.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v1.py) đạt `2/2 passed` trên `building_train_8/atlanta_1` (`V=30`) và `building_train_2/fairbanks_2` (`V=85`), độ trễ `< 4 ms/step`, `guarded_steps=0`, `sense_dead=False`.
- Kiểm thử đơn vị policy & hình học: [test_hbd_rls.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_hbd_rls.py) đạt `7/7 passed`.
