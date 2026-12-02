# Research Iteration 2 — Lộ trình học trước khi triển khai

Tài liệu này dành cho chủ dự án. Mục đích là giúp hiểu câu hỏi, phương pháp và phép kiểm tra trước khi bắt đầu từng task. Hoàn thành code hoặc chạy score không thay thế việc hiểu phương trình, giả định và giới hạn của nó.

## Cách dùng

1. Đọc phần chung về objective, action và observation.
2. Học đúng phase sắp làm, theo thứ tự file ở mục “Đọc theo thứ tự”.
3. Trước khi code, tự giải thích bằng lời: đầu vào là gì, controller/model thay đổi giá trị nào, output/action nào bị ảnh hưởng, metric nào xác nhận hoặc bác bỏ giả thuyết.
4. Đọc [protocol Iteration 2](research_iteration_2_experiment_strategy.md) trước khi mở kết quả mới.

## 1. Các khái niệm chung cần nắm

### HVAC và interface

- **Zone/VAV:** không gian có nhiệt độ và heating/cooling setpoint riêng; VAV damper điều khiển lượng khí, reheat valve bổ sung nhiệt.
- **AHU:** cấp khí chung cho nhiều zone, với một supply-air temperature, static pressure và recirculation command. Vì AHU có actuator chung còn zone có actuator riêng, hai cấp cần phối hợp.
- **HWS:** vòng nước nóng cấp nhiệt cho reheat. Bật HWS/đặt nước/áp suất đều có chi phí và có giới hạn cơ học.
- **Comfort deadband:** khoảng giữa heating và cooling setpoint. Error heating/cooling bằng 0 khi zone nằm trong khoảng.
- **Observation và action phụ thuộc topology:** số AHU K và zone V thay đổi theo building; shape không cố định. Đọc tên field/action map từ metadata thay vì hardcode offset.
- **Action chuẩn hóa:** continuous `[-1,1]` ánh xạ sang native ranges; discrete `{0,1}` bật/tắt. Continuous zero là midpoint native range, không có nghĩa “tắt”.
- **Timestep/episode:** mỗi episode dài 30 ngày, step 5 phút, 8.640 action; tất cả step được chấm, không warm-up.

### Objective

Score local/Kaggle là khoảng cách trung bình của per-step reward tới 0, equal-weight theo scenario; thấp hơn tốt hơn. Reward kết hợp comfort/productivity, energy cost và carbon với trọng số 0.6/0.2/0.2. Vì comfort penalty có thể tăng mạnh khi một zone quá nóng/lạnh, aggregate mean theo AHU có thể che tail zone; đó là một cơ chế cần đo, không tự động chứng minh max/P90 sẽ cải thiện điểm tổng.

### Điều Iteration 1 đã dạy

- `ki=0.02` là integral gain trong controller, không phải score.
- Public score P5 0.04311 và Kaggle score 0.05893 không cùng scenario set nên không thể so trực tiếp như paired experiment.
- HGB có thể dự đoán một bước tốt mà rollout nhiều bước vẫn kém; MPC cần bằng chứng prediction lẫn closed-loop control.
- M4 đã xem nên không được gọi lại là holdout chưa đụng tới.

## 2. Bản đồ kiến thức theo phase

| Phase | Vấn đề | HVAC cần biết | Toán/kỹ thuật cần biết | ML/đánh giá cần biết |
|---|---|---|---|---|
| R0 — Audit/design | Tránh code dựa trên artifact hoặc luật lỗi thời | Interface và actuator của simulator | hash, seed, đơn vị scenario | provenance, split theo group, model-selection leakage |
| R1 — Failure analysis | Tìm nguyên nhân của score tail | deadband, load, saturation, startup, heat/cool interaction | time-series alignment, degree-hours, quantile | paired comparison, correlation khác causal evidence |
| R2 — Strong baselines | Có base policy mạnh và có đối chứng | thermostat, PID, fan pressure, reheat, HWS reset | PI/PID, native vs normalized action | benchmark full-horizon, reproducible run |
| R3 — Per-zone control | Giải quyết nhu cầu không đồng nhất trong một AHU | VAV, zone coil, mixed demand | P/I, integrator, anti-windup, quantile/weighted mean | ablation, paired validation, tail metrics |
| R4 — Schedule-aware | Giảm phản ứng muộn khi occupancy/schedule đổi | thermal inertia, warm-up/cooldown, setback | slope, threshold, hysteresis, horizon | causal features, test shift theo schedule/weather |
| R5 — Joint action | Phối hợp plant và zone actuator | SAT, static pressure, economizer, pump/boiler, reheat | reset curves, constrained search, marginal tradeoff | controlled candidate search, factorial/ablation |
| R6 — Physics adaptive | Học đáp ứng nhiệt đáng tin trong tương lai ngắn | RC resistance/capacitance, envelope/load | state-space, RLS, bounds, multi-step error | grouped CV, persistence, free rollout, closed-loop gate |
| R7 — Residual RL | Cho policy học sửa nhỏ trên base an toàn | action authority và actuator safety | MDP, reward, bounded residual | PPO, seed variance, train/dev separation, zero residual |
| R8 — Generalization/submission | Chọn policy có evidence và chạy đúng runtime | transfer giữa layout/climate/equipment | tail-risk, weighted score | independent final, selection bias, runtime budget |

