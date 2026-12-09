---
marp: true
theme: default
paginate: true
---

# Bài tập lớn Machine Learning — NeurIPS 2026 Smart Buildings
## Geometry-Prior Adaptive Thermal Identification & Value-Guided Dispatch

- **Mục tiêu:** Xây dựng một chính sách điều khiển HVAC duy nhất (**Zero-Shot Policy**) bất biến kích thước (`V` zone, `K` AHU) và khí hậu chưa từng thấy, tối thiểu hóa **MAE-to-0** của reward (`0.6·comfort - 0.2·energy - 0.2·carbon`) trong `8,640` bước (`30` ngày).
- **Kết quả chính thức (`30` kịch bản × `8,640` bước):** `hbd_value_v3` đạt **`0.006640`** (giảm **`-87.74%`** so với `pid_water = 0.054141`, **`0` bước lỗi an toàn**).

<!-- Speaker notes: Giới thiệu bài toán Smart Buildings 2026 và điểm nổi bật nhất: một chính sách thuần NumPy tổng quát hóa đồng thời sang tòa nhà và khí hậu chưa từng thấy, đạt 0.00664 trên 30 kịch bản chính thức. -->

---

## 1. Bối cảnh, Dữ liệu & Giao thức Chống Leakage

- **Độ đa dạng cao (`30` kịch bản = `6` tòa nhà × `5` trạm khí hậu):**
  - Hình học & cấu trúc: `V = 30..85` zone, `K = 3..9` AHU, `2–4` tầng, diện tích `3,084–9,232 m²`, `facade_u = 1.18–2.08 W/m²K`.
  - Thời tiết khắc nghiệt: Từ `-42°C` (`fairbanks`) đến `+46.1°C` (`phoenix`) và ẩm cao (`singapore`).
