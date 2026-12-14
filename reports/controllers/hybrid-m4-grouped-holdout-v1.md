# Báo cáo M4 — Grouped holdout acceptance gate

**Run ID:** `hybrid-m4-grouped-holdout-v1`  
**Trạng thái:** hoàn tất; **M4 gate PASS**.  
**Hoàn tất:** 2026-12-01 19:17:57 (giờ địa phương, UTC+7).  
**Kết quả:** P4 default có score thấp hơn `pid_water` ở cả hai cohort đã freeze. P5 selected cũng thấp hơn P4 ở cả hai cohort.

## Tiêu chí và thiết kế đã freeze

Metric chính là `abs(total_reward / 8640)`, thấp hơn là tốt hơn. Score cohort là trung bình đều trên các scenario pairs trong cohort. Gate chính được định trước: P4 default phải thấp hơn `pid_water` trong **từng** cohort; P5 so với P4 là so sánh phụ, không thay gate chính.

| Cohort | Scenario pairs | Holdout group |
|---|---:|---|
| `leave_building_group_out` | 6 | 3 building IDs mới (`building_0501`, `building_0502`, `building_0504`) × `fairbanks_3`, `phoenix_2` |
| `leave_weather_station_group_out` | 12 | Trạm Minneapolis vắng trong training manifest; 6 building IDs (`building_train_1`, `_2`, `_4`, `_5`, `_7`, `_8`) × hai strip chưa dùng (`minneapolis_2`, `minneapolis_3`) |

Đã chạy ba policy trên cùng từng cặp: `hybrid_p4_default`, config P5 đã khóa `hybrid_p5_selected` (`reheat_mode=binary`), và comparator `pid_water`. Mỗi episode chạy đủ 8.640 bước: **18 cặp × 3 policy = 54 episode**. Protocol không thay đổi sau khi run bắt đầu.

Để tránh rò rỉ từ lần kiểm tra P5 trước đó, loại `building_0500/minneapolis_1` khỏi holdout. Seed 503 cũng không dùng: generator tạo ra zone có diện tích `14.44 m²`, thấp hơn ngưỡng `20 m²`; seed 504 đã thay thế trước khi chạy episode. Không có episode nào bị chấm trên seed 503.

## Kết quả theo cohort

| Cohort | N | P4 default | P5 selected | `pid_water` | P4 cải thiện so với PID | P5 cải thiện so với P4 | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| Leave building group out | 6 | **0.05663933** | 0.05326507 | 0.06986153 | **18.93%** | 5.96% | **PASS** |
| Leave weather station group out | 12 | **0.05655744** | 0.04844235 | 0.06329480 | **10.64%** | 14.35% | **PASS** |

P4 cải thiện được tính là `(PID − P4) / PID`; mức cải thiện P5 là `(P4 − P5) / P4`. Cả hai kiểm tra gate chính đều đúng. P5 không chỉ giữ kết quả mà còn cải thiện trung bình trên hai cohort, dù đây là so sánh phụ.

## Điểm từng scenario

### Leave building group out

| Scenario | P4 default | P5 selected | `pid_water` |
|---|---:|---:|---:|
| `building_0501/fairbanks_3` | 0.07637 | 0.06864 | 0.13573 |
| `building_0501/phoenix_2` | 0.03412 | 0.03413 | 0.03177 |
| `building_0502/fairbanks_3` | 0.05783 | 0.05114 | 0.09403 |
| `building_0502/phoenix_2` | 0.05459 | 0.05459 | 0.03670 |
| `building_0504/fairbanks_3` | 0.05206 | 0.04622 | 0.07787 |
| `building_0504/phoenix_2` | 0.06487 | 0.06487 | 0.04307 |

### Leave weather station group out

