# Báo cáo Phase 5 — Tối ưu tham số hybrid controller

**Run:** `hybrid-p5-v1`  
**Trạng thái:** seeded search, full-horizon finalist evaluation, khóa config và transfer proxy đã hoàn tất; grouped-holdout M4 sau đó đã chạy xong và PASS.  
**Kết luận chính:** cấu hình `trial-01-reheat_mode-binary` đạt score `0.04311` trên 30 public scenario pairs, tốt hơn P4 default `0.04653414` khoảng `7.36%`. Các public pairs vẫn là dữ liệu dùng khi chọn tham số, nên grouped scores trên tập đó chỉ là chẩn đoán. M4 được đóng bằng một run grouped holdout độc lập sau khi khóa config; xem [báo cáo M4](../controllers/hybrid-m4-grouped-holdout-v1.md).

Metric chính cho tất cả phép so sánh là equal-weight mean của `abs(total_reward / 8640)`. Mỗi episode cần đủ 8.640 bước; score nhỏ hơn biểu thị kết quả tốt hơn.

## Bước 1 — Đóng băng config, split và provenance

- Dùng P4 hybrid default làm baseline; starter kit được ghim tại commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`.
- Đóng băng 30 scenario pairs theo đơn vị nguyên episode, không cắt timestep: 6 building groups × 5 weather stations. Lưu 6 leave-one-building-out và 5 leave-one-weather-station-out group definitions trong split `smart-buildings-grouped-v1`.
- Search dùng seed `123`, 9 trial one-factor; mỗi trial chỉ thay một trường so với baseline. Hai screening scenarios và full horizon 8.640 bước được ghi trong config.
- Manifest ghi hash config, folds, source code, scorer, measured P4 returns và starter-kit revision để nhận diện chính xác đầu vào của run.

**Giới hạn split cần giữ rõ:** cả 30 public pairs được dùng trong finalist evaluation và selection. Vì vậy các fold được đóng băng để báo cáo chẩn đoán theo building/weather, nhưng điểm nhóm dưới đây không phải điểm out-of-fold hay holdout độc lập. Transfer proxy ở Bước 6 mới là kiểm tra độc lập sau khi khóa config.

## Bước 2 — Search có seed và screening đủ horizon

Chín cấu hình được sinh bằng seeded one-factor random search. Mỗi cấu hình chạy trên `building_train_1/fairbanks_1` và `building_train_2/phoenix_6`, đủ 8.640 bước/scenario. Tổng cộng 18 screening episodes; P4 default trên đúng hai scenario có score `0.18206066`.

| Hạng | Trial | Tham số thay đổi | Screen score |
|---:|---|---|---:|
| 1 | `trial-01-reheat_mode-binary` | `reheat_mode = binary` | 0.15716 |
| 2 | `trial-06-zone_damper_full_k-2p5` | `zone_damper_full_k = 2.5` | 0.16152 |
| 3 | `trial-08-reheat_full_k-1p5` | `reheat_full_k = 1.5` | 0.16427 |
| 4 | `trial-02-ki-0p03` | `ki = 0.03` | 0.17272 |
| 5 | `trial-04-aggregation-p90` | `aggregation = p90` | 0.17783 |
| 6 | `trial-09-kp-0p35` | `kp = 0.35` | 0.17874 |
| 7 | `trial-05-kd-0p05` | `kd = 0.05` | 0.17905 |
| 8 | `trial-03-water_reset_full_k-3p0` | `water_reset_full_k = 3.0` | 0.18062 |
| 9 | `trial-07-hysteresis_on_k-0p3` | `hysteresis_on_k = 0.3` | 0.18097 |

Screening là bước xếp hạng ứng viên, không phải kết luận cuối. Hai trial đầu được đưa sang đánh giá toàn bộ 30 scenario pairs.

## Bước 3 — Chạy full horizon cho hai finalist

Mỗi finalist chạy đủ 30 scenario pairs × 8.640 bước, tổng cộng 60 finalist episodes. Cả hai đều được official `score_leaderboard.py` chấm trên 30 scenario.

| Cấu hình | Score 30 pairs | So với P4 default | Thay đổi |
|---|---:|---:|---:|
| P4 default | 0.04653414 | — | — |
| `trial-01-reheat_mode-binary` | **0.04311** | −0.00342464 | **tốt hơn 7.36%** |
| `trial-06-zone_damper_full_k-2p5` | 0.04457 | −0.00196485 | tốt hơn 4.22% |

Trong hai finalist, `reheat_mode=binary` thấp hơn phương án damper `2.5 K` khoảng `3.28%`. Đây là cải thiện trên bộ 30 public pairs dùng trong quy trình chọn tham số, không phải bằng chứng rằng nó thắng trên mọi building hoặc climate.

### Điểm nhóm để chẩn đoán

Các điểm dưới đây được tổng hợp trên cùng 30 scenario pairs sau khi chọn finalist; dùng để thấy nhóm khó, không dùng như kết quả holdout.

| Nhóm | `reheat_mode=binary` | `zone_damper_full_k=2.5` |
|---|---:|---:|
| `building_train_1` | 0.08330 | 0.08528 |
| `building_train_2` | 0.03962 | 0.04094 |
| `building_train_4` | 0.02848 | 0.03027 |
| `building_train_5` | 0.02512 | 0.02523 |
| `building_train_7` | 0.03457 | 0.03519 |
| `building_train_8` | 0.04757 | 0.05050 |
| `atlanta` | 0.02811 | 0.02918 |
| `denver` | 0.02346 | 0.02365 |
| `fairbanks` | 0.08219 | 0.08597 |
| `phoenix` | 0.04226 | 0.04280 |
| `singapore` | 0.03953 | 0.04125 |

`fairbanks` là weather group khó nhất ở cả hai finalist. Scenario xấu nhất của cấu hình được chọn là `building_train_1/fairbanks_1`, score `0.26866`; do đó score trung bình tốt hơn không loại bỏ tail risk.

## Bước 4 — Chọn và khóa tham số

Theo quy tắc đã định trước — chọn official score thấp nhất, và chỉ nhận nếu tốt hơn P4 default — khóa `trial-01-reheat_mode-binary`. So với P4, chỉ một tham số thay đổi:

- `reheat_mode`: `proportional` → `binary`.
- Các PID gains, damper/reheat/water-reset scales, aggregation, hysteresis và predictive settings giữ nguyên.
- Trong policy hiện tại, chế độ proportional scale phần reheat theo heating error và `reheat_full_k`; chế độ binary đặt reheat fraction lên 1.0 khi zone có heating error dương. Việc đổi mode do đó thay cách phát lệnh reheat, không chỉnh gains PID.

Config đóng băng nằm tại [`configs/controllers/hybrid-p5-v1-selected.yaml`](../../configs/controllers/hybrid-p5-v1-selected.yaml). Đây là config đã chọn cùng metadata selection và transfer; hash config controller là `e1226241c67cdaeaa56fbb37e57659a09a083a6f37cef7ec089201a859a6cd2d`.

## Bước 5 — Kiểm tra chuyển giao sau khi khóa config

Chạy một proxy được tạo độc lập với search: building seed `500` (`building_0500`) kết hợp weather `minneapolis_1`, đủ 8.640 bước. Weather này không nằm trong training manifest. Config đã được khóa trước lượt chạy và kết quả không được đưa ngược vào tuning.

- Score quan sát được: `0.15956192`.
- Trạng thái validator: `validated`; đủ 8.640 bước.
- Thời gian wall time ghi trong status: `2,441.65 giây` (khoảng 40.7 phút).
- Transfer status xác nhận `selection_locked_before_transfer=true` và `used_for_tuning=false`.

Đây là một quan sát trên cặp building/weather mới, không có P4 default chạy đối chứng trên đúng scenario này. Vì vậy không thể kết luận mức cải thiện transfer, và một cặp đơn không đủ đại diện cho tổng quát hóa rộng.

## Bước 6 — Kết quả thực thi và tái lập

- Tổng ledger có **79/79 episode `validated`**, tất cả đủ 8.640 bước: 18 screening + 60 finalist + 1 transfer; không có episode thiếu bước hoặc status lỗi.
- Hai official scorer outputs, từng scenario results, grouped summaries, event log và command/provenance được lưu dưới `experiments/tuning/hybrid-p5-v1/`.
- Trial ledger ở `trials.jsonl` và `trials.csv`; run config ở `configs/controllers/hybrid-p5-v1.yaml`; định nghĩa folds ở `configs/validation_folds_v1.yaml` và hash sidecar.
- Kiểm tra tự động đã chạy trong quá trình triển khai: 4 test P5 mới, 42 test hybrid policy/features của starter kit, và `py_compile` cho runner. Sau các cập nhật orchestration/Windows path cuối cùng, integration workflow đã chạy thành công với đủ 79 status hợp lệ, gồm transfer generated scenario.
- Sau khi run kết thúc, hai CLI được cấu hình stdout/stderr UTF-8 để lệnh in tiếng Việt hoạt động trên console Windows mặc định; `--help` của cả hai chạy được không cần `-X utf8`. Thay đổi chỉ ảnh hưởng encoding hiển thị, được ghi riêng trong manifest và không thuộc source revision đã tạo kết quả mô phỏng.
- Không sửa policy P4 hoặc simulator; runner chỉ chuẩn hóa dấu phân cách đường dẫn trong Gin config do generator tạo trên Windows.

## Kết luận và bước tiếp theo

Phase 5 đã tạo quy trình seeded có ledger/provenance, chọn config `reheat_mode=binary` tốt hơn P4 trên public pairs, khóa config và hoàn tất transfer proxy. Kết quả public-set đó không tự chứng minh generalization.

Grouped-holdout M4 đã hoàn tất với 54/54 episode đủ horizon, không lỗi. P4 đạt gate chính: score `0.05664` so với `0.06986` của `pid_water` trên leave-building holdout (tốt hơn `18.93%`) và `0.05656` so với `0.06329` trên leave-weather holdout (tốt hơn `10.64%`). P5 selected thấp hơn P4 ở cả hai cohort. Chi tiết từng scenario, provenance và giới hạn nằm trong [báo cáo M4](../controllers/hybrid-m4-grouped-holdout-v1.md).

M4 không cho thấy controller thắng ở mọi cặp, nhưng acceptance gate theo cohort đã pass. Bước kế tiếp trong plan là P6.1: thu thập transition data theo split giữ nguyên; M4 không điều chỉnh config P5.