- **Kỷ luật phân chia chống rò rỉ dữ liệu ([validation_folds.yaml](file:///c:/neurips-2026-smart-buildings-planning/configs/validation_folds.yaml)):**
  - Chia theo toàn bộ episode `(building, weather)` (tuyệt đối không chia timestep).
  - Loại trừ seed công khai `17321`; khóa 6-fold **LOBO** (tòa nhà), 5-fold **LOWO** (khí hậu) và **OOD Holdout (`seed=73001`)** chỉ mở **duy nhất 1 lần ở Phase 6**.

![Shipped Baselines Overview](eda/figures/shipped_baselines_30scenarios.png)

<!-- Speaker notes: Nhấn mạnh kích thước quan sát và hành động thay đổi động theo K và V, cùng kỷ luật chống leakage: không dùng minneapolis và không dùng tòa mới seed>=500 trong suốt quá trình phát triển. -->

---

## 2. Chẩn đoán Baseline Gốc & Hai Nút Thắt Khoa học

- Trên `dev_full_5` (`building_train_8`), `HeatBalanceDispatchPolicy` (HBD, `0.008419`) vượt xa `pid_water` (`0.06839`), nhưng bộc lộ **2 nút thắt rõ ràng**:
  1. **Khởi động sáng `05–07h` & Cực hàn (`fairbanks_8 = 0.02054`):** Sai số `ZoneObserver` gốc tăng khi chênh lệch `OAT - T_zone` lớn, kéo tỷ lệ nhận diện phòng trống rớt xuống chỉ còn `26.7%` (`252/943` lượt).
  2. **Đỉnh giá điện chiều `12–19h` (`denver_6`, `phoenix_4`):** Bộ điều phối nhìn 1 bước (myopic) bỏ lỡ cơ hội dùng free-economizer buổi sáng mát để tích lạnh vào khối nhiệt sàn (`69 kJ/m²K`).

![HBD 30-Day Bottlenecks](eda/figures/hbd_30day_bottlenecks.png)

<!-- Speaker notes: Giải thích biểu đồ phân rã theo khung giờ: 96-99% regret tiện nghi dồn vào 05-07h sáng và 44-65% chi phí năng lượng ở vùng nắng ấm dồn vào 12-19h chiều. -->

---

## 3. Kiến trúc Tổng thể: 3 Tầng ML + Tối ưu Vật lý

```text
  floor_plan / zone_map ──► [1. Geometry Prior (Ridge, 23 features)]
                                      │
  obs_t (T, OAT, flow)  ──► [2. 2D Flux-Conserving Bayesian RLS + Risk Margin]
                                      │
  (T, T_mass, OAT, ToU) ──► [3. Aligned Cost + EntityMLP Bellman Dispatch]
                                      │
                                      ▼
                        Hybrid Action (K+1 disc, 3K+2+2V cont)
```

- **Nguyên tắc thiết kế:** Giữ chặt bảo chứng vật lý và cơ chế an toàn của HBD (`OccupancySense`, cân bằng nhiệt), ghép trực giao ML vào đúng 3 điểm: **khởi tạo tham số**, **thích nghi trực tuyến**, và **giá trị bóng đa bước**.

<!-- Speaker notes: Trình bày luồng dữ liệu từ metadata và observation qua 3 tầng, nhấn mạnh tính tổng quát không phụ thuộc ID hay kích thước tòa nhà. -->

---

## 4. Tầng 1 & 2 — Geometry Prior + 2D Adaptive RLS (Phase 2–3)

- **23 đặc trưng hình học (`geometry.py`):** Sai số diện tích `< 1e-9 m²` trên 6/6 tòa nhà, tính ma trận tường chung đối xứng `shared_wall_m`.
- **Nhận dạng nhân quả bán ẩn:** Khắc phục thiên lệch nội sinh `T_next` (`cap: 4,237–4,696 J/m²K`). **Ridge** thắng 6-fold LOBO CV (`mean_nmae_5 = 0.3171` vs `hbd_default = 0.4996`).
- **2D Flux-Conserving RLS:** Giữ nhanh vòng `load`/`mode_step` theo zone để bảo toàn `OccupancySense`, học chậm toàn tòa $[\beta_{\text{ext}}, \beta_{\text{int}}]$ có neo Bayesian $\lambda H + (1-\lambda) P_0^{-1}$.
  - Sai số dự báo nhiệt độ giảm **`-17.5%`** (1-step) & **`-27.3%`** (`h=12`); `dev_full_5` giảm `0.008419 → 0.008384` (cải thiện 5/5 khí hậu).

![LOBO Prior Comparison](phase3/figures/lobo_prior_comparison.png)

<!-- Speaker notes: Nhấn mạnh phát hiện kỹ thuật quan trọng ở Phase 3: việc giữ bảo toàn thông lượng giúp RLS không phá hủy thuật toán nhận diện người rời phòng của HBD. -->

---

## 5. Tầng 3A — Aligned Cost Dispatch (Phase 4)

- Khớp giải tích `AlignedCostModel` (`sai lệch < 1e-4` với `SetpointEnergyCarbonRegretFunction`):
  - Biểu giá điện ToU động (`16/18/20 ¢/kWh`) & cường độ carbon lưới điện.
  - Phạt bậc hai khi lệch `> 5 K` + giữ sàn an toàn `COMFORT_W_PER_K >= 30,000 W/K`.
  - Lưới áp suất AHU liên tục + HWS theo nhu cầu có cổng bảo vệ khí hậu đóng băng (`24h OAT EMA >= 273.15 K`).
- **Kết quả `dev_full_5`:** `0.008384 →` **`0.008376`** (`denver_6`: `-0.92%`, `atlanta_1`: `-0.54%`, `guarded_steps = 0`).

![Aligned Dispatch dev_full Comparison](phase4/figures/phase4_dev_full_comparison.png)

<!-- Speaker notes: Giải thích vai trò chuẩn hóa hàm mục tiêu trước khi đưa mô hình học sâu giá trị vào: nếu trọng số chi phí bị lệch, lookahead sẽ tối ưu sai mục tiêu. -->

---

## 6. Tầng 3B — Value-Guided Bellman Control (Phase 5)

- **Vượt qua nhiễu đồng biến (Confounding):** Đạo hàm hồi quy thụ động chỉ đạt `24%–45%` sign accuracy; dùng **counterfactual twin** trên `380,900` mẫu `train5` đạt **`97.9%` (LOBO) & `98.0%` (LOWO)** với `EntityMLP Direct` (`0.264 ms` thuần NumPy).
- **Nghiệm đóng Bellman & Cổng nhiệt động lực:** Giải trực tiếp $g^*_{\text{vg}}$ cho lưu trữ lạnh bằng free-economizer khi `ema24 > 292.0 K` và `outside, supply < 295.5 K`.
- **Kết quả `dev_full_5`:** `0.008376 →` **`0.008342`** (`denver_6` giảm **`-5.86%`** xuống `0.002761`, 0% suy thoái ở 4 khí hậu còn lại).

![Value Model CV Comparison](phase5/figures/value_model_cv_comparison.png)

<!-- Speaker notes: Highlight khám phá lớn nhất của phần ML: HistGBDT gãy ở LOWO Fairbanks do không ngoại suy được ngoài ngưỡng nhiệt độ, trong khi MLP tanh + counterfactual shadow price giữ 98% sign accuracy. -->

---

## 7. Đánh giá OOD Holdout Một Lượt (Phase 6 — Zero Tuning)

- Mở khóa **duy nhất 1 lần**: 4 tòa nhà `composite` hoàn toàn mới (`ood_0502..ood_0505`, `nz=27..81`) × 8 dải OOD (`minneapolis_1/4/7` + 5 dải chưa dùng, `8,640` bước, `seed=73001`):

| Nhóm OOD | `hbd` (Baseline) | `hbd_aligned_v2` | **`hbd_value_v3`** | Cải thiện vs `hbd` |
|---|---:|---:|---:|---:|
| **Tổng thể 8 kịch bản** | `0.007767` | `0.007760` (`-0.09%`) | **`0.007741`** | **`-0.34%`** |
| `minneapolis` (3 dải) | `0.009997` | `0.009995` (`-0.02%`) | **`0.009988`** | **`-0.09%`** |
| 5 dải chưa dùng | `0.006430` | `0.006419` (`-0.16%`) | **`0.006393`** | **`-0.58%`** |

- Đột phá ở khí hậu ấm/dao động mạnh: **`phoenix_2` (`-8.09%`)**, **`minneapolis_4` (`-2.70%`)**, **`minneapolis_7` (`-1.62%`)**; **`0` bước guarded**.

![OOD Generalization Comparison](phase6/figures/ood_generalization_comparison.png)

<!-- Speaker notes: Nêu rõ tính trung thực khoa học: không retune sau khi thấy kết quả OOD; ghi nhận cải thiện lớn ở phoenix_2/minneapolis_4 và độ ổn định an toàn ở 3 vùng lạnh (+0.00% so với aligned_v2). -->

---

## 8. Giải thích Mô hình (Explainability): Vật lý & Kinh tế Hợp nhất

- **Permutation Importance (5 lần lặp trên `39,000` mẫu):** Yếu tố chi phối shadow price $\lambda_z$ gồm lịch chiếm dụng (`now_flag +17.641`, `is_weekday +6.505`), **quán tính khối nhiệt (`d_mass +5.715`)**, và biểu giá/thời gian (`hours_to_start +5.055`, `elec_weight_peak_delta +3.374`).
- **Hành vi trực tuyến trên `ood_0503/minneapolis_4`:**
  - `2D RLS` tự hiệu chỉnh `beta_ext: 0.745 → 0.822`, `beta_int: 0.886 → 0.975`.
  - $\lambda_z$ phân biệt vùng góc lạnh (`-8.917`) vs vùng lõi giữ nhiệt (`+0.620`).

![Explainability Importance](phase6/figures/explainability_importance.png)

<!-- Speaker notes: Giải thích tại sao mô hình không phải hộp đen: các biến quan trọng nhất khớp với vật lý nhiệt và kinh tế biểu giá điện ToU. -->

---

## 9. Kiểm thử Chịu lỗi & Hiệu năng Thực thi (Stress & Profiling)

- **3 Stress Test bơm lỗi (`3/3 PASS`):**
  1. Bơm `5% NaN` nhiệt độ/OAT (`182` NaN) → action hữu hạn `[-1, 1]`.
  2. Cảm biến người hỏng (`[NaN, -5.0, 3.7]`) → `sense_dead` chốt ngay bước 10, `released = 0`.
  3. Thiếu `zone_map`/`floor_plan` → fallback hình học trơn tru.
- **Độ trễ & RAM:** Quy mô thi đấu (`nz=27..81`) tốn **`4.40–7.19 ms/step`** (`4.2%–5.6%` overhead), RAM `274–446 MB`; mega-scale (`nz=104..120`) chỉ tốn **`8.09–11.73 ms/step`** (`< 2.8%`).

![Day-2 Lambda and Profiling](phase6/figures/ood_lambda_and_profiling.png)

<!-- Speaker notes: Nhấn mạnh policy suy luận mất dưới 12 ms ngay cả khi tòa nhà phình lên tới 120 zone và 12 AHU. -->

---

## 10. Đánh giá Chính thức 30/30 Kịch bản (`official_30`)

- Chấm trực tiếp bằng `starter-kit/score_leaderboard.py --expect 30` (`259,200` bước, `seed=72001`):

| Chính sách / Baseline | `official_30` Score (MAE-to-0) | Mức cải thiện của `hbd_value_v3` |
|---|---:|---:|
| `bang_bang` | `0.22520` | **`-97.05%`** |
| `pid` | `0.06736` | **`-90.14%`** |
| `fixed_setpoint` | `0.06592` | **`-89.93%`** |
| `pid_water` *(mạnh nhất trong baseline)* | `0.05414` | **`-87.74%`** |
| **`hbd_value_v3` (Chính sách của nhóm)** | **`0.006640`** | **`0` bước guarded / `0` lỗi `sense_dead`** |

![Official 30 and Progression](phase7/figures/official_30_and_progression.png)

<!-- Speaker notes: Điểm tổng 0.006640 trên đủ 30 kịch bản chính thức giúp giảm gần 88% tổn thất so với baseline tốt nhất pid_water. -->

---

## 11. Đóng gói Ngoại tuyến Kaggle & Quỹ 9 giờ

- **Bản nộp hoàn chỉnh:** [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) (`338,221` bytes, `nbformat=4`, không output sẵn, đính kèm giấy phép Apache-2.0 `nmindui`).
- **Thuần NumPy & Kiểm toán 6/6 tòa nhà:** Cấm hoàn toàn `research.*`, `sklearn`, `torch`, `requests`; vượt qua parity `< 1e-6` trên cả `6` tòa nhà huấn luyện (`test_phase7_submission_audit.py`: `9/9 PASS`).
- **Biên an toàn thời gian (`540` phút):** Tổng thời gian suy luận policy trên 30 kịch bản chỉ là **`27.23 phút`** (`5.36%`), tổng runtime `508.36 phút` (1 CPU, dư `31.6 phút`) hoặc `255.72 phút` (2 worker).

<!-- Speaker notes: Khẳng định mọi kiểm chứng đóng gói: cài CPU là đủ, Internet Off, sẵn sàng Submit trên Kaggle và đáp ứng dư dả trần 9 tiếng. -->

---

## 12. Kết luận & Hướng Phát triển

### Đóng góp chính
1. Thiết kế bộ điều khiển lai **Geometry Prior + 2D Flux-Conserving Bayesian RLS + Value-Guided Bellman (`EntityMLP Direct`)** tổng quát hóa zero-shot qua kích thước tòa nhà và vùng khí hậu mới.
2. Khám phá và giải quyết thành công hai bài toán cốt lõi: **thiên lệch nội sinh trong nhận dạng nhiệt** và **nhiễu đồng biến trong học hàm giá trị** bằng nhãn phản thực.
3. Đạt **`0.006640`** trên `official_30` (`-87.74%` vs `pid_water`), **`0.007741`** trên OOD Holdout (`-8.09%` trên `phoenix_2`), vượt qua stress test & kiểm toán parity 6/6 tòa nhà.

### Hướng mở rộng
- Tối ưu sâu hơn chế độ sưởi ấm vùng cực hàn (`fairbanks`, `minneapolis_1`) theo đường cong hiệu suất nồi hơi và mở rộng phân phối lịch chiếm dụng khi huấn luyện hàm giá trị.

<!-- Speaker notes: Tổng kết 3 đóng góp khoa học/kỹ thuật chính và 2 hướng phát triển mở rộng sau môn học. Cảm ơn thầy/cô và các bạn! -->
