# Phase 6 — Held-out HVAC dynamics validation

**Run:** `dynamics-p6-v1`  
**Trạng thái:** 30/30 episode đã xác thực; model validation hoàn tất.
**Thời gian train và đánh giá model:** 12.1 phút.

## 1. Thu thập transition

- Mỗi episode có 8,640 transition 5 phút; ghi observation ở hai đầu transition, action continuous/discrete thực tế, reward và provenance.
- Tổng dữ liệu: **259,200 bước** và **13,953,600 zone-transition targets** trước khi train lấy mẫu deterministic theo stride.
- Policy mixture: 15 episode `hybrid_p5_selected`, 15 episode `pid_water`. Mọi action được kiểm tra shape, giá trị hữu hạn và bounds ở từng bước.
- Coverage: 6 building groups; zone count 30–85; AHU count 3–9; 5 weather stations (atlanta, denver, fairbanks, phoenix, singapore).
- Continuous action length 71–199; discrete length 4–10.
- Grouped folds: giữ riêng `building_train_8` (5 pairs) và weather station `singapore` (6 pairs); không chia timestep của cùng scenario giữa train và validation.

## 2. Mô hình và kết quả

Target là `T(zone,t+1) − T(zone,t)` theo Kelvin. Features gồm observation hiện tại, action đã thực thi, context zone/AHU và topology counts; không đưa building/weather identity vào model. So sánh persistence, Ridge và HistGradientBoosting; scaler của Ridge chỉ fit bằng fold train.

Train lấy mẫu mỗi 12 bước (1 giờ); one-step validation lấy mỗi 6 bước (30 phút). Free rollout được ghi ở 1, 3, 6, 12 và 24 bước. Ridge alpha là 2; HistGradientBoosting dùng learning rate 0.08, 100 iterations, tối đa 31 leaf nodes và tối thiểu 50 mẫu/leaf.

### Held-out MAE (K)

| Fold | One-step persistence | One-step Ridge | One-step HGB | 6-step persistence | 6-step Ridge | 6-step HGB | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| `leave_building_group_out` | 0.48861 | 0.42191 | 0.25504 | 0.71360 | 1.47713 | 0.79528 | FAIL |
| `leave_weather_station_group_out` | 0.52026 | 0.35527 | 0.17434 | 0.47802 | 1.21790 | 0.48414 | FAIL |

### Free-rollout MAE (K), trung bình đều theo scenario

| Horizon | Persistence | Ridge | HistGradientBoosting |
|---|---:|---:|---:|
| 1 (5 phút) | 0.44322 | 0.37831 | 0.20774 |
| 3 (15 phút) | 0.96745 | 0.85808 | 0.43706 |
| 6 (30 phút) | 0.58510 | 1.33573 | 0.62557 |
| 12 (60 phút) | 0.90740 | 1.85860 | 0.91167 |
| 24 (120 phút) | 0.79303 | 2.50828 | 1.22571 |

### HGB one-step theo weather station (số scenario-fold evaluation)

| Weather | Scenario-fold | MAE (K) | RMSE (K) |
|---|---:|---:|---:|
| atlanta | 1 | 0.15854 | 0.36148 |
| denver | 1 | 0.09656 | 0.15970 |
| fairbanks | 1 | 0.53731 | 0.83758 |
| phoenix | 1 | 0.26667 | 0.39066 |
| singapore | 7 | 0.18030 | 0.33325 |

- Held-out HGB one-step khó nhất: `building_train_8/fairbanks_8` — 0.53731 K MAE.
- Held-out HGB 6-step rollout khó nhất: `building_train_8/fairbanks_8` — 1.83491 K MAE.
- Rollout replay action, weather, schedule và sensor context tương lai đã quan sát; chỉ nhiệt độ zone được hồi quy đệ quy. Đây là free-rollout diagnostics, không phải closed-loop policy rollout.

## 3. Quyết định P7

Gate định trước yêu cầu HGB thắng cả persistence lẫn Ridge về one-step MAE và six-step free-rollout MAE trên cả hai cohorts.

**P6 dynamics gate FAIL.** Dừng MPC; giữ hybrid P5 đã xác nhận và không đưa learned dynamics vào policy. P7 đóng bằng quyết định dừng có căn cứ.

Nếu gate fail, không tạo MPC candidate trên mô hình không đạt held-out gate; P7 dùng M4/P5 grouped-holdout evidence để chốt generalization và stress behavior của policy rule-based.

## 4. Provenance

- Dataset manifest SHA-256: `593eec60fb5aa8ddf51c283cc761156ced342a10cb5b5b3f963b4fa479adf542`
- Training protocol SHA-256: `e37d07ea183d3c30e38a2878370720533d7893d951baee40eb866e0ac16b2412`
- Trainer SHA-256: `5a9a90807e9f5a76944aec9f1b096f9427a7e78b0686b62e0cc269e52355fb3d`
- Metrics: `experiments/model/dynamics-p6-v1/validation_metrics.json`, `one_step_metrics.csv`, `per_zone_metrics.csv`, `rollout_metrics.csv`.
- Collection ledger: `experiments/model/dynamics-p6-v1/manifest.json`, `execution/events.jsonl`, `execution/status.json`.
