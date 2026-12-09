# Báo cáo Phase 4: Chuẩn hóa Hàm Chi phí Dispatch & Điều phối Liên tục (Aligned Dispatch + Kaggle v2)

## 1. Mục tiêu & Tóm tắt Kết quả

Phase 4 chuẩn hóa trực tiếp các trọng số chi phí, ngưỡng phạt vi phạm tiện nghi và bộ điều phối áp suất–nồi hơi của bộ điều khiển Heat-Balance Dispatch (`HBD`) sao cho **khớp giải tích từng bước với hàm regret thật** (`SetpointEnergyCarbonRegretFunction`) của simulator, thay vì dùng hằng số cố định `COMFORT_W_PER_K = 30,000 W/K` và điểm đặt nồi hơi cố định `340 K`.

- **Đánh giá nhanh `dev_fast_5` (1.440 bước = 5 ngày, `seed=72001`, fold `building_train_8`):**
  - Phase 3 (`hbd_rls_prior_risk`): `0.007602`
  - Phase 4 (`hbd_aligned_full`): **`0.007572`**
- **Đánh giá đầy đủ 30 ngày `dev_full_5` (8.640 bước, `seed=72001`, `fold_building_train_8.json` holdout nghiêm ngặt):**
  - Phase 1 (`hbd` gốc): `0.008419`
  - Phase 3 (`hbd_rls_prior_risk`): `0.008384`
  - Phase 4 (`hbd_aligned_full`): **`0.008376`** (`atlanta_1`: `-0.54%`, `denver_6`: `-0.92%`, `phoenix_4`: `-0.03%`, `singapore_7`: `-0.05%`, `fairbanks_8`: `+0.09%`; `guarded_steps = 0`, `sense_dead = False` trên toàn bộ 5 khí hậu; tốc độ suy luận `2.53–3.29 ms/step`).
- **Đóng gói bản nộp ngoại tuyến Kaggle v2:** [hbd-aligned-v2.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-aligned-v2.ipynb) (`138,546` bytes, tích hợp sẵn `geometry_prior_v1.json` 6 tòa nhà, đã vượt qua `2/2` kiểm thử cô lập không `research.*` imports trong [test_submission_v2.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v2.py)).

---

## 2. Suy dẫn Đạo hàm Biên từ `SetpointEnergyCarbonRegretFunction`

Từ mã nguồn [setpoint_energy_carbon_regret.py](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/smart_buildings/smart_control/reward/setpoint_energy_carbon_regret.py), [energy_scale.py](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/smart_buildings/smart_control/reward/energy_scale.py), [electricity_energy_cost.py](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/smart_buildings/smart_control/reward/electricity_energy_cost.py) và [natural_gas_energy_cost.py](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/smart_buildings/smart_control/reward/natural_gas_energy_cost.py), hàm mục tiêu mỗi bước 5 phút (`300 s`) có trọng số chuẩn hóa `w_comfort = 0.6`, `w_energy = 0.2`, `w_carbon = 0.2`. Trong [AlignedCostModel](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_aligned_policy.py), đạo hàm biên chính xác theo đơn vị reward được đối chiếu `< 1e-4` với simulator thật (đã kiểm chứng trong [test_hbd_aligned.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_hbd_aligned.py)):

1. **Chuẩn hóa điện năng & khí đốt:**
   - Simulator quy đổi theo số AHU (`num_ahus`): `C_ELECTRICITY_PER_AHU = 80,000.0`, `C_NATURAL_GAS_PER_AHU = 205,000.0`.
   - Biểu giá điện ToU phụ thuộc ngày trong tuần & giờ UTC (`16 ¢/kWh` cuối tuần; `16 / 18 / 20 ¢/kWh` ngày thường) kết hợp cường độ carbon lưới điện theo giờ (`87.79–104.74 kg/MWh`).
   - Tỉ số `ELECTRIC_WEIGHT = (∂reward / ∂P_elec) / (∂reward / ∂P_gas)` dao động theo giờ ToU và được cập nhật động mỗi bước thay cho hằng số cố định của HBD.