## 3. Learning prerequisites theo phase

### R0 — Research Audit and Experimental Design

**Vấn đề và lý do.** Các báo cáo cũ đã dùng public pairs, M4 cohorts và P6 folds. Nếu không lập registry, ta có thể vô tình dùng dữ liệu đã nhìn như test mới hoặc chạy nhầm simulator revision.

**Kiến thức cần có.** Cần phân biệt commit, source hash, config hash, scenario manifest, seed và artifact hash. Split theo group có nghĩa là toàn bộ episodes của một building hoặc weather group thuộc cùng một partition; timestep gần nhau không độc lập. Luật competition yêu cầu Notebook, offline runtime và giới hạn runtime cụ thể.

**Cách làm/Input → Output.** Input là project/reports, starter-kit commit, rules và historical data registry. R0 ghi phiên bản và nguồn, chia D0–D5, đóng băng primary metric/gates/cost; output là manifest và protocol mà người khác có thể dùng để tái lập.

**Đọc theo thứ tự.** `docs/research_iteration_2_audit.md` → `reports/submission/interface.md` → `configs/controllers/hybrid-p5-v1-selected.yaml` → `docs/research_iteration_2_experiment_strategy.md` → starter-kit README ở commit được ghim.

**Có thể bắt đầu khi:** giải thích được vì sao P5 public 30 scenario không còn là test độc lập và vì sao Kaggle 0.05893 không paired với local 0.04311.

### R1 — Controller Failure Analysis

**Vấn đề và lý do.** Trung bình tốt có thể che vài episode rất tệ. Cần biết thời điểm và actuator nào tạo ra regret trước khi chọn giải pháp.

**HVAC.** Hiểu zone temperature so với hai setpoint; heating/cooling demand; SAT; damper/reheat; trạng thái AHU/HWS; comfort mode; outdoor air; thermal lag. Bật quạt/damper tối đa không tương đương tạo ra heating/cooling hữu ích nếu actuator/nguồn nhiệt không đúng.

**Toán.** Sai lệch theo thời gian; degree-hours = tổng độ lệch K nhân với thời lượng; mean/P90/max và phần trăm thời gian saturation; so sánh cùng timestamp giữa policies. Không gộp các zone có scale/time alignment khác nhau.

**Cách làm/Input → Output.** Dùng raw M4/P5 time series đã có và score table; đánh dấu startup, comfort transitions, mode flips và actuator saturation. Output là bảng failure case → evidence → giả thuyết → phép thử có thể bác bỏ. Chưa sửa controller và không chạy benchmark mới trừ khi field thiết yếu vắng mặt.

**Đọc theo thứ tự.** `reports/controllers/hybrid-m4-grouped-holdout-v1.md` → `reports/tuning/hybrid-p5-v1.md` → `reports/model/dynamics_validation.md` → P5 raw `timeseries.csv`/`reward_components.csv` → `hybrid_policy.py`.

**Có thể bắt đầu khi:** có thể chỉ ra một ví dụ “zone tail bị AHU mean che” từ timestamp thật, thay vì chỉ nêu đó là khả năng.

### R2 — Strong Baseline Reproduction

**Vấn đề và lý do.** Một policy mới chỉ đáng giữ nếu vượt baseline mạnh trên cùng pair và cùng scorer. PID Water và P5 đã có score lịch sử; per-zone PI/off-hours được đề xuất làm các đối chứng rõ ràng hơn.

**HVAC.** PID theo AHU dùng aggregate temperature; damper/reheat zone; economizer/recirculation; water temperature reset; off-hours setback.

**Toán.** PID: proportional term phản ứng theo error hiện tại; integral cộng error theo thời gian để xóa offset; derivative phản ứng với thay đổi error. Setpoint band phải lấy đúng từ observation/metadata để comparator tính đúng reward band.

**ML/đánh giá.** Baseline cố định, không phải model học; cùng simulator revision, same scenario, full horizon; tránh so `baseline_returns.json` lịch sử như byte-identical nếu simulator version khác.

**Input → Output.** Source PID Water, P5, selected scenarios, run manifests → score/metrics có thể tái tạo và reference Per-Zone PI/per-zone PI+off-hours.

