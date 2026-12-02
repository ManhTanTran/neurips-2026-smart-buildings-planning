# Research Iteration 2 — Kiểm toán hiện trạng

**Ngày kiểm toán:** 2026-12-02 (Asia/Saigon)
**Phạm vi:** đọc repository, source đã ghim, cấu hình, reports và rollout artifacts hiện có để lập kế hoạch. Đây không phải lần chạy thí nghiệm.
**Trạng thái:** chỉ lập kế hoạch; không sửa simulator/controller, không benchmark, không train model, không submit Kaggle.

## 1. Kết luận kiểm toán

Iteration 1 đã có kết quả đo được và provenance cho P1–P8. Hybrid P5, cấu hình `reheat_mode=binary`, là controller được chọn; điểm local 0.04311 được tính trên 30 public scenario pairs đã tham gia quá trình chọn tham số. Kaggle hiển thị 0.05893 cho notebook người dùng đã nộp, nhưng đó là evaluation set khác và chưa có PID Water submission đối chứng trên Kaggle.

M4 cho thấy P5 thấp hơn PID Water trung bình ở hai cohort grouped holdout, nhưng P5 thua PID Water ở cả ba generated-building/Phoenix pairs. P6 HGB tốt ở dự đoán một bước nhưng không qua cổng rollout sáu bước đã đặt ra; vì vậy quyết định STOP MPC trong P7 vẫn hợp lệ và được giữ nguyên. Những điểm này là bằng chứng lịch sử để khởi đầu Iteration 2, không phải holdout chưa nhìn thấy.

P5 có các điểm yếu kiến trúc có thể kiểm chứng trong source: mode AHU loại trừ lẫn nhau, điều khiển demand ở cấp AHU dùng mean, reheat phụ thuộc AHU đang ở heating, state PID ở cấp AHU, pressure HWS lên cực đại khi bật, và predictive mode đang tắt. Đây là các giả thuyết để R1 kiểm tra bằng rollout hiện có; chưa có kết luận rằng thay thế nào sẽ tăng điểm.

## 2. Repository và provenance

### Checkout đã kiểm tra