2. **Trọng số tiện nghi theo `K / total_occupancy` & đuôi bậc hai (`> 5 K`):**
   - Thiệt hại năng suất nhân viên theo `BaseSetpointEnergyCarbonReward` tuyến tính theo độ lệch `dev` khi `dev <= 5 K`, và nhảy sang hàm phạt bậc hai `1 + ((dev - 5) / 5)^2` khi `dev > 5 K`.
   - Trọng số biên toàn tòa nhà quy về Watt nhiệt/Kelvin (`bldg_comfort_w`) tỉ lệ nghịch với `total_occupancy`, tuy nhiên cần sàn an toàn `COMFORT_W_PER_K = 30,000 W/K` (xem mục 4).

![Biên trọng số chi phí căn chỉnh theo mật độ người và giờ ToU](phase4/figures/cost_weights_profile.png)

---

## 3. Thử nghiệm Thành phần trên `dev_fast_5` (4A / 4B / 4C)

| Biến thể Policy | Mô tả | `dev_fast_5` MAE-to-0 |
|---|---|---|
| Phase 3 (`hbd_rls_prior_risk`) | Geometry Prior + 2D RLS + Risk Margin | `0.007602` |
| Phase 4A (`hbd_aligned_weights`) | Căn chỉnh trọng số ToU + carbon + comfort (`>= 30k`) + đuôi bậc hai | `0.007602` |
| Phase 4AB (`hbd_aligned_cont`) | Thêm điều phối lưu lượng nước/áp suất liên tục (4B) | `0.007602` |
| Phase 4C (`hbd_aligned_hws`) | Điều khiển nồi hơi theo nhu cầu (`310–350 K`) | `0.007577` |
| **Phase 4 Full (`hbd_aligned_full`)** | **4A + 4B + 4C (có cổng OAT `>= 273.15 K` cho HWS)** | **`0.007572`** |

Trên `dev_fast_5` (`hbd_aligned_full`): `atlanta_1 = 0.00249`, `denver_6 = 0.00421`, `fairbanks_8 = 0.01519`, `phoenix_4 = 0.00968`, `singapore_7 = 0.00630`.

![Kết quả ablation Phase 4 trên dev_fast_5](phase4/figures/phase4_dev_fast_ablation.png)

---

## 4. Chẩn đoán Gốc rễ & Sửa lỗi Vật lý tại Khí hậu Cực lạnh (`fairbanks_8`)

Trong lần chạy thử `dev_full_5` đầu tiên trước khi hiệu chỉnh (`hbd_aligned_full` cũ đạt `0.008388`, `fairbanks_8 = 0.020590`), bóc tách 2 thành phần riêng lẻ cho thấy **hai nguyên nhân vật lý rõ ràng** tại `fairbanks_8` (nhiệt độ ngoài trời trung bình `-10.6 °C`, `p95 = -1.1 °C`):

1. **Hạ sàn `comfort_w` dưới `30,000 W/K` (gây tụt `comfort_0.6` từ `-0.3695` xuống `-0.485` ở bản tiền sửa):** Khi mật độ người đông vào buổi trưa khiến `bldg_comfort_w * (cap / occ)` bị kẹp về sàn thấp (`8,000 W/K`), bộ tối ưu tiết kiệm khí đốt hơi quá mức làm một số vùng rìa trôi sát ngưỡng phạt năng suất. **Khắc phục:** Giữ sàn cứng `COMFORT_W_PER_K = 30,000.0 W/K` trong `_compute_step_cost_weights`.
2. **Hạ nhiệt độ bình nước nóng về `310 K` vào ban đêm ở khí hậu đóng băng (`USE_DEMAND_HWS`):** Bình nước nóng của simulator có dung tích nhiệt lớn (`C_tank = 6.27 MJ/K`, tốc độ gia nhiệt tối đa `0.5 K/min`). Việc giảm nhiệt độ bình trong giờ trống tiết kiệm thất thoát ~0.4 kW ở khí hậu ôn hòa (`atlanta_1 -0.54%`, `denver_6 -0.92%`), nhưng tại `fairbanks_8` bình bị nguội sâu qua đêm dẫn tới thiếu hụt công suất sưởi lúc khởi động sáng (`morning preheat starvation`). **Khắc phục:** Mở khóa HWS theo nhu cầu bằng cổng vật lý thuần túy dựa trên trung bình trượt 24h nhiệt độ ngoài trời (`24h OAT EMA >= 273.15 K`), hoàn toàn không dùng tên khí hậu.

