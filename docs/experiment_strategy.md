# Chiến lược thí nghiệm — HVAC policy

## Mục tiêu đánh giá

Chọn policy theo đúng metric của cuộc thi: mean absolute error của mean per-step reward theo từng scenario đối với 0, thấp hơn là tốt hơn. Vì reward không dương, có thể viết:

```text
score = mean_s(abs(total_reward_s / 8640))
```

Mỗi scenario có trọng số bằng nhau. `score_leaderboard.py`/metric là primary endpoint; per-building, per-weather, reward-component và worst-scenario tables là chẩn đoán để giải thích kết quả, không thay thế primary metric. Baseline references là `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`; `all_off` chỉ là diagnostic. `baseline_returns.json` tham chiếu kết quả full 30-day episodes và không tham gia phép tính leaderboard.

Không ghi số benchmark cho đến khi evaluator chạy thực tế. File baseline return được ship không được xem như score mới do task này đo.

## So sánh baseline

1. **Interface/smoke stage:** một scenario, khoảng 288 bước hoặc ngắn hơn để phát hiện import, shape và runtime errors. Không xếp hạng controller ở horizon này.
2. **Reference stage:** bốn baseline chính và policy candidate chạy trên cùng 30 cặp training scenarios, đủ 8.640 bước. Lưu một thư mục results độc lập cho từng run ID.
3. **Primary comparison:** cùng chính xác scenario keys, episode length, scorer version và policy config; dùng mean equal-weight trên 30 scenario. Có thể dùng `--expect 30` để bắt run thiếu scenario.
4. **Component analysis:** so tổng productivity regret, energy, carbon; xem temperature traces, occupancy, AHU pressure/flow, reheat, theo cả hot/cold regime. Phân nhóm chỉ phục vụ chẩn đoán.
5. **Winner:** dùng score trên validation split đã freeze, không dùng kết quả training/reference để tuyên bố generalization. Xác nhận finalist bằng full horizon.

`evaluate.py --steps 288` không tương thích với baseline reference 8.640. Scorer từ chối so episode length khác để tránh short-horizon bias; không tự chia một return ngắn cho 288 rồi đặt cạnh baseline return.

## Training / validation split

### A. Controller development trên 30 scenario được ship

- Đơn vị split là toàn bộ `(building, weather strip)` episode; tuyệt đối không chia timestep ngẫu nhiên vì các bước liên tiếp có autocorrelation và simulator state được truyền tiếp.
- Đánh giá transfer theo hai trục riêng: **leave-one-building-out** trên 6 building IDs để kiểm tra building transfer; **leave-one-weather-station-out** trên 5 station labels có trong training manifest để kiểm tra climate transfer. Mỗi fold giữ nguyên toàn bộ episode thuộc group holdout.
- Dùng các fold để phát hiện độ nhạy, không coi trung bình cross-validation sau nhiều vòng tune là unbiased final estimate. Ghi rõ số lần đã xem fold results.
- Tạo một final transfer check bằng building seeds độc lập (`building_0500` trở đi) kết hợp weather inputs không xuất hiện trong training manifest. Starter kit cho phép sinh building từ seed; có thể dùng Minneapolis public weather input làm trạm proxy vì không có trong manifest. Đây là proxy OOD duy nhất được ship, không phải đảm bảo đại diện cho Kaggle hidden stations.
- Các strip IDs chưa dùng trong manifest có thể dành làm validation cùng station; hiện danh sách còn lại là:

  | Station   | Strips không có trong `training_set.yaml` |
  | --------- | --------------------------------------------- |
  | Atlanta   | `atlanta_4`, `atlanta_7`                  |
  | Denver    | `denver_1`, `denver_4`                    |
  | Fairbanks | `fairbanks_3`, `fairbanks_6`              |
  | Phoenix   | `phoenix_2`, `phoenix_7`                  |
  | Singapore | `singapore_2`, `singapore_5`              |

  Dùng một tập con được chốt trước để giới hạn chi phí; không nhân tất cả building seeds × 48 weather strips nếu không có lý do và ngân sách.

### B. Supervised dynamics model

- Chia theo building ID và weather station/strip trước khi tạo window/transition rows.
- Mọi sample từ episode thuộc validation/test group chỉ ở đó; không cho các timestep cùng trajectory lọt sang train.
- Fit scaler/feature selection/target transform chỉ trên training fold. Ghi seed và group list trong manifest.
- Đánh giá ít nhất persistence baseline, Ridge/linear và một nonlinear model bằng one-step MAE/RMSE cùng free-rollout error theo horizon. Metric theo từng zone/scenario phải đi kèm metric gộp để lỗi outlier không bị che.
- Validation Minneapolis/generated-building được giữ riêng làm transfer check, không dùng để fit scaler hoặc chọn epochs.

### C. Quy tắc chống leakage

- Không đưa weather strip name, station ID, building ID, hidden scenario identifier hay file path vào policy feature.
- Cho phép dùng metadata cấu trúc mà official constructor cung cấp (zone mapping, topology, schedules, normalization); không dùng tên tòa nhà để lookup policy/weights.
- Không truy cập hidden test inputs/outputs, notebook cache hoặc leaderboard score để chọn tham số.
- Sinh split manifests có ID cụ thể và commit trước khi tuning. Nếu thay split, tạo version mới và ghi lý do.
- Không dùng heldout fold để sửa policy nhiều vòng rồi tiếp tục gọi nó “unseen”; sau tuning lặp, tạo holdout mới từ public generator khi có thể.

