# P4 — Hybrid HVAC Controller

## Kết quả P4.5

- Run: `hybrid-p4-v1`; manifest SHA-256: `451c1c9cbedf0f987c4bfa1c5a942349a2a59d8ae39de765ca77ab32b79ae9ed`.
- Phạm vi: 30 cặp scenario đúng theo public `training_set.yaml`; 8,640 control steps/episode; 259,200 tổng control steps.
- Scorer chính thức: `mean_s |total_reward_s / 8640|`, equal-weight theo scenario; thấp hơn tốt hơn.
- Score hybrid: **0.04653**; tốt hơn baseline tham chiếu tốt nhất (pid_water, 0.05787) 19.6% theo metric này.
- So sánh này dùng 30 public training scenarios, không phải hidden test hay group holdout; không kết luận generalization ngoài tập này.

| Policy | Score trên cùng 30 scenario |
|---|---:|
| `hybrid` | **0.04653** |
| `pid_water` | 0.05787 |
| `fixed_setpoint` | 0.06708 |
| `pid` | 0.07068 |
| `bang_bang` | 0.24150 |

## Cấu hình controller đã đánh giá

`{"aggregation": "mean", "hysteresis_enabled": true, "hysteresis_off_k": 0.1, "hysteresis_on_k": 0.25, "integral_limit": 10.0, "kd": 0.1, "ki": 0.02, "kp": 0.5, "mode_switch_margin_k": 0.25, "prediction_horizon_steps": 6, "predictive_enabled": false, "reheat_full_k": 2.0, "reheat_mode": "proportional", "water_reset_full_k": 4.0, "zone_damper_full_k": 2.0}`

Policy dùng mapping theo runtime building metadata/action specification; simulator giữ nguyên.
Predictive option vẫn tắt. Ablation hai-case không đủ để chọn cấu hình thay thế; xem [báo cáo ablation](hybrid-p4-v1-ablations.md).

## Phân bố kết quả

### Theo building (chẩn đoán, không phải metric leaderboard)

| Nhóm | Số scenario | Hybrid | PID-water | PID | Fixed setpoint | Bang-bang |
|---|---:|---:|---:|---:|---:|---:|
| `building_train_1` | 5 | 0.09334 | 0.10265 | 0.08062 | 0.07274 | 0.23115 |
| `building_train_2` | 5 | 0.04325 | 0.04927 | 0.06680 | 0.09563 | 0.25118 |
| `building_train_4` | 5 | 0.02873 | 0.03632 | 0.04008 | 0.03467 | 0.20908 |
| `building_train_5` | 5 | 0.02484 | 0.04085 | 0.07799 | 0.03884 | 0.24504 |
| `building_train_7` | 5 | 0.03523 | 0.04289 | 0.06352 | 0.09146 | 0.25143 |
| `building_train_8` | 5 | 0.05381 | 0.07525 | 0.09508 | 0.06915 | 0.26109 |

### Theo weather station (chẩn đoán, không phải metric leaderboard)

| Nhóm | Số scenario | Hybrid | PID-water | PID | Fixed setpoint | Bang-bang |
|---|---:|---:|---:|---:|---:|---:|
| `atlanta` | 6 | 0.02836 | 0.03027 | 0.05062 | 0.03116 | 0.24684 |
| `denver` | 6 | 0.02376 | 0.03756 | 0.05322 | 0.07206 | 0.21501 |
| `fairbanks` | 6 | 0.09886 | 0.10112 | 0.07645 | 0.07719 | 0.21139 |
| `phoenix` | 6 | 0.04216 | 0.07557 | 0.09571 | 0.12390 | 0.25451 |
| `singapore` | 6 | 0.03953 | 0.04483 | 0.07740 | 0.03109 | 0.27973 |

### 5 scenario có score thấp nhất

