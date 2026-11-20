# Lộ trình triển khai — Smart Buildings HVAC Policy

**Trạng thái:** chỉ lập kế hoạch; chưa bắt đầu Phase 1.  
**Nguyên tắc làm việc:** thực hiện đúng một task tại một thời điểm. Sau mỗi task sẽ báo thay đổi, lệnh/test đã chạy, kết quả và cập nhật checklist; dừng trước task kế tiếp để chờ chỉ dẫn. Không commit/push, không cài dependency lớn và không sửa file ngoài phạm vi task hiện tại nếu chưa được yêu cầu.

## Mục tiêu và quyết định thiết kế ban đầu

> Xây dựng một Python policy dùng được cho building/weather chưa gặp, điều khiển AHU, VAV và hot-water system, giảm metric Kaggle bằng cách cân bằng comfort, energy và carbon. Bắt đầu từ policy điều khiển giải thích được và đo được; chỉ thêm dynamics model, MPC, GNN hoặc residual RL nếu validation cho thấy lợi ích đủ lớn.

- Tương thích contract `Policy(building_meta_data, action_spec)` / `get_action(obs)` của starter kit.
- Mọi feature/index/action phải dựa vào metadata và action spec, không hardcode số zone/AHU hoặc offset vector.
- Tôn trọng normalized bounds và giới hạn simulator; ghi riêng continuous/discrete action.
- Chia split theo scenario/building/weather, không chia ngẫu nhiên timestep.
- Không lấy nhãn hay dữ liệu từ hidden evaluation. Không chọn policy bằng hidden leaderboard.
- Mỗi điểm số cuối cùng phải dùng đủ 8.640 bước; rollout ngắn chỉ để kiểm tra giao diện/runtime.
- Giữ research artifacts tách khỏi policy gọn dùng trong notebook submission.

## Task map và thứ tự phụ thuộc

```text
P1 EDA ──> P2 baselines ──> P3 features ──> P4 hybrid controller ──> P5 tuning
                                            │                         │
                                            └───────────────> P6 dynamics model
                                                                  │
                                                       P7 MPC/generalization
                                                                  │
                                                              P8 submission
```

P6 có thể chạy song song về mặt nghiên cứu sau P3, nhưng không nên chặn baseline/hybrid rule-based. P7 chỉ tiến khi P6 có held-out prediction value. P8 chỉ đóng gói policy đã chọn sau khi P2–P7 có kết quả đủ dùng.

## Các milestone

- **M0 — Planning complete:** ba tài liệu kế hoạch có mặt; không đổi source. ✅
- **M1 — Interface and EDA frozen:** report dữ liệu, mapping observation/action, figures tái tạo được.
- **M2 — Baseline benchmark:** reference policies chạy đủ horizon và lưu artifacts có provenance.
- **M3 — Dynamic feature layer:** feature extractor tổng quát, unit tests qua building nhỏ/lớn.
- **M4 — Hybrid policy:** controller AHU/VAV/HWS có interface ổn định và benchmark được.
- **M5 — Parameter selection:** cấu hình tốt nhất được chọn bằng split cố định, có ablation.
- **M6 — Dynamics decision:** có quyết định dựa trên held-out metrics về model/MPC; có thể dừng ở rule-based nếu không cải thiện.
- **M7 — Submission ready:** notebook đáp ứng interface và runtime Kaggle, tái tạo local score.

## Checklist tiến độ

- [x] Kiểm toán repository chính thức và ghi rõ workspace không có checkout.
- [x] Tạo roadmap và chiến lược thí nghiệm.
- [ ] P1 — Data Exploration & EDA.
- [ ] P2 — Baseline Benchmarking.
- [ ] P3 — Feature Engineering.
- [ ] P4 — Hybrid HVAC Controller.
- [ ] P5 — Parameter Optimization.
- [ ] P6 — ML Dynamics Modeling.
- [ ] P7 — MPC & Generalization.
- [ ] P8 — Kaggle Submission.

---

## Phase 1 — Data Exploration & EDA