## Ablation matrix

Thay từng thành phần trên cùng split và cùng horizon; sau ablation đơn mới thử interaction có giả thuyết rõ.

| Nhóm            | So sánh                                                             | Câu hỏi                                                                                 |
| ---------------- | -------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Comparator       | `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, candidate | Candidate cải thiện primary metric trên scenario nào?                                 |
| Zone actuation   | Damper per-zone vs AHU-level; reheat binary vs proportional          | Điều khiển zone có giảm overshoot/comfort regret mà không tăng energy quá mức?  |
| AHU aggregation  | Mean vs max/quantile/occupancy-flow weighted demand                  | Average có bỏ sót zone outlier?                                                        |
| Fan              | Static pressure fixed vs effort/demand reset                         | Fan energy giảm mà recovery time/comfort có xấu đi không?                           |
| Air-side cooling | Supply-air temperature reset; recirculation/economizer policy        | Khi nào outdoor air tiết kiệm chiller hơn fan energy?                                 |
| Water loop       | Fixed hot-water temperature vs demand reset; pump on/off/pressure    | Có giữ capacity khi trời lạnh mà tránh loop quá nóng ở shoulder/mild conditions? |
| Switching        | Không hysteresis vs hysteresis/deadband dwell                       | Có giảm actuator chatter và energy spike?                                              |
| Temporal         | Comfort schedule only vs comfort-now/soon/trend features             | Dự báo lịch có giúp transition mà không cần nhãn calendar cụ thể?              |
| Predictive       | Rule-based vs short thermal trend vs model-based MPC                 | Prediction value có vượt model error và compute cost?                                 |
| Dynamics learner | Persistence vs Ridge/linear vs nonlinear sklearn                     | Mô hình nonlinear có generalize qua group holdout không?                              |

Với mỗi ablation: ghi hypothesis, thay đổi duy nhất, scenario/fold, metric chính, diagnostics, runtime và quyết định giữ/bỏ. Không ghi trước kết quả.

## Parameter search protocol

1. Đóng gói tham số trong một config có version. Mỗi trường có unit, range có lý do vật lý, default và actuator index source.
2. Bắt đầu bằng coarse grid nhỏ hoặc seeded random/coordinate search; chưa thêm dependency optimizer lớn.
3. Có thể dùng smoke horizon để loại lỗi/crash và đo thời gian; **không** dùng score 288 bước làm ranking cuối.
4. Xếp hạng ứng viên trên cùng frozen grouped validation scenarios ở 8.640 bước. Nếu cần giảm compute, chọn ít candidate nhưng chạy đủ episode cho finalist.
5. Khóa một config, đánh giá trên final generated-building/weather proxy một lần như gate độc lập; mọi thay đổi sau khi xem gate phải có holdout mới.
6. Lưu top candidate lẫn failed candidate; không chỉ giữ config chiến thắng.

## Cách ghi nhận và tái lập

Mỗi run lưu tối thiểu:

- `run_id`, UTC timestamp, Git commit và dirty/clean status;
- phiên bản Python và dependency lockfile/hash;
- scenario keys, split/fold version, số bước và seed;
- controller/model config đầy đủ, random seed và policy class/key;
- command line chính xác và stdout/stderr;
- `summary.json`, `reward_components.csv`, `timeseries.csv`, `ahu_log.csv` theo scenario;
- local leaderboard score và phiên bản scorer;
- runtime per step, wall time, peak memory nếu có thể đo;
- quyết định sau run: giữ, bỏ hay cần thí nghiệm nào tiếp.

Đặt run dưới `experiments/<track>/<run_id>/`; report tóm tắt dưới `reports/<track>/<run_id>.md`. Tránh ghi đè và không nhập lẫn output khác horizon. Simulator được khai báo deterministic, nên policy không ngẫu nhiên thường chỉ cần một rollout mỗi scenario; nếu search/model có random seed thì ghi seed và tái chạy finalist để xác nhận pipeline.

## Điều kiện giữ mô hình/MPC

- Model phải cải thiện held-out prediction so với persistence/linear baseline và không chỉ ở random transition split.
- MPC phải cải thiện primary full-episode score trên held-out building/weather groups so với hybrid rule policy, với runtime nằm trong budget. Nếu model không đủ chính xác hoặc optimizer tiêu tốn quá nhiều thời gian, dừng ở hybrid controller.
- GNN hoặc residual RL chỉ được nghiên cứu sau khi các kết quả cho thấy shared graph structure hoặc residual error còn có thể khai thác. Không thêm chúng chỉ để tăng độ phức tạp.
- Không đặt ngưỡng thắng dựa vào hidden score; thống nhất tolerance/compute budget trước khi chạy final holdout.

## Nguyên tắc Kaggle

Kaggle overview hiện chỉ rõ Notebook submission, Internet disabled, và giới hạn CPU/GPU notebook 9 giờ; external public data được phép. Trước Phase 8, đọc lại Rules/Code tab để xác nhận template, output contract và các giới hạn hiện hành. Local starter-kit evaluator là công cụ phát triển; không mặc định nó chính là submission interface. Local full score phải tái tạo được trước khi submit notebook.