| Scenario | P4 default | P5 selected | `pid_water` |
|---|---:|---:|---:|
| `building_train_1/minneapolis_2` | 0.07900 | 0.05941 | 0.07815 |
| `building_train_1/minneapolis_3` | 0.02715 | 0.02489 | 0.03375 |
| `building_train_2/minneapolis_2` | 0.06371 | 0.05360 | 0.08066 |
| `building_train_2/minneapolis_3` | 0.02620 | 0.02529 | 0.04153 |
| `building_train_4/minneapolis_2` | 0.05978 | 0.04948 | 0.06701 |
| `building_train_4/minneapolis_3` | 0.02416 | 0.02347 | 0.04607 |
| `building_train_5/minneapolis_2` | 0.09729 | 0.07881 | 0.09007 |
| `building_train_5/minneapolis_3` | 0.03322 | 0.03220 | 0.04184 |
| `building_train_7/minneapolis_2` | 0.11216 | 0.09896 | 0.11315 |
| `building_train_7/minneapolis_3` | 0.04345 | 0.04016 | 0.05360 |
| `building_train_8/minneapolis_2` | 0.08246 | 0.06603 | 0.07704 |
| `building_train_8/minneapolis_3` | 0.03011 | 0.02901 | 0.03666 |

## Diễn giải và giới hạn

- P4 thấp hơn reference ở 3/6 leave-building pairs và 9/12 leave-weather pairs. Các điểm cohort đều đạt gate, nhưng P4 không thắng ở mọi scenario: P4 thua cả ba Phoenix pairs và thua thêm `building_train_1/minneapolis_2`, `building_train_5/minneapolis_2`, `building_train_8/minneapolis_2`.
- Minneapolis-2 là strip khó hơn trong weather holdout: trung bình P4 là `0.08240` trên strip này, so với `0.03071` trên Minneapolis-3. Scenario xấu nhất của P4 là `building_train_7/minneapolis_2` (`0.11216`); P5 xấu nhất ở cùng cặp (`0.09896`).
- Kết quả cho thấy cải thiện trung bình trên các grouped holdout đã định, không chứng minh chiến thắng ở mọi building/climate, không phải kiểm tra hidden competition set và không có ý nghĩa thống kê được khẳng định từ mẫu nhỏ này. Weather holdout giữ building IDs đã thấy nhưng dùng các strip Minneapolis mới; building holdout dùng generated building IDs mới.
- P5 chỉ được đánh giá theo config đã khóa. Không dùng kết quả M4 để chỉnh tham số.

## Tính toàn vẹn run và provenance

- Manifest kết thúc ở trạng thái `complete`; **54/54 episode validated**, 0 failed, 18 scenario pairs, mỗi episode có 8.640 bước.
- Hai worker; wall-clock từ 09:41:54 đến 19:17:57 giờ địa phương (khoảng 9 giờ 36 phút). Tổng `wall_seconds` của 54 worker episode là khoảng 19.19 giờ.
- Starter kit commit: `1fb75606d12e016463fbc63de704967c5b2bf9d5`.
- Protocol SHA-256: `ea7427adb03565414385db55633b68b8a83174b5071a60f12562cfd0f298769a`.
- P5 selected config SHA-256: `ed0e8b1cbe2de1bc166f91fbc377bf0fbbee6fe0480cd66a72b04668a9cfb010`.
- P4 manifest SHA-256: `451c1c9cbedf0f987c4bfa1c5a942349a2a59d8ae39de765ca77ab32b79ae9ed`.
- M4 runner SHA-256: `116cbdd2a9e25928351bd70d4014f81fe0647ff7f91c4edde13d9fcfbdd04a48`.
- Results SHA-256: `a3869c9498d87d1999cff21aa56946967bb5f1ef99f23e6751db10f068808d28`.

Artifacts và ledger:

- Protocol: [`configs/m4-grouped-holdout-v1.yaml`](../../configs/m4-grouped-holdout-v1.yaml)
- Manifest: [`experiments/controllers/hybrid-m4-grouped-holdout-v1/manifest.json`](../../experiments/controllers/hybrid-m4-grouped-holdout-v1/manifest.json)
- Aggregate results: [`experiments/controllers/hybrid-m4-grouped-holdout-v1/results.json`](../../experiments/controllers/hybrid-m4-grouped-holdout-v1/results.json)
- Per-scenario scores and wall time: [`experiments/controllers/hybrid-m4-grouped-holdout-v1/per_scenario.csv`](../../experiments/controllers/hybrid-m4-grouped-holdout-v1/per_scenario.csv)
- Execution events: `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/events.jsonl` (ngoài kho, `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/events.jsonl`)

M4 grouped-holdout gate đã đóng với kết quả PASS. Phase 6.1 dynamics-data collection là công việc tiếp theo trong implementation plan; phase đó chưa được thực hiện trong run M4 này.