1. **Mục tiêu:** lập bản đồ dữ liệu, trường observation, normalization, topology AHU–zone, action và phân bố climate/building; lưu report có thể tái tạo.
2. **Kiến thức nền:** YAML/CSV/NumPy, pandas/matplotlib, nhiệt động HVAC cơ bản, simulator metadata.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P1.1 | Tạo inventory script đọc `training_set.yaml`, building YAML, weather presets/CSV và scenario artifacts; kiểm tra thiếu file, duplicate pair, strip reuse, số liệu schema. | `research/eda/inspect_data.py`; JSON/Markdown inventory; count khớp 6 building, 30 scenario, 5 station label trong manifest. | Repo starter kit khả dụng |
   | P1.2 | Dùng `run_environment.py` và metadata runtime cho ít nhất building ít zone và nhiều zone; xuất `observation_field_names`, `action_spec`, normalization/action ranges, zone-to-AHU map. | `reports/eda/interface_inventory.json` và bảng trong report; action shapes khớp metadata và công thức `3K+2+2V`, `K+1`. | P1.1 |
   | P1.3 | Phân tích floor plan/zone map, số zone theo AHU, vật liệu, lịch và weather windows; vẽ phân bố OAT, humidity, setpoint, zones/AHU, số tầng/diện tích. | `research/eda/plot_distributions.py`, PNG/SVG dưới `reports/eda/figures/`; mỗi biểu đồ có title, unit, source. | P1.1–P1.2 |
   | P1.4 | Đóng gói report EDA với phương pháp, nguồn, giới hạn, câu hỏi còn mở và lệnh tái tạo. | `reports/eda/report.md`; chạy lại script tạo cùng schema/statistics (sai số float được ghi). | P1.1–P1.3 |

4. **Files cần đọc:** `README.md`, `training_set.yaml`, `buildings/*.yaml`, `weather/*.yaml`, `weather/csv/*.csv`, `training_scenarios/*/*/{config.gin,config.yaml}`, `.npy` floor/zone maps, `run_environment.py`, `evaluate.py`, `scenario_generator.py`, `environment.py`, normalizers và transfer policy.
5. **Files tạo/sửa:** tạo `research/eda/inspect_data.py`, `research/eda/plot_distributions.py`, `reports/eda/report.md`, `reports/eda/interface_inventory.json`, `reports/eda/figures/*`; chưa sửa simulator/baseline.
6. **Lệnh dự kiến:**

   ```bash
   python -m smart_buildings.run_environment --building building_train_1 --weather fairbanks_1 --steps 10
   python -m smart_buildings.run_environment --building building_train_2 --weather phoenix_6 --steps 10
   python research/eda/inspect_data.py
   python research/eda/plot_distributions.py
   ```

7. **Output:** data dictionary, bảng shape/runtime bounds, mapping topology, đồ thị có đơn vị, report EDA.
8. **Test plan:** kiểm tra schema/count/duplicate; cross-check manifest với directory; đối chiếu action spec với công thức; kiểm tra mỗi VAV gắn đúng zone/AHU; đảm bảo CSV timestamp và numeric columns parse được; dựng figures headless để tái lập.
9. **Definition of Done:** mọi số liệu trong report truy được về file/script; không có building-specific offsets; hai building có kích thước khác nhau được kiểm tra runtime; command tái tạo report thành công; uncertainties được ghi thay vì đoán.
10. **Dependencies:** cần starter-kit checkout trong workspace và Python environment tương thích. Workspace hiện trống nên prerequisite này cần được xử lý khi mở task triển khai đầu tiên.
11. **Risks/common mistakes:** coi training manifest là cross product; dùng nhầm `minneapolis` như training climate; nhầm timezone của schedule; dùng sensor normalized như Kelvin; đọc file `.npy` sai trục; chạy full rollout khi chỉ cần inspect; ghi observation shape của một building thành hằng số toàn cục.
12. **Effort:** Medium.

## Phase 2 — Baseline Benchmarking

