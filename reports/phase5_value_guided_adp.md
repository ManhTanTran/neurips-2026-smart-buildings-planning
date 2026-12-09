# Báo cáo Phase 5: Điều phối Dẫn hướng Bằng Hàm Giá trị (Value-Guided HBD / ADP + Kaggle v3)

## 1. Mục tiêu & Kết quả Chính

Phase 5 triển khai **Hướng 1 (Approximate Dynamic Programming — Value-Guided HBD)** lên trên nền Phase 3 (`Geometry Prior + 2D RLS`) và Phase 4 (`Aligned Dispatch`), giúp bộ điều khiển nhìn xa nhiều giờ để tận dụng quán tính nhiệt của kết cấu sàn/tường (`69 kJ/m²K`) mà không phá vỡ ràng buộc an toàn hay làm suy thoái bất kỳ khí hậu nào.

- **Đánh giá nhanh `dev_fast_5` (1.440 bước, `seed=72001`, holdout `fold_building_train_8.json`):**
  - Phase 4 (`hbd_aligned_full`): `0.007572`
  - Phase 5 (`hbd_value_r0`): **`0.007530`** (`denver_6`: `0.004207 → 0.003997`, **`-4.99%`**; 4 khí hậu còn lại giữ nguyên `0.000%` sai lệch).
- **Đánh giá đầy đủ 30 ngày `dev_full_5` (8.640 bước, `seed=72001`, holdout `building_train_8`):**
  - Phase 1 (`hbd` gốc): `0.008419`
  - Phase 3 (`hbd_rls_prior_risk`): `0.008384`
  - Phase 4 (`hbd_aligned_full`): `0.008376`
  - **Phase 5 (`hbd_value_r0`):** **`0.008342`** (**`-0.41%` so với Phase 4**, **`-0.91%` so với HBD gốc**; **`denver_6` giảm `-5.86%`** xuống `0.002761`, 4 khí hậu khác `0.000%` suy thoái; `guarded_steps = 0`, `sense_dead = False`, tốc độ suy luận `2.61–3.27 ms/step`).
- **Đóng gói bản nộp ngoại tuyến Kaggle v3:** [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) (`337,546` bytes, thuần NumPy không phụ thuộc `sklearn`/`torch`, vượt qua `2/2` kiểm thử cô lập trong [test_submission_v3.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v3.py)).

---

## 2. Công thức Bellman, Shadow Price Phản thực (Counterfactual) & Khắc phục Nhiễu Quan sát

### 2.1. Bài toán Bellman & Giải tích Điểm Vận hành Economizer ($g^*_{\text{vg}}$)
Với trạng thái nhiệt từng vùng và giá trị tích lũy đa bước chiết khấu $V_\theta(s_{z,k})$ ($\gamma = 0.97$, tầm nhìn 72 bước = 6 giờ), đạo hàm biên $\lambda_z = \partial V_\theta / \partial T_z$ (đơn vị `gas-W / (m²·K)`) đo lường chi phí tương lai tiết kiệm được nếu vùng $z$ mát hơn $1\text{ K}$ ở thời điểm hiện tại.

Trong [HBDValuePolicy._eval_candidates](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_value_policy.py), khi tồn tại cơ hội làm mát bằng economizer miễn phí ($\lambda^+_z > 0$, không sưởi, chưa release), tối ưu hóa chi phí Bellman theo độ mở van $g_z$ có nghiệm **dạng đóng chính xác (closed-form)**:

$$g^*_{\text{vg}} = \frac{1}{\gamma_z}\left(\sqrt{\frac{\lambda^+_z \cdot \gamma_z \cdot \max(T_{\text{float},z} - T_{\text{sup}}, 0) \cdot (1 + \gamma_z \text{tie}_z)}{\max(c_{\text{air}}, 10^{-6})}} - 1\right) - \text{tie}_z$$

Nghiệm được chặn an toàn bởi ngưỡng dưới $T'_z(g_{\text{vg}}) \ge \text{lo}_{\text{safe}} = T_{\text{comfort\_lo}} + \text{margin}_z + 0.25\text{ K}$ và trần tổng lưu lượng $20.0\text{ m}^3/\text{s}$ của mỗi AHU.

