# Báo cáo Phase 1 — Khám phá Dữ liệu (EDA), Đóng băng Splits & Baseline Benchmark

**Ngày lập:** 2026-12-07  
**Script tái tạo:** [inspect_data.py](file:///c:/neurips-2026-smart-buildings-planning/research/eda/inspect_data.py), [eval_runner.py](file:///c:/neurips-2026-smart-buildings-planning/research/eval_runner.py), [plot_distributions.py](file:///c:/neurips-2026-smart-buildings-planning/research/eda/plot_distributions.py)  
**File dữ liệu gốc:** [data_inventory.json](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/data_inventory.json), [validation_folds.yaml](file:///c:/neurips-2026-smart-buildings-planning/configs/validation_folds.yaml)

---

## 1. Tổng quan Dữ liệu & Tính toàn vẹn (`starter-kit`)

Kiểm kê từ [training_set.yaml](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/smart_buildings/training_set.yaml) xác nhận toàn bộ tập huấn luyện gồm **30 kịch bản (scenario)** tạo bởi **6 tòa nhà × 5 trạm thời tiết** (mỗi tòa ghép với đúng 1 strip ở mỗi trạm, **0 cặp trùng**, **0 strip dùng lại**, đủ 4 artifact `config.gin`, `config.yaml`, `floor_plan.npy`, `zone_map.npy` ở 30/30 thư mục).

### 1.1. Đặc tính 6 Tòa nhà (`buildings/building_train_*.yaml`)

| Tòa nhà | Seed | Hình dáng & Kích thước (ft) | Số tầng | Zone `V` | AHU `K` | Người/zone | `facade_u` (W/m²K) | `envelope_cap` (MJ/m³K) | `interior_mass` (kg/m³) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `building_train_1` | 0 | composite `373 × 188` | 3 | 39 | 4 | 2 | 1.297 | 1.872 | 32.29 |
| `building_train_2` | 1 | composite `420 × 301` | 2 | 85 | 9 | 2 | 1.682 | 0.523 | 14.36 |
| `building_train_4` | 3001 | composite `430 × 211` | 3 | 54 | 6 | 1 | 1.179 | 0.426 | 23.38 |
| `building_train_5` | 4007 | composite `340 × 199` | 4 | 79 | 8 | 2 | 1.593 | 1.028 | 28.01 |
| `building_train_7` | 8 | composite `325 × 218` | 2 | 36 | 4 | 1 | 2.077 | 0.403 | 35.68 |
| `building_train_8` | 9008 | composite `318 × 198` | 2 | 30 | 3 | 2 | 1.495 | 0.960 | 11.47 |

- **Độ đa dạng cấu trúc & vật liệu:** Quy mô biến thiên gần 3× (`V` từ `30` đến `85`, `K` từ `3` đến `9`, số tầng `2–4`). Độ truyền nhiệt vỏ `facade_u` biến thiên từ `1.179` (`building_train_4`) tới `2.077 W/m²K` (`building_train_7`), nhiệt dung vỏ từ `0.403` tới `1.872 MJ/m³K`, và khối nhiệt sàn `interior_mass_cv_density` từ `11.47` (`building_train_8`, phản ứng nhanh) tới `35.68 kg/m³` (`building_train_7`, quán tính nhiệt lớn).

![Phân bố quy mô và vật liệu 6 tòa nhà](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/figures/building_materials_and_scale.png)

### 1.2. Đặc tính 48 Weather Presets (6 Trạm thời tiết năm 2023)

Mỗi trạm có 8 strip 30 ngày (`720` giờ/strip, tức `8.640` bước 5 phút). Trong `training_set.yaml`, có **30 strip** thuộc 5 trạm được dùng, còn lại **10 strip chưa dùng** của 5 trạm train (`*_4, *_7` của Atlanta; `*_1, *_4` của Denver; `*_3, *_6` của Fairbanks; `*_2, *_7` của Phoenix; `*_2, *_5` của Singapore) và toàn bộ **8 strip của `minneapolis`** (OOD proxy).

| Trạm thời tiết | Số preset (train / tổng) | Nhiệt độ năm (min / mean / max °C) | Mean các strip 30 ngày (°C) | Biên nhiệt strip (°C) | Độ ẩm TB (%) | Vai trò |
|---|---:|---:|---:|---:|---:|---|
| `fairbanks` | 6 / 8 | -42.0 / -0.91 / 28.9 | -21.41 → 18.91 | -42.0 → 28.9 | 68.6 | Train (cực lạnh) |
| `denver` | 6 / 8 | -21.1 / 11.37 / 37.2 | -0.89 → 24.18 | -18.3 → 37.2 | 48.7 | Train (ôn đới khô) |
| `atlanta` | 6 / 8 | -10.0 / 17.90 / 35.0 | 9.58 → 26.99 | -3.9 → 35.0 | 67.1 | Train (ôn hòa ẩm) |
| `phoenix` | 6 / 8 | 0.4 / 24.58 / 46.1 | 13.92 → 36.82 | 0.4 → 46.1 | 31.1 | Train (sa mạc nóng) |
| `singapore` | 6 / 8 | 22.9 / 27.97 / 34.0 | 26.90 → 28.73 | 22.9 → 34.0 | 80.5 | Train (nhiệt đới ẩm) |
| `minneapolis` | **0 / 8** | -24.4 / 8.93 / 35.0 | -8.59 → 23.13 | -24.4 → 35.0 | 62.4 | **Chỉ dùng OOD proxy** |

![Phân bố nhiệt độ ngoài trời theo 6 trạm](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/figures/weather_oat_distributions.png)

---

## 2. Mốc chuẩn 4 Baseline Chính thức (30 Scenarios × 8.640 bước)

Tính từ [baseline_returns.json](file:///c:/neurips-2026-smart-buildings-planning/starter-kit/baseline_returns.json) (seed công khai `17321`, dùng công thức MAE về `0`):

| Baseline | Toàn bộ 30 scenarios | `building_train_8` (5 scenarios) | Atlanta | Denver | Fairbanks | Phoenix | Singapore |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`pid_water`** | **0.05414** | **0.06839** | **0.03010** | **0.03735** | 0.07847 | **0.07814** | 0.04665 |
| `fixed_setpoint` | 0.06592 | 0.07310 | 0.03306 | 0.07682 | **0.07427** | 0.12021 | **0.02522** |
| `pid` | 0.06736 | 0.08993 | 0.04180 | 0.04956 | 0.07546 | 0.09499 | 0.07497 |
| `bang_bang` | 0.22520 | 0.24954 | 0.23204 | 0.18437 | 0.19988 | 0.23782 | 0.27192 |

- `pid_water` dẫn đầu tập baseline chính thức (`0.05414`), vượt trội rõ ở các vùng cần phối hợp nước nóng/economizer nhưng vẫn rất cao ở **Fairbanks (`0.07847`)** và **Phoenix (`0.07814`)**.

![So sánh 4 baseline chính thức theo trạm thời tiết](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/figures/shipped_baselines_30scenarios.png)

---

## 3. Thực đo `pid_water` vs `HeatBalanceDispatchPolicy` (HBD)

### 3.1. So sánh theo cặp 5 ngày (`dev_fast_5`, 1.440 bước, occupancy seed `72001`)

| Kịch bản (`building_train_8`) | `pid_water` MAE | `hbd` MAE | Mức giảm | `hbd` Comfort (`0.6`) | `hbd` Energy (`0.2`) | `hbd` Carbon (`0.2`) |
|---|---:|---:|---:|---:|---:|---:|
| `atlanta_1` | 0.02668 | **0.00265** | **-90.06%** | -0.0018 | -1.3389 | -2.4770 |
| `denver_6` | 0.02409 | **0.00425** | **-82.36%** | -0.0002 | -4.9658 | -1.1540 |
| `fairbanks_8` | 0.06571 | **0.01536** | **-76.63%** | -0.0180 | -5.6917 | -16.4030 |
| `phoenix_4` | 0.13853 | **0.00970** | **-92.99%** | -0.0016 | -11.3561 | -2.6171 |
| `singapore_7` | 0.08124 | **0.00630** | **-92.25%** | -0.0000 | -7.3503 | -1.7178 |
| **Trung bình 5 kịch bản** | **0.06725** | **0.00765** | **-88.62%** | — | — | — |

- Quỹ đạo `total_occupancy_sum = 19,416.0` trùng khớp chính xác (`diff = 0.0`) giữa hai policy trên mọi kịch bản; `HBD` có `guarded_steps = 0`, `sense_dead = False`.

### 3.2. Hồ sơ 30 ngày đầy đủ (`dev_full_5`, 8.640 bước, occupancy seed `72001`) của HBD nguyên bản

Chạy qua [eval_runner.py](file:///c:/neurips-2026-smart-buildings-planning/research/eval_runner.py) và kiểm tra tương thích bằng `starter-kit/score_leaderboard.py` (**MAE-to-0 = `0.00842`**, tổng wall time `794.2s` với 3 worker, tốc độ policy `1.23–1.61 ms/step`, ước lượng chạy đủ 30 scenario khoảng ~1.3–1.5 giờ với 3 worker):

| Kịch bản (`building_train_8`) | Total Reward | MAE-to-0 | Comfort (`0.6`) | Energy (`0.2`) | Carbon (`0.2`) | `00–05h` | `05–07h` | `07–12h` | `12–17h` | `17–19h` | `19–24h` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `atlanta_1` | -34.92 | **0.00404** | -0.123 | -10.628 | -24.175 | 0.45% | **57.04%** | 32.40% | 7.63% | 2.37% | 0.11% |
| `denver_6` | -25.77 | **0.00298** | -0.001 | -20.533 | -5.233 | 0.02% | 6.04% | 29.12% | **49.31%** | **15.50%** | 0.01% |
| `fairbanks_8` | -177.49 | **0.02054** | **-0.535** | -47.776 | **-129.180** | 9.85% | **39.23%** | 29.13% | 15.39% | 6.35% | 0.04% |
| `phoenix_4` | -80.87 | **0.00936** | **-0.223** | **-65.571** | -15.072 | 0.02% | **21.15%** | **34.86%** | **32.01%** | 11.97% | 0.00% |
| `singapore_7` | -44.67 | **0.00517** | -0.017 | -36.086 | -8.567 | 0.05% | 17.58% | **39.18%** | 32.41% | 10.74% | 0.04% |

*(Lưu ý: `dev_full_5` chạy trên 5/30 kịch bản với seed `72001` để làm mốc chẩn đoán, không thay thế điểm toàn cục 30 kịch bản).*

![Phân rã tổn thất 30 ngày của HBD theo thành phần và khung giờ](file:///c:/neurips-2026-smart-buildings-planning/reports/eda/figures/hbd_30day_bottlenecks.png)

### Các nút thắt chính phát hiện từ hồ sơ 30 ngày (định hướng trực tiếp cho Hướng 3 & Hướng 1):
1. **Khung khởi động sáng `05–07h` là điểm rơi comfort & năng lượng số 1:** Chiếm **57.0%** tổng tổn thất ở Atlanta, **39.2%** ở Fairbanks (`69.64` trên tổng `177.49`), **21.2%** ở Phoenix, và **96–99% toàn bộ `comfort_regret` của cả tháng** ở Fairbanks, Atlanta, Phoenix đều dồn vào khung `05–07h`!
2. **Nhiệt độ cực lạnh `fairbanks_8` chiếm gần một nửa tổng điểm (`0.02054`):** Carbon nồi hơi (`-129.18`) chiếm **72.8%** tổn thất. Ngoài ra, tỷ lệ nhận diện người rời phòng ở Fairbanks rớt xuống chỉ còn **`252 / 943` lượt (`26.7%`, `854` zone-steps được nhả)** so với `521–581 / 943` (`4,089–5,120` zone-steps) ở Atlanta/Denver/Singapore — dấu hiệu trực tiếp cho thấy `ZoneObserver` gốc nhiễu mạnh khi chênh lệch `OAT - T_zone` lớn!
3. **Nóng trưa/chiều & cuối ngày (`12–19h`):** Tại Phoenix, Singapore và Denver, **44–65% tổn thất** nằm ở khung `12–19h` (lúc điện ToU đắt nhất `20 cents/kWh` và nhiệt độ ngoài đỉnh), nơi **Direction 1 (Value-Guided Lookahead)** có thể nạp lạnh sớm vào khối nhiệt buổi sáng mát và thả trôi cuối ngày `17–19h` (hiện chiếm `15.5%` ở Denver và `12.0%` ở Phoenix).

---

## 4. Chiến lược Chia tập chống Leakage (Đã đóng băng)

Chi tiết được khóa trong [configs/validation_folds.yaml](file:///c:/neurips-2026-smart-buildings-planning/configs/validation_folds.yaml):
- **Đơn vị chia:** Toàn bộ episode `(building, weather_strip)`, **tuyệt đối không** chia ngẫu nhiên theo timestep và **loại bỏ** seed công khai `17321` (dùng `72001` cho dev/val, `73001` cho OOD).
- **Trục 1 — LOBO (Leave-One-Building-Out, 6 folds):** Đánh giá tổng quát hóa sang tòa nhà có hình học & `materials` chưa từng thấy (trọng tâm kiểm tra **Hướng 3 ML Prior**).
- **Trục 2 — LOWO (Leave-One-Weather-Station-Out, 5 folds):** Đánh giá tổng quát hóa sang trạm khí hậu chưa từng thấy (trọng tâm kiểm tra **Hướng 3 RLS** và **Hướng 1 Value Model**).
- **Sàng lọc nhanh vs Xác nhận cuối:** `dev_fast_5` (`1.440` bước) dùng để lọc lỗi nhanh; mọi quyết định chốt mô hình/policy phải chạy `8.640` bước trên `dev_full_5` và `LOBO`/`LOWO`.
- **OOD Final Holdout (`locked: true` đến Phase 6):** 4 tòa nhà sinh mới (`seed 500..503`) ghép với `minneapolis_{1,4,7}` + 5 strip chưa dùng của các trạm train, chấm **duy nhất 1 lần** bằng `8.640` bước, seed `73001`.

---

## 5. Lệnh tái tạo kết quả Phase 1

```powershell
.\.venv\Scripts\python.exe -X utf8 research/eda/inspect_data.py
.\.venv\Scripts\python.exe -X utf8 research/eval_runner.py --suite dev_fast_5 --policy smart_buildings.baselines.pid_plus:PIDWaterResetPolicy --policy-name pid_water --seed 72001 --workers 3 --out-dir experiments/phase1/dev_fast_5
.\.venv\Scripts\python.exe -X utf8 research/eval_runner.py --suite dev_fast_5 --policy research.baselines.hbd_policy:HeatBalanceDispatchPolicy --policy-name hbd --seed 72001 --workers 3 --out-dir experiments/phase1/dev_fast_5
.\.venv\Scripts\python.exe -X utf8 research/eval_runner.py --suite dev_full_5 --policy research.baselines.hbd_policy:HeatBalanceDispatchPolicy --policy-name hbd --seed 72001 --workers 3 --out-dir experiments/phase1/dev_full_5
.\.venv\Scripts\python.exe -X utf8 starter-kit\score_leaderboard.py experiments/phase1/dev_full_5 --policy hbd
.\.venv\Scripts\python.exe -X utf8 research/eda/plot_distributions.py
```