1. **Mục tiêu:** tái lập benchmark policy có sẵn trên cùng 30 scenario và tách điểm số tổng khỏi phân tích nguyên nhân.
2. **Kiến thức nền:** evaluator, reward decomposition, deterministic simulation, quản lý output/artifact.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P2.1 | Chọn run ID cố định; ghi commit, Python/dependency versions, danh sách scenario, horizon và commands. | `experiments/baselines/<run_id>/manifest.json`; kiểm tra command/config đầy đủ. | M1 |
   | P2.2 | Chạy `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, `transfer` trên đủ training scenarios ở 8.640 bước; chạy `all_off` riêng nếu cần diagnostic. | Mỗi scenario/policy có `summary.json`, time series, reward components và AHU log; xác nhận 30 × 8.640. | P2.1 |
   | P2.3 | Tính metric leaderboard theo scorer; đọc reward components và phân rã theo building/weather để xác định cold/hot failure mode. | Bảng score thực đo và diagnostic tables/plots; diagnostic nhóm không thay metric chính. | P2.2 |
   | P2.4 | Lưu baseline manifest và report; so sánh reference outputs với `baseline_returns.json`, điều tra sai khác. | `reports/baselines/<run_id>.md`; score có thể tái tạo từ result tree. | P2.2–P2.3 |

4. **Files cần đọc:** `evaluate.py`, `SimulationTracker` trong simulator/utils, baseline classes, reward implementation, `score_leaderboard.py`, `baseline_returns.json`, `check_scales.py`.
5. **Files tạo/sửa:** output dưới `experiments/baselines/<run_id>/`; `reports/baselines/<run_id>.md`; không sửa baseline code trong task benchmarking.
6. **Lệnh dự kiến:**

   ```bash
   python -m smart_buildings.evaluate --policies bang_bang fixed_setpoint pid pid_water transfer --results-dir experiments/baselines/<run_id>
   python score_leaderboard.py experiments/baselines/<run_id> --policy pid_water --expect 30
   python -m smart_buildings.evaluate --policies all_off --results-dir experiments/baselines/<run_id>_all_off
   ```

7. **Output:** local reference score (chỉ ghi sau khi chạy), reward component totals, per-scenario performance và failure analysis.
8. **Test plan:** smoke test một scenario/horizon trước; kiểm tra summary có `total_steps=8640`; verify mỗi baseline có đủ 30 keys; chạy scorer với `--expect 30`; so sánh với file reference bằng cùng công thức và không trộn horizon.
9. **Definition of Done:** đủ 30 scenario cho từng controller; score được scorer chấp nhận ở horizon chuẩn; reproducibility manifest có commit/config/command; diagnostic không bị gọi nhầm là leaderboard metric.
10. **Dependencies:** M1; simulator environment đã cài theo lockfile.
11. **Risks/common mistakes:** chỉ chạy 288 bước rồi so return; scorer cảnh báo scenario thiếu nhưng partial score bị xem là final; nhầm `all_off` là baseline chính; tracker/video tốn RAM/disk; overwrite result tree hoặc lẫn run cũ.
12. **Effort:** High (30 scenario × nhiều controller × episode đầy đủ).

## Phase 3 — Feature Engineering

1. **Mục tiêu:** chuyển flat observation thành feature có tên, đơn vị và cấu trúc AHU/zone rõ ràng cho policy tổng quát.
2. **Kiến thức nền:** vectorization NumPy, index maps, normalization, lỗi nhiệt độ có dấu và topology HVAC.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P3.1 | Tạo schema accessor ánh xạ `observation_field_names` sang index; xác thực field bắt buộc và xử lý field optional/missing. | `smart_buildings/baselines/policy_features.py`; unit tests cho field map. | M1 |
   | P3.2 | Tạo per-zone heat/cool error theo setpoint hiện hành; giữ cả giá trị normalized lẫn Kelvin rõ tên; tính deadband/distance và occupancy/comfort urgency nếu có. | Unit-tested zone feature vector; conversion lấy normalization metadata. | P3.1 |
   | P3.3 | Aggregate demand per AHU theo `ahu_zone_assignments`; thử mean, max, quantile, weighted mean nếu weight có nguồn đáng tin (occupancy/airflow/area). | Feature aggregator có output kích thước `K`, không phụ thuộc số zone cố định. | P3.1–P3.2 |
   | P3.4 | Trích temporal cyclic features, `comfort_mode_now/soon`, OAT và xu hướng dựa trên observation history policy-state (nếu cần). | Feature temporal class có kiểm tra lịch/timezone. | P3.1 |
   | P3.5 | Thêm test building nhỏ/lớn và mapping VAV/AHU; kiểm tra không có unassigned action slot. | `smart_buildings/baselines/policy_features_test.py`. | P3.1–P3.4 |

4. **Files cần đọc:** `evaluate.py` metadata builders, transfer/PID index mapping, `environment.py`, observation normalizer, schedule, scenario configurations.
5. **Files tạo/sửa:** tạo `smart_buildings/baselines/policy_features.py` và `policy_features_test.py`; không đặt nghiên cứu offline trong module submission.
6. **Lệnh dự kiến:** `pytest smart_buildings/baselines/policy_features_test.py`.
7. **Output:** feature API xác định, dynamic topology maps, test fixtures cho vài kích thước building.
8. **Test plan:** mapping tên/index; z-score ↔ physical conversion; positive/negative zone error; feature shape thay đổi K/V; mapping AHU–zone đúng; missing optional fields không crash; NaN/Inf policy được xử lý rõ.
9. **Definition of Done:** feature layer không hardcode ID/offset; unit tests chạy; output giữ đúng units; tương thích normalized observation của simulator.
10. **Dependencies:** P1.2; benchmark P2 giúp chọn feature usefulness nhưng không bắt buộc cho mapping ban đầu.
11. **Risks/common mistakes:** đánh đồng global comfort band với per-zone setpoint; dùng mean khiến zone outlier bị bỏ sót; normalize lại feature đã z-score; giả định số feature time cố định; zone assignments có room IDs nhưng action map có VAV IDs.
12. **Effort:** Medium.

## Phase 4 — Hybrid HVAC Controller

1. **Mục tiêu:** tạo controller phân cấp giải thích được, phối hợp AHU, VAV và hot-water system; lấy baseline tốt nhất đo được làm mốc.
2. **Kiến thức nền:** deadband/hysteresis, AHU supply-air mixing, fan/pressure/flow, VAV reheat, pump/boiler, reward trade-off.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P4.1 | Thiết kế mode/signal contract (heating, cooling, idle) per AHU; tạo policy class mới, giữ `transfer` làm template gốc. | Policy skeleton đăng ký được trong `POLICY_MAP`; đúng dtype/shape. | P3 |
   | P4.2 | Thực hiện AHU layer: run command, supply-air temperature, static pressure, recirculation theo aggregated zone error và outdoor condition. | Action map ghi qua metadata; không ghi slot ngoài range. | P4.1 |
   | P4.3 | Thực hiện VAV layer: damper theo zone demand, reheat theo heating shortfall; HWS run/temp/pressure chỉ cấp capacity cần cho reheat demand. | Mỗi zone có lệnh độc lập; no-demand zone không bị full reheat mặc định. | P4.1–P4.2 |
   | P4.4 | Ablate binary/proportional reheat, AHU demand aggregation và hysteresis; khảo sát predictive nhẹ từ temperature trend/comfort-soon, không đọc tương lai. | Ablation table; chỉ giữ dự báo nếu có cải thiện ở validation P5. | P4.2–P4.3 |
   | P4.5 | So sánh controller với bốn baseline/reference set theo cùng metric và full horizon. | Policy test và benchmark report. | P2–P4.4 |

4. **Files cần đọc:** `pid.py`, `pid_plus.py`, `bang_bang.py`, `transfer_policy.py`, action constraints, HVAC simulator `air_handler.py`, `vav.py`, `hot_water_system.py`, `boiler.py`, reward code.
5. **Files tạo/sửa:** dự kiến tạo `smart_buildings/baselines/hybrid_policy.py` và `hybrid_policy_test.py`; chỉ sửa `evaluate.py` để đăng ký key trong task nhỏ riêng nếu cần. Tránh thay thế `transfer_policy.py`.
6. **Lệnh dự kiến:** `pytest smart_buildings/baselines/hybrid_policy_test.py`; sau đó `python -m smart_buildings.evaluate --policies hybrid ... --steps 288` cho smoke test và full horizon cho score.
7. **Output:** controller rule-based có state nhỏ, cấu hình rõ, charts/logs so sánh với reference.
8. **Test plan:** action shape/dtype/range; mode transition và hysteresis; không bật heat/cool đồng thời ngoài thiết kế; floor/clamp behavior; nhất quán across buildings; smoke rollout và full-eval finalist.
9. **Definition of Done:** policy khởi tạo được trên cấu hình building khác nhau; mọi actuator slot được viết có chủ đích; score full horizon tốt hơn comparator mục tiêu trên validation cố định và không làm giảm mạnh climate/building holdout.
10. **Dependencies:** P2 benchmark, P3 feature API.
11. **Risks/common mistakes:** AHU chỉ làm lạnh; HWS mới cấp nhiệt; ràng buộc damper/pressure/recirculation làm action command khác actual; chatter do on/off; một AHU average che zone outlier; quá phức tạp trước khi có ablation.
12. **Effort:** High.

## Phase 5 — Parameter Optimization

1. **Mục tiêu:** lựa chọn gains, deadbands, pressure/temperature reset, valve slopes và lịch bằng validation group-safe, có thể tái lập.
2. **Kiến thức nền:** search spaces, validation leakage, deterministic experiment tracking, multi-scenario objective.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P5.1 | Tách tunable parameters khỏi logic policy; định nghĩa khoảng tìm kiếm có ý nghĩa vật lý và cấu hình mặc định. | `configs/controllers/*.yaml` hoặc dataclass; schema validation. | P4 |
   | P5.2 | Viết search runner seeded (grid/random/coordinate search) với screening nhẹ và finalist full-episode. | `research/tune_controller.py`; JSONL/CSV trials. | P5.1 |
   | P5.3 | Ghi mỗi trial: config, code commit, folds, steps, command, runtime, score và kết quả từng scenario. | `experiments/tuning/<run_id>/manifest.json`, results tree, trial table. | P5.2 |
   | P5.4 | Chọn tham số theo primary equal-weight metric; khóa tham số rồi xác nhận trên holdout building/weather. | `reports/tuning/<run_id>.md`, frozen config. | P5.2–P5.3 |

4. **Files cần đọc:** scorer, experiment manifest, policy parameters, split plan trong `experiment_strategy.md`.
5. **Files tạo/sửa:** controller config; `research/tune_controller.py`; `research/experiment_io.py`; tests cho deterministic search/manifest; reports/experiment outputs.
6. **Lệnh dự kiến:** `python research/tune_controller.py --config configs/controllers/hybrid.yaml --search random --seed 123 --folds configs/validation_folds.yaml`; evaluate finalist với `--steps 8640` và scorer.
7. **Output:** trial ledger, frozen config, holdout result và sensitivity plots.
8. **Test plan:** cùng seed sinh cùng trial set; loader/schema từ chối parameter lạ; split asserts; scorer xử lý đúng training/holdout keys; finalist run lại tái tạo score trong tolerance.
9. **Definition of Done:** config và search log đi cùng policy; selection theo metric chính; validation chưa dùng trong train; không chọn bằng smoke horizon hoặc hidden leaderboard.
10. **Dependencies:** P4 policy; P2 benchmark; split trong `experiment_strategy.md` đã freeze.
11. **Risks/common mistakes:** search quá rộng tiêu tốn CPU; tối ưu quá khớp một climate; so return giữa horizon khác; thay nhiều ý tưởng cùng lúc nên không biết nguyên nhân; dùng lại heldout quá nhiều.
12. **Effort:** High.

## Phase 6 — ML Dynamics Modeling

1. **Mục tiêu:** xác định liệu mô hình supervised dự đoán `Δ zone temperature` có đủ chính xác/transfer để hỗ trợ policy hoặc MPC.
2. **Kiến thức nền:** supervised regression, time-series leakage, multi-output/pooled model, RMSE/MAE và rollout drift.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P6.1 | Tạo transition collector: `(obs_t, action_t, metadata features) → (zone_temp_{t+1} - zone_temp_t)`; lưu scenario/building keys. | `research/model/collect_transitions.py`, versioned dataset manifest. | P3–P4 |
   | P6.2 | Thu dữ liệu bằng policy mixture có kiểm soát (baseline + hybrid; exploration an toàn chỉ trong bounds), cân bằng điều kiện. | Dataset có coverage report và policy provenance. | P6.1 |
   | P6.3 | So sánh persistence, Ridge/linear, và một nonlinear sklearn model; chuẩn hóa chỉ fit trên fold train. | `research/model/train_dynamics.py`, model cards/metrics. | P6.2 |
   | P6.4 | Đánh giá one-step và short free-rollout prediction theo held-out building/weather groups. | `reports/model/dynamics_validation.md`; MAE/RMSE theo horizon, zone, climate. | P6.3 |

4. **Files cần đọc:** simulator state/action path, evaluator, feature extractor, `pyproject.toml` dependencies, validation split manifest.
5. **Files tạo/sửa:** `research/model/*`, `data/transitions/*` (nếu artifact policy cho phép), model registry tách khỏi submission code; không thêm Torch mặc định.
6. **Lệnh dự kiến:** `python research/model/collect_transitions.py --scenarios ...`; `python research/model/train_dynamics.py --model ridge --fold ...`; `python research/model/evaluate_dynamics.py --model ...`.
7. **Output:** dataset schema, coverage, model weights, held-out prediction report.
8. **Test plan:** transition alignment đúng bước; split groups disjoint; persistence baseline; model load/predict shape; unseen K/V và temperature units; rollout không NaN/Inf.
9. **Definition of Done:** model có held-out improvement so với persistence/linear baseline ở split cần thiết; sai số theo horizon được báo; nếu không đạt, ghi quyết định dừng và không kéo model vào policy.
10. **Dependencies:** P3.1–P3.4 và controller ổn định từ P4; search P5 không bắt buộc.
11. **Risks/common mistakes:** train/validation cùng trajectory; model học ID/normalization đặc thù building; offline action coverage kém; one-step RMSE thấp nhưng rollout drift lớn; dataset mất cân bằng; thêm deep learning không vì lợi ích.
12. **Effort:** High.

## Phase 7 — MPC & Generalization

1. **Mục tiêu:** thử MPC trên mô hình chỉ khi P6 đạt gate; đánh giá chuyển giao đồng thời sang building mới và weather proxy chưa dùng.
2. **Kiến thức nền:** receding-horizon optimization, model error accumulation, runtime profiling, grouped OOD evaluation.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P7.1 | Chọn horizon ngắn và action parameterization gọn; benchmark inference/optimization time per step. | MPC prototype trong `research/mpc/`; runtime profile. | P6.4 đạt gate |
   | P7.2 | So sánh policy rule/hybrid/MPC trên leave-building-out, leave-weather-station-out và generated building/weather holdouts. | Bảng metric equal-weight cùng diagnostics; frozen splits. | P5, P7.1 |
   | P7.3 | Đánh giá robustness theo per-scenario tails, variable K/V, bounds, reset behavior, OAT extremes. | `reports/generalization.md`; stress matrix. | P7.2 |
   | P7.4 | Chỉ làm spike GNN/residual RL nếu dữ liệu chứng minh shared graph structure hoặc residual learning cần thiết. Ghi continue/stop decision. | Short decision memo; không bắt buộc code/model nếu gate fail. | P7.2–P7.3 |

4. **Files cần đọc:** dynamics model, simulator constraints, benchmark, generated scenario assets, Kaggle runtime constraints.
5. **Files tạo/sửa:** `research/mpc/*`, generalization reports, generated scenarios tách khỏi official scenarios; chỉ policy submission được chọn mới được chép sang package submission.
6. **Lệnh dự kiến:** tạo building độc lập `python -m smart_buildings.run_floor_generator --start-seed 500 --count 5`; tạo scenarios bằng `run_scenario_generator.py --buildings ... --weathers ...`; sau đó đánh giá bằng `evaluate.py` và `score_leaderboard.py`.
7. **Output:** MPC trade-off report, runtime estimate, unseen-building/weather checks, decision record cho learned complexity.
8. **Test plan:** MPC action luôn trong spec; bounded optimizer; policy timestep runtime đo bằng full loop; generated building schemas được chấp nhận; score mọi scenario ở 8.640 bước; identity split không giao train.
9. **Definition of Done:** MPC chỉ giữ nếu cải thiện full-episode metric trên holdouts và vẫn trong runtime budget; nếu không, chọn hybrid đơn giản nhất đạt comparator. GNN/residual RL chỉ tiến khi có bằng chứng độc lập.
10. **Dependencies:** P5; P6 gate; EDA generator usage.
11. **Risks/common mistakes:** chi phí action search tăng mạnh khi V lớn; model exploitation; đánh giá trên Minneapolis nhưng gọi nó là hidden test đại diện; tune quá nhiều trên heldout; tạo building vượt compute budget.
12. **Effort:** High.

## Phase 8 — Kaggle Submission

1. **Mục tiêu:** đóng gói policy đã chốt vào Kaggle Notebook đúng code competition protocol, không phụ thuộc network và tái lập local evaluation.
2. **Kiến thức nền:** Kaggle Code Competition notebook workflow, packaging Python, reproducible outputs, resource limits.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P8.1 | Trước khi đóng gói, kiểm tra tab Rules/Code và notebook template mới nhất; ghi chính xác required inputs/outputs và allowed files. | `reports/submission/interface.md`; không suy đoán I/O từ evaluator local. | Rule page truy cập được |
   | P8.2 | Tạo notebook self-contained hoặc package kèm policy/config; đảm bảo chỉ dùng public data và không cần internet runtime. | `kaggle_submission/*.ipynb` và source dependency tối thiểu. | P8.1, P7 |
   | P8.3 | Kiểm tra policy constructor/action arrays, bounds, mọi building size, cold/hot extremes; chạy notebook theo protocol không Internet. | Validation log và assertion report. | P8.2 |
   | P8.4 | Chạy full 8.640-step local evaluation và scorer; profile end-to-end notebook dưới 9h; ghi limitations. | Final results manifest và `reports/submission/final.md`. | P8.3 |

4. **Files cần đọc:** Kaggle Rules/Code/Overview, starter-kit README, final policy, `evaluate.py`, scorer, environment lockfiles.
5. **Files tạo/sửa:** `kaggle_submission/` notebook và minimal policy package; `reports/submission/*`; không cần nhúng research datasets/output lớn nếu notebook không yêu cầu.
6. **Lệnh dự kiến:** local full evaluation/scorer như Phase 2; Kaggle notebook validation theo interface trực tiếp trên competition page. Upload/commit/submit chỉ thực hiện khi được yêu cầu cụ thể.
7. **Output:** notebook chạy không Internet, policy artifacts, local score, resource report, run instructions.
8. **Test plan:** unit/interface check; local 30-scenario end-to-end; Kaggle Notebook commit dry-run; xác nhận CPU/GPU notebook runtime ≤9 giờ, Internet disabled, output/submission interface đúng rule hiện hành.
9. **Definition of Done:** notebook pass protocol Kaggle, reproducible result tree, đủ 30 training scenario local, action spec động không hardcode, runtime có margin dưới giới hạn và limitations ghi rõ.
10. **Dependencies:** P2–P7 kết thúc; notebook interface Kaggle đã xác minh.
11. **Risks/common mistakes:** README local không phải notebook template; package import path khác Kaggle; runtime 9h bị vượt do full episodes/plots/video; vô tình cần Internet; nộp notebook sai output contract; dùng hidden leaderboard để tune.
12. **Effort:** Medium–High.

## Task tiếp theo được đề xuất

**P1.1 — Tạo inventory script tái lập cho training manifest, buildings, weather và 30 scenario artifacts.** Đây là task độc lập đầu tiên, không huấn luyện hay đổi policy. Trước khi bắt đầu cần starter-kit checkout có thể ghi trong workspace; hiện workspace chỉ có ba tài liệu này, còn bản source được audit nằm trong thư mục tạm.