### 2.2. Tại sao Sai phân Hồi quy Quan sát Thất bại & Cách Phản thực (Counterfactual Twin) Giải quyết
Nếu chỉ học hàm giá trị $V_\theta$ trên dữ liệu quan sát thụ động rồi lấy đạo hàm $\partial V_\theta / \partial T_z$, biến nhiệt độ phòng $T_z$ bị **nhiễu đồng biến (confounding)** rất mạnh với thời tiết ngoài trời $T_{\text{out}}$ (nóng hơn $\leftrightarrow$ $T_z$ cao hơn $\leftrightarrow$ tốn điện hơn ở mọi trường hợp), dẫn tới độ chính xác dấu $\lambda_z$ chỉ đạt `24.3%–44.6%`.

Trong [collect_value_data.py](file:///c:/neurips-2026-smart-buildings-planning/research/value/collect_value_data.py), ngoài nhãn Monte Carlo `y_mc`, mỗi điểm dữ liệu (`25` kịch bản `train5`, `380,900` mẫu với nhiễu thăm dò an toàn `--explore`) còn được gán nhãn **counterfactual shadow price** $\lambda^{\text{cf}}_{z,k} = (J_{\text{twin}}(+0.5\text{ K}) - J_{\text{twin}}(-0.5\text{ K})) / 1.0$ dọc theo đúng quỹ đạo thời tiết/lịch tương lai thực tế của chính tập đó qua mô hình RC 2 nút. Nhãn thu được phản ánh chính xác bản chất vật lý trên cả 5 khí hậu (`fairbanks`: `-15.35`, `denver`: `[-25.53, +2.94]`, `phoenix`: `+3.07`, `singapore`: `+6.63 gas-W/(m²·K)`).

---

## 3. Đối chứng 3 Họ Mô hình trên 5-Fold LOBO & 5-Fold LOWO CV

Dữ liệu huấn luyện & kiểm chứng chéo chỉ sử dụng `train5` (`building_train_1, 2, 4, 5, 7`, **tuyệt đối loại trừ `building_train_8`**):

| Mô hình | Đặc điểm & Kiến trúc | LOBO `valMAE` / `R²` | LOBO `lamMAE` / `Sign` | LOWO `valMAE` / `R²` | LOWO `lamMAE` / `Sign` | Độ trễ (30 zones) |
|---|---|---:|---:|---:|---:|---:|
| `spline_poly_ridge` | Sobolev Spline + Poly Ridge | `161.0` / `0.416` | `16.18` / `80.2%` | `163.7` / `0.276` | `14.63` / `82.1%` | `0.442 ms` |
| `hist_gbdt_fd` | HistGBDT (`max_depth=6`), sai phân $J$ | `65.4` / `0.763` | `23.48` / `24.3%` | `67.2` / `0.824` | `20.87` / `28.7%` | `16.532 ms` |
| `hist_gbdt_direct` | HistGBDT học trực tiếp $\lambda^{\text{cf}}$ | `65.4` / `0.763` | `6.94` / `97.5%` | `67.2` / `0.824` | `16.42` / `97.8%` | `16.532 ms` |
| `entity_mlp_grad` | MLP `(64, 32, tanh)`, backprop $J$ | `93.8` / `0.325` | `16.09` / `35.8%` | `93.1` / `0.452` | `16.25` / `44.6%` | `0.207 ms` |
| **`entity_mlp_direct (R0)`** | **MLP học trực tiếp $\lambda^{\text{cf}}$ (R0)** | `93.8` / `0.325` | **`5.30` / `97.9%`** | `93.1` / `0.452` | **`5.40` / `98.0%`** | **`0.264 ms`** |
| `entity_mlp_direct (R1 DAgger)` | Thêm `228,540` mẫu on-policy + TD | **`61.7` / `0.531`** | `6.78` / `96.3%` | **`59.5` / `0.622`** | `6.61` / `97.7%` | `0.278 ms` |

**Phát hiện khoa học rút ra:**
1. **`EntityMLP (Direct)` vượt trội `HistGBDT` khi ngoại suy khí hậu lạ (LOWO):** Tại fold `LOWO:fairbanks`, `hist_gbdt_direct` mắc sai số cực lớn (`lamMAE = 67.75`) vì cây quyết định không ngoại suy được bên ngoài ngưỡng nhiệt độ đã gặp, trong khi hàm kích hoạt trơn `tanh` của `EntityMLP` giữ được `lamMAE = 14.76` và **`99.3%` sign accuracy** với độ trễ chỉ `0.264 ms` trên NumPy thuần!
2. **Round 0 vs Round 1 DAgger-FVI:** Chu trình DAgger-FVI kết hợp Bellman 1-step TD giúp giảm sai số dự báo hàm giá trị $V_\theta$ tới **`-34.2%` LOBO (`R²: 0.325 → 0.531`)** và **`-36.1%` LOWO (`R²: 0.452 → 0.622`)**. Tuy nhiên, nhánh dự báo $\lambda_\psi$ của Round 0 giữ độ chính xác tốt hơn (`5.30` vs `6.78`) nhờ độ phủ đồng đều `--explore` lúc sáng sớm, nên **Round 0 (`entity_mlp_direct`) được chọn theo tiêu chí CV trên `train5` làm mô hình điều khiển chính**.

![So sánh 3 họ mô hình giá trị trên LOBO & LOWO](phase5/figures/value_model_cv_comparison.png)

---

## 4. Phân tích Vật lý Shadow Price & Các Cổng An toàn Được Kiểm chứng

![Hồ sơ shadow price 24h theo khí hậu và vị trí phòng](phase5/figures/shadow_price_profiles.png)

Trong quá trình kiểm chứng từ `dev_fast_5` lên 30 ngày `dev_full_5`, ba phát hiện vật lý then chốt đã được giải quyết hoàn toàn bằng quy luật nhiệt động lực phổ quát (không dùng tên khí hậu):

1. **Điểm cân bằng nhiệt tòa nhà (`ema24 > comfort[0] - 2.0 = 292.0 K`):** Tại khí hậu mát như `atlanta_1` (`ema24 ∈ [7.5, 18.2] °C`), một số chiều ấm nhẹ tạo ra $\lambda > 0$ nhỏ nhưng tổng nhu cầu 24h vẫn là sưởi ấm; ngưỡng cân bằng `ema24 > 292 K` và setpoint `idle_low` (`5B`) triệt tiêu hoàn toàn tiền-làm-mát nhầm trước sáng lạnh.
2. **Ngưỡng nhiệt động lực dưới điểm giữa band tiện nghi (`outside, supply < comfort[1] - 1.5 = 295.5 K`):** Tại `phoenix_4` (`min OAT = 23.3°C = 296.45 K`) và `singapore_7` (`min OAT = 24.0°C`), không khí ngoài trời lúc `05–07h` ấm hơn `295.5 K` nên không thể nạp nhiệt lạnh dưới điểm giữa band `[294, 297]`. Trước khi có cổng này, `g*_vg` tiêu tốn thêm quạt (`+2.82%` trên `phoenix_4`); sau khi thêm ngưỡng `295.5 K`, `phoenix_4` và `singapore_7` về mức `0.000%` sai lệch trong khi `denver_6` (`OAT sáng = 10.6–21°C`) giữ trọn mức thắng `-5.86%`.
3. **Thay thế Cooldown Cuối ngày (`USE_VALUE_COASTING = False`) & Lưới nhanh 12 điểm:** Hạn chế thu hẹp margin bảo vệ vào `18–19h` tránh phạt tiện nghi khi mật độ người thấp, đồng thời rút gọn đánh giá `cost_off == 0` xuống 12 ứng viên thuần free-economizer giữ độ trễ `2.61–3.27 ms/step`.

---

## 5. Kết quả Ablation `dev_fast_5` & Kiểm chứng 30 ngày `dev_full_5`

### Bảng Ablation `dev_fast_5` (1.440 bước, `seed=72001`)
| Biến thể Policy | Tổng hợp MAE-to-0 | `denver_6` | Độ trễ tối đa |
|---|---:|---:|---:|
| Phase 4 (`hbd_aligned_full`) | `0.007572` | `0.004207` | `3.62 ms` |
| Phase 5 — Chỉ `5A` (`hbd_value_no_preflush` R0) | `0.00757` | `0.00419` | `4.32 ms` |
| Phase 5 — DAgger R1 (`hbd_value_dagger`) | `0.007565` | `0.004174` | `4.09 ms` |
| **Phase 5 — Full R0 (`hbd_value_r0`)** | **`0.007530`** | **`0.003997` (`-4.99%`)** | `4.43 ms` |

### Bảng Tiến triển 30 ngày `dev_full_5` (8.640 bước, `seed=72001`, `fold_building_train_8.json`)
| Kịch bản (`building_train_8`) | Phase 1 (`hbd`) | Phase 3 (`rls_risk`) | Phase 4 (`aligned`) | Phase 5 (`hbd_value_r0`) | So với Phase 4 | Thành phần Phase 5 (`c_0.6` / `e_0.2` / `cb_0.2`) |
|---|---:|---:|---:|---:|---:|---|
| `atlanta_1` | `0.004042` | `0.003997` | `0.003976` | `0.003976` | `0.00%` | `-0.0048 / -10.6408 / -23.7034` |
| `denver_6` | `0.002982` | `0.002960` | `0.002933` | **`0.002761`** | **`-5.86%`** | `-0.0319 / -19.1060 / -4.7142` |
| `fairbanks_8` | `0.020543` | `0.020501` | `0.020518` | `0.020518` | `0.00%` | `-0.3929 / -47.8788 / -129.0066` |
| `phoenix_4` | `0.009360` | `0.009297` | `0.009295` | `0.009295` | `0.00%` | `-0.0278 / -65.2751 / -15.0021` |
| `singapore_7` | `0.005170` | `0.005164` | `0.005161` | `0.005161` | `0.00%` | `-0.0132 / -36.0274 / -8.5513` |
| **Tổng hợp `dev_full_5`** | **`0.008419`** | **`0.008384`** | **`0.008376`** | **`0.008342`** | **`-0.41%`** | `guarded_steps=0`, `sense_dead=False` (`2.61–3.27 ms/step`) |

![Tiến triển MAE-to-0 trên dev_full_5 từ Phase 1 đến Phase 5](phase5/figures/phase5_dev_full_comparison.png)

---

## 6. Đóng gói & Kiểm thử Notebook Kaggle v3 (`hbd-value-v3.ipynb`)

- Thu thập bổ sung 5 kịch bản `building_train_8` (`39,000` mẫu, `guarded_steps = 0`) ghép với `train5` (`419,900` mẫu tổng) để huấn luyện mô hình triển khai 6 tòa nhà [value_model_v1.json](file:///c:/neurips-2026-smart-buildings-planning/research/models/value_model_v1.json) (`204,646` bytes).
- Script tạo notebook: [build_v3_notebook.py](file:///c:/neurips-2026-smart-buildings-planning/research/submission/build_v3_notebook.py) → xuất [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) (`337,546` bytes) kèm giấy phép Apache-2.0 (`nmindui`).
- Kiểm thử [test_submission_v3.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v3.py): **`2/2 PASSED`** (`30.26s`), chặn hoàn toàn `research.*`, `sklearn`, `torch`, chạy rollout trên `building_train_8/denver_6` và `building_train_2/fairbanks_2` với `guarded_steps == 0`, `sense_dead is False`, `< 5.0 ms/step`.

> [!NOTE]
> Khi nộp thủ công bản **v3** lên Kaggle: chọn Accelerator **None (CPU)**, **Internet Off**, gắn dataset cuộc thi, Save Version rồi Submit.

---

## 7. Bàn giao sang Phase 6 (OOD Generalization, Explainability & Stress Test)

**Phase 6** sẽ mở khóa tập holdout OOD độc lập duy nhất 1 lần (`minneapolis_1/4/7` — khí hậu có biên độ ngày đêm lớn nơi bộ Value-Guided Free Economizer của Phase 5 phát huy mạnh tương tự Denver — cùng các tòa nhà sinh mới `seed >= 500` và weather strips chưa từng dùng), kết hợp phân tích explainability $\lambda_z(t)$ và stress test toàn diện.