**Đọc theo thứ tự.** Official `baselines/pid.py` → `pid_plus.py` → `research/baselines/baseline-reference-30x8640-v1.md` → `reports/tuning/hybrid-p5-v1.md` → current run scripts.

**Có thể bắt đầu khi:** giải thích được cách PID Water khác P5 và tại sao score phải tính bằng cùng `mean(abs(total_reward/8640))`.

### R3 — Decoupled Per-Zone Control

**Vấn đề và lý do.** Zone cùng AHU có thể có nhiệt độ/demand khác nhau, trong khi supply-air temperature và AHU mode là dùng chung. Per-zone demand controller có thể ưu tiên zone khó; cũng có thể làm actuator cạnh tranh.

**HVAC.** Một AHU có một SAT, còn mỗi zone có damper/reheat riêng; reheat cần HWS. Heating + cooling demand đồng thời có thể xuất hiện ở các zone khác nhau cùng AHU. Mọi điều khiển phải tôn trọng thermal balance và ventilation floor.

**Toán.** PI per zone cần integrator riêng; heating/cooling integrator tách để tránh carry-over sign; anti-windup ngăn tích phân tiếp tục tích khi output bão hòa. Mean giữ ảnh hưởng của toàn bộ zones; max/P90 ưu tiên tail; capacity-weighted mean xấp xỉ theo flow capacity nhưng không phải occupancy/diện tích.

**Input → Output.** Zone errors, AHU assignment, airflow setpoint, P5 controller state → một candidate thay đổi đúng một cơ chế, với action trace và per-zone metrics.

**Đọc theo thứ tự.** P5 `ZoneFeatureExtractor` → `AHUDemandAggregator` → `_select_mode`/`_control_effort`/`_command_zone_actions` → official PID/`pid_plus.py` → M4 tail table.

**Có thể bắt đầu khi:** phân biệt demand aggregation với actuator allocation và nêu được anti-windup test case cụ thể.

### R4 — Schedule-Aware and Predictive Rule-Based Control

**Vấn đề và lý do.** Policy phản ứng khi zone đã lệch comfort band có thể khởi động muộn do building thermal inertia. Dùng schedule/sensor trend có thể chủ động; nếu không có hiệu quả thì giữ reactive policy.

**HVAC.** Warm-up/cooldown, envelope thermal mass, occupancy, setpoint schedule và ngoài trời; preconditioning chỉ có ý nghĩa nếu thời điểm occupancy và action feedback causal.

**Toán.** Nhiệt độ trend là delta theo số bước; prediction horizon phải đổi 5-minute steps sang thời gian; hysteresis ngăn bật/tắt liên tục. Không ngoại suy tuyến tính dài khi trời đổi hoặc heating/cooling actuator đổi mode.

**Thông tin hợp lệ.** Chỉ field observation và metadata thực sự truyền vào `Policy`: cyclic time, comfort now/soon, aggregate occupancy, zone setpoints, outdoor temperature hiện tại/trend và schedule metadata đã được runtime cung cấp. Không dùng station label, hidden weather forecast, future occupancy hay observation tương lai.

**Input → Output.** Current P5/base, schedule flags/trend → một rule có thể bật/tắt riêng, log được lúc nào nó kích hoạt và vì sao.

**Đọc theo thứ tự.** `TemporalFeatureExtractor` → `reports/eda/interface_inventory.md` → P5 `get_action` → scenario schedule config → R1 startup plots.

**Có thể bắt đầu khi:** có thể mô tả policy chỉ sử dụng thông tin đã biết tại thời điểm action và reset được state giữa episodes.

### R5 — Joint HVAC Action Optimization

**Vấn đề và lý do.** Tối ưu SAT, pressure, recirculation, dampers, reheat và HWS độc lập có thể gây tương tác; cần ablation rồi mới phối hợp.

**HVAC.** SAT ảnh hưởng năng lực làm lạnh; static pressure ảnh hưởng airflow/fan energy; recirculation/economizer trộn OA/return air; HWS temperature/pressure ảnh hưởng coil heat; reheat có thể tăng nhiệt sau cooling.

**Toán.** Reset curve ánh xạ demand/weather/flow sang bounded setpoint. Candidate search có thể liệt kê ít mức hành động và đo trên scenario matched; không gradient-descent xuyên simulator nếu không có differentiable model. Reward có ba thành phần, nên xem thành phần riêng lẫn primary score.

**Input → Output.** Base policy, observed action/telemetry/supply ranges → reset laws cho một actuator group, sau đó joint candidate từ những law đã qua ablation; output có action trace và energy/comfort/carbon decomposition.

**Đọc theo thứ tự.** `hybrid_action_environment.py` → `pid_plus.py` economizer/water reset → P5 action mapping → `setpoint_energy_carbon_regret.py` → R1 saturation evidence.