- Project: `D:\Work\Machine learning\neurips-2026-smart-buildings-planning`, branch `codex/phase4-project-state` tracking `origin/codex/phase4-project-state`.
- Working tree đã có thay đổi và artifact chưa commit trước lượt này. Không ghi đè các thay đổi đó.
- Project-owned policy nằm ở `research/controllers/starter-kit-overlay/smart_buildings/baselines/`; policy để đóng gói nằm ở `kaggle_submission/`.
- Checkout chính thức `starter-kit/` không có tại root project ở thời điểm kiểm toán. Project README đã mô tả rõ nó là checkout riêng và đưa lệnh khôi phục.
- Để xác minh source gốc, đã đọc một checkout kiểm toán riêng tại `D:\Temp\smart-buildings-starter-kit-r2-audit`, đúng commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`. Remote `main` trả cùng commit tại thời điểm kiểm toán. Checkout này chỉ dùng để đọc; không sửa source simulator.
- Commit và các link source dùng trong báo cáo: [starter-kit tại commit đã ghim](https://github.com/smart-buildings-2026/starter-kit/tree/1fb75606d12e016463fbc63de704967c5b2bf9d5), [README](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/README.md), [evaluate.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/evaluate.py), [pid.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/baselines/pid.py), [pid_plus.py](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/baselines/pid_plus.py), [hybrid action environment](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/environment/hybrid_action_environment.py), [reward](https://github.com/smart-buildings-2026/starter-kit/blob/1fb75606d12e016463fbc63de704967c5b2bf9d5/smart_buildings/smart_control/reward/setpoint_energy_carbon_regret.py).

### Trạng thái Iteration 1

Các nguồn tóm tắt nhất quán là `reports/full_implementation_report.md`, `reports/submission/final_results.json`, `reports/generalization.md` và các report riêng P4, M4, P5, P6, P8. Có một điểm tài liệu cần lưu ý: phần đầu `docs/implementation_plan.md` nói P1–P8 đã đóng, nhưng checklist cũ phía dưới vẫn để P6–P8 chưa đánh dấu. Không sửa lịch sử/checklist trong task này; dùng full implementation report và machine-readable final results làm trạng thái hiện hành.

| Bằng chứng | Kết quả được ghi nhận | Cách dùng trong Iteration 2 |
|---|---|---|
| P2 public reference | 30 cặp × 8.640 bước; PID Water 0.05787 | Baseline lịch sử, đã dùng để so sánh và không phải validation mới |
| P4 public | 0.04653 trên cùng 30 cặp | Baseline hybrid lịch sử |
| P5 public | 0.04311; thấp hơn P4 7.36% | Đã dùng toàn bộ 30 cặp khi chọn tham số; chỉ dùng làm public reference |
| M4 leave-building | P4 0.05664; P5 0.05327; PID Water 0.06986, N=6 | Validation lịch sử đã xem; giữ để chẩn đoán, không gọi là holdout mới |
| M4 leave-weather | P4 0.05656; P5 0.04844; PID Water 0.06329, N=12 | Minneapolis-2/3 đã xem; không gọi là independent final validation |
| P5 M4 tail | P5 thua PID Water trên cả ba Phoenix pairs; điểm P5 lớn nhất trong M4 là 0.09896 ở `building_train_7/minneapolis_2` | Ưu tiên phân tích tail; kết quả cohort mean không hàm ý thắng mọi trường hợp |
| P5 generated transfer | `building_0500/minneapolis_1`: 0.15956, P5 đơn lẻ, không có matched P4/PID | Không thể kết luận cải thiện transfer từ một điểm đơn |
| P6 model gate | HGB 1-step thắng persistence/Ridge, nhưng 6-step không thắng persistence ở cả leave-building và leave-weather | Gate FAIL được bảo toàn; chưa có cơ sở cho MPC |
| Kaggle submission | 0.05893, trạng thái Succeeded theo ảnh người dùng | Không so số trực tiếp với score local; chưa có matched PID Kaggle run |

Kaggle mô tả metric là trung bình đều theo 30 cặp building/weather held-out, mỗi episode 8.640 bước; runtime notebook bị giới hạn 9 giờ, offline, và dữ liệu ngoài công khai/miễn phí được phép. Đây là quy tắc/cấu hình tại trang [competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview); R0 vẫn phải chụp lại rules/contract trước khi submit vì host có thể cập nhật.

## 3. Kiểm chứng P5 theo source

### Interface, features và topology

- Contract là `Policy(building_meta_data, action_spec)` rồi `get_action(obs)`. Action có `K+1` discrete và `3K+2+2V` continuous entries; vector kích thước thay đổi theo building. Metadata cung cấp tên observation field, mapping AHU–zone, action indices/ranges và normalization.
- Training audit ghi nhận 30 scenario pairs, sáu building, năm trạm weather, 30–85 zone và 3–9 AHU. Không có building/weather ID đầu vào cho policy; không được hardcode ID hoặc vector offset.
- `policy_features.py` trích per-zone temperature/setpoints/error/deadband, comfort flags, occupancy tổng, cyclic time, ngoài trời và zone/AHU mapping. Airflow weight lấy từ VAV airflow **setpoint/capacity proxy**, không phải lưu lượng đã đo, floor area hay occupancy.
- `AHUDemandAggregator` đã tính mean, max, P90 và capacity-weighted mean. Nhưng `HybridPolicyConfig` hiện chỉ cho phép `mean`, `max`, `p90`; capacity-weighted feature chưa thể chọn qua config của P5. Top-k/hybrid mean-tail chưa có.
- Source overlay và package Kaggle bằng nhau sau chuẩn hóa CRLF/LF; SHA-256 byte-level khác vì line endings. `policy_source_manifest.json` ghi hash của bản package embedded; notebook người dùng giữ riêng SHA-256. Khi bắt đầu code mới cần giữ một quy ước hash chuẩn để tránh nhầm giữa file hash, hash config canonical và line-ending.

### Các giới hạn đã xác minh

1. **AHU-level mean:** config P5 là `aggregation: mean`; một zone sai lệch lớn có thể bị các zone trong deadband kéo giảm mean. Đây là rủi ro cơ chế, cần xem các zone tail trước khi sửa.
2. **Mode AHU độc quyền:** policy chọn đúng một trong IDLE/HEATING/COOLING cho mỗi AHU. Zone reheat chỉ được mở khi mode AHU là HEATING; khi COOLING thì reheat bằng 0, dù zone-level heating error có thể tồn tại.
3. **PID ở cấp AHU:** integral và previous error được lưu theo AHU; zone không có integrator riêng. Integral bị giới hạn và reset/decay theo mode nhưng chưa có conditional integration hoặc back-calculation dựa trên saturation đầu ra.
4. **Reactive default:** P5 đặt `predictive_enabled: false`. Tùy chọn trend tuyến tính từ chênh nhiệt giữa hai quan sát chỉ chạy khi bật cờ và `comfort_mode_soon` đúng; P5 hiện không dùng nó.
5. **HWS:** khi bất kỳ AHU heating, HWS bật và differential pressure được đặt native maximum. Nhiệt độ nước thay đổi theo mean heating shortfall và quantile 25% của heating effort; khi không heating, nhiệt/pressure về native minimum.
6. **Air-side coupling:** AHU supply-air temperature effort và static pressure cùng dựa trên một PID effort; pressure dùng trị tuyệt đối effort. Recirculation có economizer rule, nhưng return temperature ước lượng bằng mean nhiệt zone chứ không airflow-weighted return-air sensor.
7. **Feature chưa được policy dùng:** controller không sử dụng `num_occupants_normalized`, hour/day cyclic features hoặc `comfort_mode_now` khi tính action. `comfort_mode_soon` chỉ liên quan đến predictive option đang tắt; outdoor temperature được dùng trong economizer, không có future weather forecast.
8. **Tuning mỏng và tuần tự:** P5 báo cáo 9 one-factor trials, screening 2 scenarios, rồi full 30 pairs cho 2 finalist. `aggregation=p90` có thử ở screening nhưng không được đưa vào finalist; interaction giữa tham số/kiến trúc chưa được kiểm tra. Cả 30 public pairs đã tham gia lựa chọn.

Các điểm 1–8 là xác nhận source, không phải bằng chứng alternative sẽ đạt score tốt hơn. Xem chính sách gốc trong [hybrid_policy.py](../research/controllers/starter-kit-overlay/smart_buildings/baselines/hybrid_policy.py) và [policy_features.py](../research/controllers/starter-kit-overlay/smart_buildings/baselines/policy_features.py); cấu hình khóa tại [hybrid-p5-v1-selected.yaml](../configs/controllers/hybrid-p5-v1-selected.yaml).

## 4. Baselines, simulator và hạ tầng tái sử dụng

### Official source đã kiểm tra

- `transfer_policy.py`: zero action; continuous zero là midpoint sau normalization, không đồng nghĩa thiết bị off.
- `bang_bang.py`: quyết định bật/tắt theo mean zone temperature mỗi AHU.
- `pid.py`: PID theo AHU, zone damper/reheat theo demand zone, pressure theo effort.
- `pid_plus.py`: chuỗi cải tiến được tách rõ gồm worst-zone aggregation, economizer, proportional reheat và HWS water reset. Đây là nguồn baseline cụ thể để đối chiếu, không phải kết quả của project Iteration 2.
- `fixed_setpoint.py`, `all_off.py`: baseline/reference phụ. `evaluate.py` lấy metadata/action spec và validate shape/dtype; scorer local so mean absolute per-episode mean reward với 0.
- Starter kit được cấp phép Apache-2.0; NOTICE ghi nhận simulator tiền thân của Google cũng Apache-2.0. Giữ LICENSE/NOTICE và attribution nếu copy code; không đồng nghĩa với license của Kaggle notebook bên thứ ba.

### Artifact và code có thể dùng lại

| Hạng mục | Hiện có | Giới hạn |
|---|---|---|
| P4/P5 policy và tests | Overlay, `hybrid_policy_test.py`, `policy_features_test.py` | Cần checkout starter-kit tương thích để chạy trong package chính thức |
| Baseline runner/analysis | `research/baselines/run_reference.py`, `validate_reference.py`, `analyze_reference.py`; `research/controllers/run_hybrid.py` | Runner đang trỏ tới checkout ngoài project; không chạy được nếu thiếu checkout/env |
| Tuning/M4 | `research/controllers/tune_controller.py`, `run_m4_grouped_holdout.py`, manifest/config/results | Có thể tái dùng resume, event ledger, validator, scorer integration |
| Dynamics | `research/model/run_transition_collection.py`, `train_dynamics.py`, metrics/manifest của P6 | P6 data/metrics là public scenarios; không coi folds lịch sử là untouched |
| Submission | P5 self-contained notebook, validation JSON, source manifest, user notebook | Kaggle inference server/hidden per-scenario logs không có ở local |
| Tests | `tests/eda/*`, `research/controllers/test_*.py`, hai policy test trong overlay | Chưa có test framework RL; chưa có residual PPO tests |
| Raw M4/P5 output | M4 raw rollout tree khoảng 0.8 GB; P5 tuning tree khoảng 2.8 GB; P6 artifacts khoảng 0.1 GB | Raw artifacts chủ yếu local/ignored, cần snapshot/inventory trước khi dọn máy |
| Baseline raw output | Có episode summary/per-scenario/component CSV trong reports | `experiments/baselines/baseline-reference-30x8640-v1` tại workspace hiện chỉ có compact files; không thấy raw `timeseries.csv`/episode summaries ở đó |

Máy tại thời điểm kiểm tra: Intel i7-12700F, 12 core vật lý / 20 logical, RAM 15.8 GB, ổ D còn 278.5 GB. Các benchmark cũ được ghi trên máy 6 core / 12 logical và khoảng 16 GB RAM; cần đo pilot lại trên máy hiện thời. Environment Python cũ được report nhắc đến không còn ở đường dẫn đã kiểm tra.

## 5. Notebook tham khảo và tình trạng truy cập

Đã rà workspace, Downloads và thư mục attachment: không có hai file `smart-buildings-hot-loop-full-nov14.ipynb` hoặc `yes-rl-can-run-a-building-residual-ppo.ipynb`. Các notebook page [Hot Loop Full Nov14](https://www.kaggle.com/code/penguin069/smart-buildings-hot-loop-full-nov14), [Residual PPO](https://www.kaggle.com/code/alexchilton/yes-rl-can-run-a-building-residual-ppo) và [Smart Buildings Probe ZT Best](https://www.kaggle.com/code/malyshevdanil/smart-buildings-probe-zt-best) trả về tên trang nhưng nội dung cell không đọc được bằng retrieval hiện có. Link CPU A được nhận diện là [Daniel Wu — CPU A Alpha075 Control](https://www.kaggle.com/code/danielwuu/cpu-a-alpha075-control-20261022); chưa xác minh được link/slug cho CPU B Conditional Hotwater.

Vì chưa đọc được notebook cells, source controller, exact revision, output và license của những notebook đó, audit **không khẳng định** architecture, feature set, kết quả, compute cost, hay quyền tái sử dụng của chúng. R2.1 phải tải bản công khai bằng kênh hợp lệ, lưu license/attribution và hash; nếu không tải/không xác minh license thì chỉ ghi metadata đã thấy và không copy code/weights. Không dùng số leaderboard bên thứ ba làm evidence chọn policy.

## 6. Artifacts còn thiếu / câu hỏi cần đóng trước khi chạy

1. Tái tạo official starter-kit checkout và Python 3.12.13 environment tại workspace đã định; xác nhận đúng commit và policy overlay, không thay đổi simulator.
2. Tìm hoặc khôi phục raw baseline rollout P2. Nếu không còn, giữ report/CSV như evidence score nhưng chỉ rerun đúng các scenario chẩn đoán cần thiết.
3. Tạo inventory/hash cho raw P5/M4/P6 files đang local/ignored và sao lưu những run cần R1.
4. Lấy source/license/notebook metadata cho external references; đặc biệt CPU B slug chưa xác minh và các Kaggle pages hiện chỉ đọc được title.
5. Đối chiếu contract runtime Kaggle hiện tại với local pinned interface; notebook đã succeeded nhưng hidden per-scenario input/output không có.
6. Tạo bộ scenario mới, group-disjoint và lock trước run. Mọi weather station local đã xuất hiện trong public/M4/transfer; nếu cần kiểm tra station tổng quát hóa độc lập thì phải dùng station/weather data công khai khác và audit license/provenance. Nếu không có nguồn hợp lệ, chỉ gọi là held-out strip, không gọi là held-out station.
7. Ghi rõ sample rate/clock, native action ranges và độ tin cậy của field dùng trong startup/HWS control trước khi dùng geometry/material/external weather.

## 7. Tài liệu nền được audit

Đã đọc tối thiểu: `docs/implementation_plan.md`, `docs/repository_audit.md`, `docs/experiment_strategy.md`, EDA report, baseline report, P4/M4 reports, P5 tuning report, P6 dynamics report, generalization report, P8 final/results/Kaggle evidence, selected config, P4/P5 source, submission notebooks và các runner/test liên quan. Các đường dẫn chính được index ở [Research Iteration 2 plan](research_iteration_2_plan.md).