| Scenario | Hybrid score | Total reward | Best baseline per scenario | Baseline score |
|---|---:|---:|---|---:|
| `building_train_1/denver_7` | 0.01269 | -109.62 | `fixed_setpoint` | 0.03052 |
| `building_train_5/phoenix_1` | 0.01526 | -131.80 | `pid_water` | 0.03301 |
| `building_train_5/fairbanks_5` | 0.01588 | -137.24 | `fixed_setpoint` | 0.01673 |
| `building_train_4/fairbanks_4` | 0.01598 | -138.08 | `fixed_setpoint` | 0.03135 |
| `building_train_4/phoenix_8` | 0.01657 | -143.14 | `fixed_setpoint` | 0.02924 |

### 5 scenario có score cao nhất

| Scenario | Hybrid score | Total reward | Best baseline per scenario | Baseline score |
|---|---:|---:|---|---:|
| `building_train_1/fairbanks_1` | 0.31845 | -2751.45 | `pid` | 0.15775 |
| `building_train_8/fairbanks_8` | 0.12619 | -1090.29 | `pid` | 0.07393 |
| `building_train_2/fairbanks_2` | 0.08479 | -732.57 | `pid` | 0.08867 |
| `building_train_1/phoenix_5` | 0.07407 | -639.98 | `fixed_setpoint` | 0.12102 |
| `building_train_8/phoenix_4` | 0.05876 | -507.68 | `pid_water` | 0.15254 |

## Thời gian chạy và dữ liệu

- Tổng worker runtime của 30 episode thành công: 6.73 giờ (24237.7 giây); episode min/median/max: 346.7/813.7/1326.5 giây.
- Lần resume cuối từ đầu invocation đến khi hoàn tất/scoring: 83.0 phút; các lần chạy trước được resume nên đây không phải toàn bộ elapsed time lịch sử.
- Kích thước output đã validation: 386,347,562 bytes.
- Chi tiết reward và baseline theo scenario: [CSV](hybrid-p4-v1-scenarios.csv).

## Lệnh tái tạo

Từ project root, chạy evaluator runner trong Python 3.12.13 environment đã ghi ở manifest:

```powershell
python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1
```

Runner resume các episode đã validated, kiểm tra đủ 30 scenario và gọi official scorer sau khi validation pass. Để dựng lại báo cáo/CSV từ artifacts đã lưu:

```powershell
python research/controllers/analyze_hybrid_full_run.py --run-dir experiments/controllers/hybrid-p4-v1 --output-dir reports/controllers
```

## Validation và nguồn

- Run status `completed`; validation `True`; 30/30 episode; không thiếu episode; validator đã kiểm tra đủ step, reward hữu hạn và tổng reward khớp CSV.
- Manifest hash đã đối chiếu; measured baseline file hash khớp manifest; official scorer xác nhận 30 scenario, score 0.04653.
- Starter kit vẫn ở commit `1fb75606d12e016463fbc63de704967c5b2bf9d5` / branch `codex/local-dev`; source hashes trước/sau run đều pass, HEAD/branch không đổi.
- Log có hai attempt kết thúc với nonzero exit trước khi ghi summary (1073807364 / 0x40010004; 3221226091 / 0xC000026B); runner không promote chúng, đã resume an toàn và cuối cùng không còn episode lỗi.
- Không đọc hidden test; không chạy training hoặc benchmark ngoài P4; không sửa simulator.

## Ablations và quyết định

Năm biến thể được đo trên hai public full-horizon case theo kế hoạch P4.4. Đây chỉ là diagnostic subset; không đủ power để xếp hạng cấu hình tổng quát. Cấu hình mặc định được giữ cho full P4.5; predictive feature không bật. Tuning/grouped validation được để ở P5.

## Trạng thái Phase 4

P4.1–P4.5 đã triển khai và benchmark trên toàn bộ 30 public scenario; implementation, ablation report, official scoring và artifact validation đều hoàn tất. Metric tổng thể tốt hơn reference tốt nhất, nhưng có nhóm station/building kém hơn reference. Phase 4 đạt mốc fixed public comparison; gate generalization trên grouped holdout chưa được chạy, nên DoD phase-level còn mở và không xem score training scenarios là holdout evidence.

Bước tiếp theo được đề xuất: P5.1 — tách tunable parameters và freeze grouped validation protocol trước khi tối ưu.
