# Báo cáo Tổng kết Bài tập lớn Machine Learning — NeurIPS 2026 Smart Buildings

**Đề tài:** *Mô hình hóa nhiệt thích nghi có tiên nghiệm học máy kết hợp Điều phối dẫn hướng bằng hàm giá trị cho bài toán điều khiển HVAC tổng quát hóa*  
*(Geometry-Prior Adaptive Thermal Identification and Value-Guided Dispatch for Zero-Shot HVAC Control)*  

---

## 1. Đặt vấn đề & Định nghĩa Bài toán

Bài toán **NeurIPS 2026 Smart Buildings** yêu cầu xây dựng một **chính sách điều khiển duy nhất (zero-shot policy)** vận hành hệ thống HVAC của các tòa nhà thương mại chưa từng thấy về mặt kiến trúc (số vùng `V = 27..85`, số AHU `K = 3..9`, hình học và vật liệu vỏ bao) lẫn điều kiện thời tiết (từ cực hàn `-42°C` tại Fairbanks đến sa mạc `+46.1°C` tại Phoenix hay nhiệt đới ẩm tại Singapore).

Tại mỗi bước 5 phút ($\Delta t = 300\text{ s}$) trong một episode dài **30 ngày (`8,640` bước)**:
- **Không gian hành động lai (Hybrid Action):** `K + 1` bit nhị phân bật/tắt (cho `K` AHU + 1 bơm nước nóng trung tâm) và `3K + 2 + 2V` biến liên tục trong `[-1, 1]` (áp suất tĩnh, nhiệt độ cấp `SAT`, tỷ lệ tuần hoàn `recirc`, độ mở van VAV/reheat theo từng zone, nhiệt độ và áp suất bơm nước nóng).
- **Hàm mục tiêu & Thước đo Leaderboard:** Trọng số `0.6 · comfort_regret - 0.2 · energy_cost - 0.2 · carbon_emission` (càng gần `0` càng tốt). Điểm xếp hạng là trung bình cộng bằng phẳng **MAE-to-0** của reward trung bình từng bước trên tất cả kịch bản `(building, weather)`.

---

## 2. Khám phá Dữ liệu (EDA) & Giao thức Chống Leakage (Phase 0–1)