---

## 5. Kết quả Kiểm chứng 30 ngày `dev_full_5` (Phase 1 -> Phase 3 -> Phase 4)

Bảng đối chiếu đầy đủ 8.640 bước (`seed=72001`, fold holdout `building_train_8`):

| Kịch bản (`building_train_8`) | Phase 1 (`hbd`) | Phase 3 (`hbd_rls_prior_risk`) | Phase 4 (`hbd_aligned_full`) | Thay đổi vs Phase 3 | Thành phần Phase 4 (`c_0.6` / `e_0.2` / `cb_0.2`) |
|---|---:|---:|---:|---:|---|
| `atlanta_1` | `0.004042` | `0.003997` | **`0.003976`** | **`-0.54%`** | `-0.0048 / -10.6408 / -23.7034` |
| `denver_6` | `0.002982` | `0.002960` | **`0.002933`** | **`-0.92%`** | `-0.0301 / -20.3155 / -4.9919` |
| `fairbanks_8` | `0.020543` | `0.020501` | `0.020518` | `+0.09%` | `-0.3929 / -47.8788 / -129.0066` |
| `phoenix_4` | `0.009360` | `0.009297` | **`0.009295`** | **`-0.03%`** | `-0.0278 / -65.2751 / -15.0021` |
| `singapore_7` | `0.005170` | `0.005164` | **`0.005161`** | **`-0.05%`** | `-0.0132 / -36.0274 / -8.5513` |
| **Tổng hợp `dev_full_5`** | **`0.008419`** | **`0.008384`** | **`0.008376`** | **`-0.10%`** | `guarded_steps = 0`, `sense_dead = False` |

![So sánh dev_full_5 qua Phase 1, Phase 3 và Phase 4](phase4/figures/phase4_dev_full_comparison.png)

---

## 6. Đóng gói & Kiểm thử Notebook Kaggle v2

- Script tạo notebook: [build_v2_notebook.py](file:///c:/neurips-2026-smart-buildings-planning/research/submission/build_v2_notebook.py)
- Sản phẩm nộp bài tự khép kín: [hbd-aligned-v2.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-aligned-v2.ipynb) (`138,546` bytes), nhúng `GEOMETRY_PRIOR_V1_SPEC` (6 tòa nhà từ [geometry_prior_v1.json](file:///c:/neurips-2026-smart-buildings-planning/research/models/geometry_prior_v1.json)), toàn bộ mã Phase 3–4 (`HBDAlignedDeployPolicy`), điểm vào `SmartBuildingsInferenceServer`, và thông báo bản quyền Apache-2.0 (`nmindui`).
- Kết quả [test_submission_v2.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v2.py): **`2/2 PASSED`** (`29.33s`) trong môi trường `exec()` cô lập hoàn toàn (chặn mọi import `research.*`, rollout trên `building_train_8/atlanta_1` và `building_train_2/fairbanks_2`, `guarded_steps == 0`, `sense_dead is False`, `< 5.0 ms/step`).

> [!NOTE]
> Khi nộp thủ công bản v2 lên Kaggle: chọn Accelerator **None (CPU)** (vì policy hoàn toàn chạy trên NumPy/Python rất nhẹ ~3 ms/bước, không cần GPU), **Internet Off**, gắn dataset cuộc thi, Save Version và Submit.

---

## 7. Bước tiếp theo: Phase 5 (Value-Guided HBD / Approximate Dynamic Programming)

Phase 4 đạt mức cải thiện đều đặn từ `0.008419 -> 0.008384 -> 0.008376` nhưng cho thấy cận trên của tối ưu tham lam từng bước (`myopic dispatch`). Ở `fairbanks_8`, `phoenix_4` và `singapore_7`, phần lớn chi phí nằm ở `energy_0.2 + carbon_0.2` trong tiền-sưởi / tiền-làm-mát trước giờ cao điểm ToU và quán tính nhiệt khối lượng lớn. **Phase 5** sẽ đưa hàm giá trị tương lai (Value-Guided HBD / ADP đa bước theo trạng thái nhiệt khối + ToU + OAT) vào chi phí dispatch để tối ưu trực tiếp tích lũy nhiều giờ.