**Có thể bắt đầu khi:** nêu được mỗi action tác động tới thiết bị nào, native bounds, side effect và metric để kiểm tra trade-off.

### R6 — Physics-Informed Adaptive Control

**Vấn đề và lý do.** MPC cần dự báo nhiệt độ tương lai đủ chính xác dưới action; P6 cho thấy HGB 1-step không đủ chứng minh rollout dài.

**HVAC/vật lý.** RC model xem zone/building như khối nhiệt: điện trở truyền nhiệt, nhiệt dung lưu trữ, disturbance ngoài trời/occupancy, HVAC input. Model phải giữ nhiệt độ hợp lý và diễn tả lag; geometry/material chỉ là prior trừ khi runtime thực sự cấp.

**Toán.** Discrete-time state model, parameter identification, bounded Recursive Least Squares (RLS), forgetting factor, residuals, one/multi-step loss. Teacher-forced one-step và recursive free-rollout là hai câu hỏi khác nhau. Khi dùng feature/action, tránh leak future action/context không có tại control time.

**ML.** Baseline persistence, Ridge, HGB; split group theo building/weather; metric theo Kelvin, equal-scenario; model selection trên D3, gate cuối trên D4.

**Input → Output.** Reuse P6 transitions, thu thêm chỉ khi coverage thiếu → zone thermal parameters/dynamics predictor và report physical consistency/multi-horizon.

**Đọc theo thứ tự.** `research/model/README.md` → `reports/model/dynamics_validation.md` → `train_dynamics.py` → RLS/reference RC model source (nếu thêm) → experiment strategy R6 gate.

**Có thể bắt đầu khi:** giải thích được vì sao MAE 1-step thấp không đảm bảo rollout 6-step hoặc closed-loop score.

### R7 — Residual Reinforcement Learning

**Vấn đề và lý do.** RL có thể học cách sửa base policy nhưng cũng có variance/unstable updates và dễ mất hiệu năng nếu exploration phá action hợp lý. Đây là nhánh độc lập, không phụ thuộc R6.

**HVAC.** Base policy hiện là rule-based; residual nên nhỏ để giữ hướng điều khiển. Continuous setpoint residual và discrete bật/tắt có rủi ro khác nhau; pilot đầu khóa discrete.

**Toán/RL.** Markov state/action/reward, trajectory/transition, advantage, PPO clipping và value critic. Bounded residual là `clip(base_action + delta, action bounds)`. Zero initialization cho phép policy bắt đầu từ base; cần test equality trước khi train.

**Kiến trúc.** Chia sẻ weights qua zones/AHUs hoặc dùng permutation-invariant pooling; dùng mask/count để hỗ trợ variable-size arrays; không gắn tham số vào index cố định.

**Input → Output.** Strongest validated rule policy + simulator transitions → residual actor/critic/checkpoints, training ledger và paired development score; output cuối có thể là STOP nếu không thắng.

**Đọc theo thứ tự.** Policy interface → selected base action path → local `research/model` collector → PPO implementation/docs đã được pin → pilot protocol R7.

**Có thể bắt đầu khi:** có thể chứng minh zero residual tái tạo base và giải thích vì sao training score không phải validation score.

### R8 — Generalization, Model Selection and Submission

**Vấn đề và lý do.** Chọn winner sau nhiều thử nghiệm có selection bias; inference notebook còn phải chạy được offline trong giới hạn thời gian.

**Toán/thống kê.** Equal-weight scenario mean khác mean theo timestep; P90/worst tail; paired differences; confidence interval theo group; winner's curse khi chọn best trong nhiều configs.

**ML/system.** Freeze model/config/feature/data manifest trước D5; evaluate base and candidate paired; validate on unseen groups; serialize only necessary code/model; perform offline CPU runtime test.

**Input → Output.** Frozen finalists, D5, baseline, submission contract → model-selection record, exact notebook, checksum and final report.

**Đọc theo thứ tự.** Competition overview → P8 `reports/submission/interface.md` → `notebook_validation.json` → `final_results.json` → experiment strategy R8.

**Có thể bắt đầu khi:** phân biệt rõ test D5 với Kaggle leaderboard, và không đổi policy sau khi xem D5.

## 4. Chủ dự án nên tự kiểm tra trước mỗi task

Trước khi đồng ý bắt đầu một task, trả lời bốn câu:

1. Cơ chế HVAC nào đang được thay đổi và actuator nào chịu tác động?
2. Giả thuyết có thể bị bác bỏ bằng quan sát nào?
3. Baseline, scenario group và metric nào so sánh cùng điều kiện?
4. Kết quả nào khiến ta giữ policy cũ hoặc dừng nhánh nghiên cứu?

Nếu task không trả lời được bốn câu đó, chia nhỏ hoặc làm thêm R1 thay vì thêm code.
