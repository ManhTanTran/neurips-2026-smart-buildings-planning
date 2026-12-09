# Báo cáo Phase 7 — Kiểm toán Đóng gói Kaggle Submission & Xác minh 30 Kịch bản (`official_30`)

## 1. Kết quả Chấm điểm Chính thức 30 Kịch bản (`official_30`)

Chính sách vô địch đóng băng sau Phase 5 ([HBDValueDeployPolicy](file:///c:/neurips-2026-smart-buildings-planning/research/policies/hbd_value_policy.py) — `hbd_value_v3`) được đánh giá trọn vẹn trên toàn bộ **30/30 kịch bản chính thức** (`6` tòa nhà × `5` trạm khí hậu × `8,640` bước = **`259,200` bước điều khiển**, `occupancy_seed=72001`), lưu tại [hbd_value_v3_manifest.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase7/official_30/hbd_value_v3_manifest.json) và [official_30_summary.json](file:///c:/neurips-2026-smart-buildings-planning/experiments/phase7/official_30_summary.json).

### 1.1. Đầu ra chuẩn từ `starter-kit/score_leaderboard.py --expect 30`
```text
=== hbd_value_v3: LEADERBOARD SCORE = 0.00664 over 30 scenarios  (lower is better) ===

reference baselines on the same scenarios (same metric, lower is better):
  pid_water      0.05414
  fixed_setpoint 0.06592
  pid            0.06736
  bang_bang      0.22520
```

| Chỉ số tổng hợp (`official_30`, 30 kịch bản × 8,640 bước) | Giá trị thực đo |
|---|---:|
| **`hbd_value_v3` MAE-to-0** | **`0.006640`** |
| Tổng reward trên 30 kịch bản | `-1,721.021` |
| Trung bình Comfort (`0.6`) / Energy (`0.2`) / Carbon (`0.2`) | `-0.256251` / `-30.228299` / `-26.882814` |
| Mức giảm so với `pid_water` (`0.054141`) | **`-87.74%`** |
| Mức giảm so với `fixed_setpoint` (`0.065915`) | **`-89.93%`** |
| Mức giảm so với `pid` (`0.067356`) / `bang_bang` (`0.225203`) | **`-90.14%`** / **`-97.05%`** |
| Tổng `guarded_steps` trên 259,200 bước | **`0`** |
| Bất kỳ tập nào bị `sense_dead = True`? | **`False` (0/30)** |
| Độ trễ suy luận Policy trung bình / tối đa | **`6.30 ms/step`** / **`9.84 ms/step`** |

### 1.2. Phân rã theo 6 Tòa nhà & 5 Trạm khí hậu

| Tòa nhà | `nz / na` | `hbd_value_v3` MAE-to-0 | `pid_water` MAE-to-0 | Policy ms/step | Env ms/step |
|---|---:|---:|---:|---:|---:|
| `building_train_1` | `39 / 4` | `0.013324` | `0.085477` | `4.81 ms` | `80.28 ms` |
| `building_train_2` | `85 / 9` | `0.005627` | `0.047196` | `8.88 ms` | `139.44 ms` |
| `building_train_4` | `54 / 6` | `0.003893` | `0.035174` | `6.66 ms` | `108.18 ms` |
| `building_train_5` | `79 / 8` | `0.003153` | `0.045904` | `8.42 ms` | `190.34 ms` |
| `building_train_7` | `36 / 4` | `0.005472` | `0.042710` | `5.01 ms` | `51.42 ms` |
| `building_train_8` | `30 / 3` | `0.008370` | `0.068388` | `4.04 ms` | `45.05 ms` |

| Trạm khí hậu (6 kịch bản/trạm) | `hbd_value_v3` MAE-to-0 | `pid_water` MAE-to-0 | `Comfort (0.6)` TB | `Energy (0.2)` TB | `Carbon (0.2)` TB |
|---|---:|---:|---:|---:|---:|
| `denver` | **`0.003333`** | `0.037351` | `-0.089589` | `-13.992122` | `-14.712484` |
| `atlanta` | **`0.004203`** | `0.030097` | `-0.037861` | `-20.980728` | `-15.294913` |
| `singapore` | `0.005479` | `0.046647` | `-0.019733` | `-38.249409` | `-9.068535` |
| `phoenix` | `0.006440` | `0.078144` | `-0.071133` | `-43.617112` | `-11.957378` |
| `fairbanks` | `0.013744` | `0.078468` | `-1.062941` | `-34.302127` | `-83.380759` |

![Official 30 and Controller Progression](phase7/figures/official_30_and_progression.png)

*(Ghi chú minh bạch: Trên `building_train_8`, mô hình triển khai 6 tòa nhà `HBDValueDeployPolicy` đạt TB `0.008370` so với mô hình holdout `HBDValueFoldB8R0Policy` ở Phase 5 đạt `0.008342`, chênh `0.000028` do tập trọng số triển khai gộp thêm `building_train_8` sau khi khóa CV).*

---

## 2. Kiểm toán Đóng gói Notebook Kaggle Ngoại tuyến (`hbd-value-v3.ipynb`)

Notebook nộp chính [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb) được dựng lại bằng [build_v3_notebook.py](file:///c:/neurips-2026-smart-buildings-planning/research/submission/build_v3_notebook.py) (`338,221` bytes) với phần header cập nhật số liệu Phase 5–7 và danh sách fallback tìm `DATA_ROOT` động qua `/kaggle/input/*` và `/kaggle/input/competitions/*`.

### 2.1. Checklist Tuân thủ Kỹ thuật & Pháp lý
- [x] **Định dạng & Độ sạch:** `nbformat == 4`, `14` cells, **0 cell lưu output sẵn**, toàn bộ code cell phân tích cú pháp `ast.parse` hợp lệ.
- [x] **Hoàn toàn Ngoại tuyến & Thuần NumPy:** Cấm và kiểm tra không có `research.*`, `sklearn`, `torch`, `requests`, `urllib`, `http.client`. Nhúng trực tiếp hai spec JSON `GEOMETRY_PRIOR_V1_SPEC` và `VALUE_MODEL_V1_SPEC`.
- [x] **Khớp Giao diện Chấm bài:** Kế thừa `class SubmissionPolicy(HBDValueDeployPolicy, smart_buildings_inference_server.Policy)` và khởi chạy `smart_buildings_inference_server.SmartBuildingsInferenceServer(SubmissionPolicy).run(competition_data_folder=DATA_ROOT.as_posix() + '/')`.
- [x] **Giấy phép Mở (Apache-2.0):** Đính kèm đầy đủ văn bản Apache License 2.0 và ghi nhận nguồn gốc `nmindui/smartbuildingbynmindui` (Version 2) ở cell cuối notebook.
- [x] **Kiểm chứng Parity trên cả 6/6 Kiến trúc Tòa nhà ([test_phase7_submission_audit.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_phase7_submission_audit.py) + [test_submission_v3.py](file:///c:/neurips-2026-smart-buildings-planning/tests/test_submission_v3.py)):** `9/9 PASSED` (`127.32s`). Sai lệch liên tục tối đa `max |continuous_diff| < 1e-6` và khớp chính xác `discrete_action` trên cả `building_train_1, 2, 4, 5, 7, 8` với `guarded_steps == 0` và `sense_dead is False`.

### 2.2. Hồ sơ Thời gian chạy & Quỹ 9h Kaggle (`540` phút)
- Tổng thời gian thực chạy 30 kịch bản với 3 worker cục bộ: **`173.49 phút`** (`10,409.4 s`).
- Tổng thời gian cộng dồn toàn bộ worker (xấp xỉ **1 CPU tuần tự**): **`508.36 phút`** — nằm dưới trần `540 phút` (dư **`+31.64 phút`**); trên **2 worker song song** theo lịch LPT là **`255.72 phút`** (dư **`+284.28 phút`**).
- Tổng thời gian **chỉ tính riêng suy luận của `HBDValueDeployPolicy`** trên toàn bộ `259,200` bước là **`27.23 phút`** (chiếm chỉ **`5.36%`** tổng runtime; phần còn lại là bộ giải FD của simulator).

### 2.3. Hướng dẫn Nộp thủ công lên Kaggle
1. **File nộp chính:** [hbd-value-v3.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-value-v3.ipynb). **File dự phòng:** [hbd-aligned-v2.ipynb](file:///c:/neurips-2026-smart-buildings-planning/kaggle_submission/hbd-aligned-v2.ipynb) (`138,546` bytes).
2. Trên Kaggle Notebook UI:
   - **Add Input:** Gắn dataset cuộc thi *NeurIPS 2026 Smart Buildings*.
   - **Accelerator:** Chọn **`None` (CPU)** (thuần NumPy, không dùng GPU/TPU, tránh hao quota và khởi động nhanh).
   - **Internet:** **Off**.
   - Chọn **Save Version → Save & Run All**, đợi Save xong thành công rồi bấm **Submit**.

---

## 3. Hạn chế đã được ghi nhận minh bạch
1. **Rủi ro `occupancy_normalization_constant` trên môi trường chấm:** Như phát hiện ở [phase0_simulator_audit.md](file:///c:/neurips-2026-smart-buildings-planning/reports/phase0_simulator_audit.md), nếu server chấm ẩn thiết lập `env.occupancy_normalization_constant = 125.0`, kênh `num_occupants` sẽ trở thành số thực âm chuẩn hóa và `HBD._sense()` sẽ tự chốt cờ an toàn `sense_dead = True` để tránh đoán sai người rời phòng. Chính sách vẫn vận hành ổn định không rơi rụng hành động.
2. **Mùa đông rét đậm (`minneapolis_1`, `fairbanks_3`, `denver_1`):** Ở Phase 6 OOD Holdout, lớp `AlignedDispatch` tạo mức chênh `+0.12%..+0.30%` so với `hbd` gốc do biên rủi ro rộng hơn một chút khi sưởi ấm, trong khi `hbd_value_v3` giữ `0.00%` sai khác thêm so với `hbd_aligned_v2` nhờ cổng `net_cooling_regime`.
3. **Biên tính toán khi tòa cực lớn (mega-scale `nz=104..120`):** Chi phí suy luận policy vẫn cực thấp (`8.09–11.73 ms/step`, chỉ `2.1%–2.8%` tổng bước), nhưng bộ giải lưới FD của simulator sẽ tốn `286–542 ms/step` dưới profiling `tracemalloc` (tương đương tới ~1.4 GB RAM Python).