Từ kiểm toán mã nguồn `starter-kit` (`1fb75606`) trong [phase0_simulator_audit.md](file:///c:/neurips-2026-smart-buildings-planning/reports/phase0_simulator_audit.md) và thống kê EDA trong [eda/report.md](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/report.md):

1. **Dữ liệu huấn luyện (`30` kịch bản = `6` tòa nhà × `5` trạm):**
   - Quy mô biến thiên gần `3×` (`building_train_1..8`: `V = 30..85`, `K = 3..9`, diện tích `3,083.5–9,232.4 m²`, `facade_u = 1.179–2.077 W/m²K`, `interior_mass = 11.47–35.68 kg/m³`).
   - Toàn bộ 8 dải của `minneapolis` không xuất hiện trong tập train và được khóa làm **OOD Proxy** cho Phase 6 cùng 10 dải thời tiết chưa dùng của 5 trạm train.
2. **Đóng băng splits ([validation_folds.yaml](file:///c:/neurips-2026-smart-buildings-planning/configs/validation_folds.yaml)):**
   - Chia nhóm theo **toàn bộ episode `(building, weather_strip)`** (tuyệt đối không chia ngẫu nhiên theo timestep); loại bỏ seed công khai `17321`; dùng `seed = 72001` cho dev/CV (`dev_fast_5` 1,440 bước để sàng lọc lỗi, `dev_full_5` 8,640 bước holdout `building_train_8`) và `seed = 73001` cho **OOD Holdout duy nhất 1 lần ở Phase 6**.
3. **Điểm chuẩn baseline & Hai nút thắt cốt lõi của HBD gốc (`0.008419` trên `dev_full_5` vs `pid_water = 0.05414` toàn cục):**
   - Khung khởi động sáng `05–07h` chiếm **57.0%** tổn thất ở Atlanta, **39.2%** ở Fairbanks và **96–99%** tổng `comfort_regret` cả tháng.
   - Tại vùng lạnh `fairbanks_8`, tỷ lệ nhận diện phòng trống (`OccupancySense`) của `ZoneObserver` gốc tụt xuống còn `26.7%` (`252/943` lượt) do sai số nhiệt `1-step` và `h=12` tăng mạnh khi chênh nhiệt `OAT - T_zone` lớn.
   - Tại vùng có biên độ ngày-đêm lớn (`denver_6`, `phoenix_4`), `44–65%` tổn thất dồn vào khung chiều `12–19h` (điện ToU đỉnh `20 ¢/kWh`), nơi chiến lược nhìn 1 bước (myopic) bỏ lỡ cơ hội nạp lạnh bằng economizer miễn phí.

![Biểu đồ 4 baseline chính thức trên 30 kịch bản](eda/figures/shipped_baselines_30scenarios.png)

![Nút thắt 30 ngày của HBD theo khung giờ](eda/figures/hbd_30day_bottlenecks.png)

---

## 3. Kiến trúc Hệ thống 3 Tầng (Hướng 3 + Phase 4 + Hướng 1 ADP)

Thay vì thay thế hoàn toàn bộ giải vật lý mạnh mẽ của `HeatBalanceDispatchPolicy` ([hbd_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/baselines/hbd_policy.py), Apache-2.0), hệ thống bổ sung 3 lớp học máy và tối ưu hóa trực giao:

```text
  zone_map / floor_plan ──► [Tầng 1: Geometry Prior (Ridge, 23 features)]
                                          │ (khởi tạo cap, U_ext, U_int, K_mass, q_mode)
                                          ▼
  obs_t (T, OAT, flow)  ──► [Tầng 2: 2D Flux-Conserving Bayesian RLS Observer]
                                  │ (học beta_ext, beta_int toàn tòa; bảo toàn load/mode_step
                                  │  & độ nhạy OccupancySense + Risk Margin 1 phía)
                                  ▼
  (T, T_mass, OAT, ToU) ──► [Tầng 3: Aligned Cost + Value-Guided Bellman Control]
                                  │ - AlignedCostModel: ToU elec_weight, comfort >= 30k + đuôi bậc 2
                                  │ - EntityMLP Direct: dự báo shadow price lambda_z = dV/dT_z
                                  │ - Giải tích điểm vận hành Bellman g*_vg & Pre-Flush < 295.5 K
                                  ▼
                             Action (K+1 discrete, 3K+2+2V continuous)
```

### 3.1. Tầng 1 & 2 — Geometry ML Prior + 2D Adaptive RLS Observer (Phase 2–3)
- **Trích xuất đặc trưng hình học ([geometry.py](file:///c:/neurips-2026-smart-buildings-planning/research/features/geometry.py)):** Thuần NumPy + SciPy, tính **23 đặc trưng vật lý cấp zone** và ma trận tiếp xúc liên phòng đối xứng `shared_wall_m` (sai số diện tích `< 1e-9 m²` trên 6/6 tòa nhà, `8/8` unit tests pass).
- **Nhận dạng nhiệt nhân quả & 6-Fold LOBO Prior ([train_geometry_prior.py](file:///c:/neurips-2026-smart-buildings-planning/research/model/train_geometry_prior.py)):** Thu thập `12` tập đa khí hậu (`323` zone), tối ưu bán ẩn nhân quả tránh nội sinh `T_next` (`cap` chuẩn xác `4,237–4,696 J/m²K`). **Ridge** thắng 6-fold LOBO CV (`mean_nmae_5 = 0.3171` vs `hbd_default = 0.4996`, `hist_gbdt = 0.3307`, `random_forest = 0.3454`).
- **2D Flux-Conserving Bayesian RLS ([hbd_rls_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_rls_policy.py)):** Tách vòng nhanh theo zone (giữ nguyên độ nhạy `OccupancySense`) và vòng chậm toàn tòa cho $[\beta_{\text{ext}}, \beta_{\text{int}}]$ có neo Bayesian $\lambda H + (1-\lambda) P_0^{-1}$, giúp giảm **`17.5%` sai số 1-step** và **`27.3%` sai số `h=12`** trong rollout mở, đưa `dev_full_5` từ `0.008419 → 0.008384` (cải thiện 5/5 khí hậu).

![So sánh 6-fold LOBO Prior và AdaptiveRLSObserver](phase3/figures/lobo_prior_comparison.png)

### 3.2. Tầng 3A — Chuẩn hóa Hàm Chi phí Dispatch (Phase 4)
Trong [hbd_aligned_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_aligned_policy.py), `AlignedCostModel` khớp giải tích (`< 1e-4` sai lệch đạo hàm với simulator thật):
- Trọng số điện/khí đốt động `ELECTRIC_WEIGHT(hour, dow, month)` theo biểu giá ToU (`16/18/20 ¢/kWh`) và cường độ carbon lưới điện.
- Khôi phục hàm phạt bậc hai khi lệch `> 5 K`, giữ sàn an toàn `COMFORT_W_PER_K >= 30,000 W/K`, lưới áp suất AHU liên tục và điều khiển nhiệt độ nước nóng HWS theo nhu cầu có cổng bảo vệ vùng đóng băng (`24h OAT EMA >= 273.15 K`), cải thiện `dev_full_5` xuống **`0.008376`**.

### 3.3. Tầng 3B — Value-Guided Bellman Control (`EntityMLP Direct`, Phase 5)
- **Giải quyết nhiễu đồng biến (Confounding):** Đạo hàm trực tiếp hồi quy $V_\theta$ cho sign accuracy của $\lambda_z = \partial V / \partial T_z$ chỉ đạt `24.3%–44.6%`. Thu thập **nhãn shadow price phản thực (counterfactual twin)** $\lambda^{\text{cf}}_{z,k} = (J_{\text{twin}}(+0.5\text{ K}) - J_{\text{twin}}(-0.5\text{ K}))$ trên `380,900` mẫu `train5` giải quyết triệt để độ chính xác dấu vật lý.
- **Đối chứng mô hình trên 5-Fold LOBO & LOWO CV ([value_cv_metrics.json](file:///c:/neurips-2026-smart-buildings-planning/reports/phase5/value_cv_metrics.json)):** `EntityMLP Direct (R0)` đạt **`lamMAE = 5.30 / Sign Acc = 97.9%` (LOBO)** và **`5.40 / 98.0%` (LOWO)** — vượt trội `SplinePolyRidge` (`16.18 / 80.2%`) và `HistGBDT` (`6.94 / 97.5%`, vỡ khi ngoại suy ở `LOWO:fairbanks`), đồng thời chỉ tốn `0.264 ms` thuần NumPy.
- **Nghiệm đóng Bellman & Cổng nhiệt động lực ([hbd_value_policy.py](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_value_policy.py)):**
  $$g^*_{\text{vg}} = \frac{1}{\gamma_z}\left(\sqrt{\frac{\lambda^+_z \cdot \gamma_z \cdot \max(T_{\text{float},z} - T_{\text{sup}}, 0) \cdot (1 + \gamma_z \text{tie}_z)}{\max(c_{\text{air}}, 10^{-6})}} - 1\right) - \text{tie}_z$$
  kèm cổng cân bằng nhiệt `ema24 > 292.0 K` và ngưỡng economizer tự do `outside, supply < 295.5 K`. Kết quả `dev_full_5` đạt **`0.008342`** (`denver_6` giảm **`-5.86%`** xuống `0.002761`, 0% suy thoái ở 4 khí hậu còn lại).

![Hồ sơ shadow price 24h theo khí hậu và vị trí phòng](phase5/figures/shadow_price_profiles.png)

---

## 4. Kết quả Thực nghiệm Toàn diện (Dev, OOD Holdout & Official 30)

### 4.1. Tiến triển qua từng Phase (`8,640` bước/kịch bản)

| Tập đánh giá | `pid_water` | `hbd` (P1) | `hbd_rls_risk` (P3) | `hbd_aligned_v2` (P4) | **`hbd_value_v3` / R0 (P5–P7)** | Mức giảm tổng thể |
|---|---:|---:|---:|---:|---:|---|
| **`dev_full_5`** (`b8` holdout, `seed=72001`) | `0.06839` *(b8)* | `0.008419` | `0.008384` | `0.008376` | **`0.008342`** *(fold b8 R0)* | **`-0.91%`** vs `hbd` (`denver_6` **`-5.86%`**) |
| **OOD Holdout (8 kịch bản)** (`seed=73001`) | — | `0.007767` | — | `0.007760` (`-0.09%`) | **`0.007741`** (`hbd_value_v3`) | **`-0.34%`** vs `hbd` (`phoenix_2` **`-8.09%`**) |
| **`official_30` (30 kịch bản)** (`seed=72001`) | **`0.054141`** | — | — | — | **`0.006640`** (`hbd_value_v3`) | **`-87.74%`** vs `pid_water` |

![Controller Progression and Official 30 Heatmap](phase7/figures/official_30_and_progression.png)

### 4.2. Tổng quát hóa OOD Một Lượt (Phase 6 — 4 tòa nhà mới × 8 dải OOD)
Từ [phase6_ood_explainability_stress.md](file:///c:/neurips-2026-smart-buildings-planning/reports/phase6_ood_explainability_stress.md) (tuyệt đối **zero retuning**):
- **`hbd_value_v3`** thắng cả `hbd` lẫn `hbd_aligned_v2` trên `overall_8` (`0.007741`), trên `minneapolis_3` (`0.009997 → 0.009988`, `-0.09%`), và nổi bật trên 5 dải thời tiết chưa dùng (`0.006430 → 0.006393`, **`-0.58%`**).
- Điểm sáng OOD: `phoenix_2` (`-8.09%`), `minneapolis_4` (`-2.70%`), `minneapolis_7` (`-1.62%`), `atlanta_4` (`-0.93%`), `singapore_2` (`-0.34%`) với **`0` bước guarded** trên toàn bộ `69,120` bước.

![OOD Generalization Comparison](phase6/figures/ood_generalization_comparison.png)

---

## 5. Giải thích Mô hình, Kiểm thử Chịu lỗi & Hiệu năng Thực thi

- **Permutation Feature Importance (5 lần lặp trên `value_model_v1.json`):** Ba nhóm đặc trưng dẫn dắt mạnh nhất đối với độ dốc $\lambda_z$ là lịch chiếm dụng (`now_flag +17.641`, `is_weekday +6.505`), **quán tính khối nhiệt kết cấu (`d_mass +5.715`)**, và chân trời kinh tế–thời gian (`hours_to_start +5.055`, `elec_weight_peak_delta +3.374`).
- **Thích nghi trực tuyến & Phân hóa hình học:** Trên `ood_0503/minneapolis_4`, 2D RLS tự hội tụ `beta_ext: 0.745 → 0.822` và `beta_int: 0.886 → 0.975`; shadow price phân tách rõ vùng góc mất nhiệt (`corner = -8.917`) và vùng lõi tích nội nhiệt (`interior = +0.620`).
- **Stress Testing ([test_stress_phase6.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_stress_phase6.py)):** Bơm 5% `NaN` nhiệt độ/OAT (`182` NaN), cảm biến chiếm dụng hỏng (`[NaN, -5.0, 3.7]` — chốt cờ `sense_dead` ngay bước 10), và thiếu hoàn toàn `zone_map`/`floor_plan` đều vượt qua `3/3 PASS`.
- **Hiệu năng & Quỹ 9 giờ Kaggle (`540` phút):** Trên toàn bộ `30` kịch bản `official_30` (`259,200` bước), chi phí suy luận của `hbd_value_v3` chỉ mất trung bình **`6.30 ms/step`** (tổng **`27.23 phút`** = **`5.36%`** thời lượng chạy), cho phép toàn bộ đánh giá `official_30` chạy hết **`508.36 phút`** trên 1 CPU (dư `31.64 phút`) hoặc **`255.72 phút`** trên 2 worker.

![Explainability Feature Importance](phase6/figures/explainability_importance.png)

---

## 6. Kiểm toán Đóng gói Submission & Kiểm thử Tự động

- **Bản nộp chính:** [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) (`338,221` bytes, `nbformat=4`, thuần NumPy ngoại tuyến, kèm `LICENSE` Apache-2.0 HBD).
- **Bản nộp dự phòng:** [hbd-aligned-v2.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-aligned-v2.ipynb) (`138,546` bytes).
- **Bộ kiểm thử tự động toàn repo (`pytest tests/ -v`):** Xác nhận tính đúng đắn hình học, cân bằng đạo hàm `AlignedCostModel`, nghiệm đóng Bellman, khả năng chịu lỗi stress test, và **parity `< 1e-6` trên cả 6/6 tòa nhà** giữa mã trong notebook cô lập và mã nghiên cứu ([phase7_submission_audit.md](file:///c:/neurips-2026-smart-buildings-planning/reports/phase7_submission_audit.md)).
- **Mã nguồn chuẩn `starter-kit/`:** Giữ nguyên vẹn 100% (`git -C starter-kit status --short` trống).

---

## 7. Hướng Phát triển Tiếp theo (Future Work)
1. **Giảm độ bảo thủ vùng cực lạnh (`fairbanks`, `minneapolis_1`):** Khảo sát thêm hồi quy nhiệt động lực nước nóng (`boiler efficiency curve`) và tách nhẹ biên rủi ro cho pha gia nhiệt mùa đông mà không làm tăng vi phạm tiện nghi.
2. **Đào tạo lại Value Model trên phân phối tỏa nhiệt rộng hơn:** Bổ sung mô phỏng với phân phối `occupied_hour` lệch pha để tăng sức mạnh pre-flush ở các tòa nhà văn phòng đa múi giờ sử dụng.
