# Research Iteration 2 — Kế hoạch triển khai HVAC nâng cao

**Trạng thái** — R0 đến R7 đã đóng. Hybrid P5 được giữ sau các gate R3–R7. Runner đã dừng theo yêu cầu tại R8.2 với 15/30 ca D5 được xác minh. [Báo cáo kết quả từng phase](../../reports/research_iteration_2/phase_results_at_stop.md)
**Mục tiêu:** tìm nguyên nhân điểm Kaggle cao hơn local validation, khắc phục điểm yếu thật của P5 bằng thí nghiệm riêng rẽ, chọn controller bằng group-disjoint evidence và dừng các nhánh không qua gate.
**Reference bất biến:** Iteration 1/P1–P8, P5 locked config, M4 result và P6 failure giữ nguyên trong reports cũ. Kết quả âm P6 và STOP MPC không bị đổi.

## 1. Tóm tắt bằng chứng và hướng đi

P5 có score 0.04311 trên 30 public pairs đã dùng để lựa chọn; Kaggle screenshot cho score 0.05893 trên evaluation scenarios khác. Chưa có matched PID Water Kaggle submission, vì vậy chưa biết mức chênh lệch đó do transfer, baseline hay climate nào. M4 chứng minh P5 mean tốt ở các cohort đã định, nhưng P5 thua PID trên cả ba generated-building/Phoenix pairs. Đây là động lực cho failure analysis, không phải lý do để sửa policy ngay.

Source P5 xác nhận AHU mode độc quyền, mean aggregate, state PID cấp AHU, reheat phụ thuộc AHU heating, HWS pressure maximum khi heating và predictive option tắt. Aggregator có thêm P90/max/flow-capacity summary, nhưng capacity-weighted chưa dùng được qua config hiện tại. Các điểm này chỉ thành ưu tiên implementation sau khi R1 đối chiếu rollout artifacts.

### Roadmap theo phase

| Phase | Mục tiêu | Learning prerequisite | Phụ thuộc | Deliverable / gate |
|---|---|---|---|---|
| **R0** — Research audit/design | Khôi phục môi trường nguồn, provenance, luật, split, metric, budget | [R0](research_iteration_2_learning_roadmap.md#r0--research-audit-and-experimental-design) | Không | Audit/split/hypothesis manifest freeze; nếu source/rights thiếu thì STOP phần phụ thuộc |
| **R1** — Failure analysis | Dùng rollout sẵn có để chỉ ra lúc nào/zone nào/actuator nào làm score tail | [R1](research_iteration_2_learning_roadmap.md#r1--controller-failure-analysis) | R0 | Failure matrix và phép kiểm chứng có thể bác bỏ; mặc định không rerun |
| **R2** — Strong baselines | PID Water/P5/Reference Per-Zone PI/PI+off-hours trên đối chứng đúng | [R2](research_iteration_2_learning_roadmap.md#r2--strong-baseline-reproduction) | R0, R1 | Base controller được chọn theo D3; không có thắng thì giữ P5 |
| **R3** — Decoupled per-zone | Kiểm tra per-zone PI, anti-windup, aggregation, mixed demand, damper allocation | [R3](research_iteration_2_learning_roadmap.md#r3--decoupled-per-zone-control) | R2 | Ablation riêng, finalist pass D3 và D4 mới giữ |
| **R4** — Schedule-aware rules | Warm-up/cooldown, off-hours và trend anticipation bằng thông tin causal | [R4](research_iteration_2_learning_roadmap.md#r4--schedule-aware-and-predictive-rule-based-control) | R3 | Rule-based finalist pass full-horizon/tail gates |
| **R5** — Joint HVAC action | Reset SAT/pressure/economizer/HWS, rồi phối hợp những reset đã qua ablation | [R5](research_iteration_2_learning_roadmap.md#r5--joint-hvac-action-optimization) | R4 | Best supported rule-based policy; nếu không thắng giữ incumbent |
| **R6** — Physics/adaptive | RC/RLS/multi-step dynamics; MPC chỉ khi qua gate mới | [R6](research_iteration_2_learning_roadmap.md#r6--physics-informed-adaptive-control) | Có thể chạy sau R1/R2, độc lập R3–R5 | Prediction + physical + closed-loop gates; FAIL thì STOP MPC |
| **R7** — Residual RL | PPO residual nhỏ trên base đã xác minh, không cần R6 pass | [R7](research_iteration_2_learning_roadmap.md#r7--residual-reinforcement-learning) | R2; tùy chọn bắt đầu từ R3 base | Zero-residual equivalence + small pilot gate; FAIL thì không scale |
| **R8** — Generalization/submission | Chọn model, final validation, đóng gói notebook reproducible | [R8](research_iteration_2_learning_roadmap.md#r8--generalization-model-selection-and-submission) | R5 và/hoặc R6/R7 candidate PASS | One-shot D5; package hợp lệ/offline/<9h; nếu không winner thì giữ base |

## 2. Hai mạch phát triển và các mốc chung

R0–R2 chuẩn bị môi trường, phân tích lỗi và khóa controller nền. Sau đó kế hoạch tách thành hai mạch:

1. **Mạch chính dựa trên quy tắc (R3 → R4 → R5).** Cải tiến điều khiển từng zone và phối hợp AHU, sau đó thử điều khiển theo lịch và tối ưu lệnh HVAC. Mỗi thay đổi phải qua sàng lọc D2 và kiểm định D3/D4 trước khi thay controller nền.
2. **Mạch thử nghiệm mô hình (R6 và R7).** R6 kiểm tra mô hình nhiệt và chỉ mở MPC nếu qua gate. R7 thử PPO residual trên controller nền đã xác minh. R6 và R7 có gate riêng. R7 có thể tiếp tục khi R6 dừng.

R8 hợp nhất kết quả, khóa ứng viên trước khi chấm D5 và đóng gói notebook nếu qua kiểm định. Các liên kết đến `reports/` trỏ tới bằng chứng trong workspace và có thể cần checkout bổ sung để mở trên GitHub.

- **M0 — Audit ready:** source/env, licenses, runtime contract, artifact inventory đầy đủ.
- **M1 — Protocol locked:** D0–D5 manifest, metrics, thresholds, CPU/storage budget và STOP rules được hash trước benchmark.
- **M2 — Failure map:** từng high-score case có time/zone/action evidence; mỗi giả thuyết gắn phép test.
- **M3 — Baseline locked:** P5/PID/reference PI/Pi+off-hours được chấm theo cùng protocol; base chọn bằng development evidence.
- **M4 — Rule architecture:** từng thay đổi R3–R5 đã có unit/integration tests, ablation và independent development gate.
- **M5 — Optional model branch:** R6 hoặc R7 có thể PASS/STOP độc lập; không buộc dùng ML/MPC/RL.
- **M6 — Final freeze:** policy, sources, config, D5 và notebook được khóa, không tuning sau D5.

```mermaid
flowchart TD
    R0[R0 Audit + protocol] --> R1[R1 Failure analysis]
    R1 --> R2[R2 Strong baselines]
    R2 --> R3[R3 Per-zone + coordination]
    R3 --> R4[R4 Schedule-aware rules]
    R4 --> R5[R5 Joint HVAC actions]
    R1 --> R6[R6 RC/RLS dynamics gate]
    R2 --> R6
    R2 --> R7[R7 Residual PPO pilot]
    R3 -. base tùy chọn .-> R7
    R5 --> R8[R8 Final selection + Kaggle]
    R6 -. ứng viên qua gate .-> R8
    R7 -. ứng viên qua gate .-> R8
```

## 3. Task cards

**Command note:** commands marked “planned” do not exist yet; the task must create the named script before invoking it. Commands in this document are future instructions, not commands run in this planning task. New scripts/console prints should support Vietnamese as required by the project AGENTS instructions.

### R0 — Research Audit and Experimental Design

#### R0.1 — Khôi phục đúng source và runtime

- **Mục tiêu / câu hỏi / lý do:** local project có thể chạy lại controller nào trên simulator revision nào? Starter-kit vắng trong workspace; không có simulator thì không thể chạy R2+.
- **Kiến thức nền:** Git commit, virtualenv, lockfile, project overlay và Apache attribution.
- **Phụ thuộc / tái dùng / input:** `README.md`, `docs/repository_audit.md`, overlay, commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, `uv.lock` của official repo.
- **Bước / deliverable:** checkout riêng tại root theo README; kiểm tra detached/pinned commit; chạy overlay installer chỉ vào policy/test files; đồng bộ Python 3.12.13 frozen env ngoài source; ghi `runtime_manifest.json`, `pip freeze`/uv lock hash và đường dẫn data; không sửa simulator.
- **Command / test:** dùng lệnh clone/checkout/overlay đã có trong root `README.md`; sau setup chạy `git -C starter-kit rev-parse HEAD`, `git -C starter-kit status --short`, và `python -m pytest starter-kit/smart_buildings/baselines/hybrid_policy_test.py starter-kit/smart_buildings/baselines/policy_features_test.py -q`.
- **Comparison / acceptance:** HEAD đúng pinned commit, overlay không overwrite source khác, test pass và baseline `Policy` có thể import. Đây là environment check, không benchmark.
- **Chi phí / rủi ro / STOP-GO:** 0 episode, <1 CPU-hour, 2–5 GB disk cache. Dừng nếu lock/dependency không khôi phục hoặc pin source sai; không cập nhật simulator để “sửa cho chạy”.
- [x] Hoàn thành R0.1. Cài Python 3.12.13 theo lockfile, 42 test đạt, P5 và PID Water trả action hợp lệ trên hai topology thật. [Runtime manifest](../../reports/research_iteration_2/r0_1/runtime_manifest.json)

#### R0.2 — Registry artifact và freeze data groups

- **Mục tiêu / RQ:** artifact nào còn tại máy, artifact nào chỉ còn report, seed/strip/station nào đã từng được nhìn thấy?
- **Lý thuyết:** train/dev/tune/test, leakage theo group, hash/provenance và selection bias.
- **Phụ thuộc / reuse / input:** M4/P5/P6 trees, P2 summary CSV, manifests, `configs/validation_folds_v1.yaml`, `reports/submission/final_results.json`.
- **Bước / deliverable:** lập inventory raw/summary theo episode; mark đã dùng D0/D1/transfer/P6; reserve seed ranges và weather groups cho D2–D5; hash split file; nếu không tìm được 5 weather station độc lập, tạo phương án public external weather có license hoặc sửa nhãn validation thành held-out strip.
- **Command / tests:** planned `python research/iteration2/freeze_protocol.py --audit reports/research_iteration_2_audit.json --output configs/research_iteration_2/splits-v1.yaml`; tests kiểm tra group overlap, duplicate scenario, seed reuse, expected pair count và SHA sidecar.
- **Design / baseline / acceptance:** D0/D1 chỉ historical; D2–D5 disjoint theo building seed/weather group; không chia timestep; primary metric/gates/cost được ghi trong config trước run.
- **Chi phí / risk / STOP-GO:** 0 episode, 0 CPU-hour, 0.5–2 GB metadata/index. Nếu final split chưa độc lập hoặc nguồn weather/license chưa rõ, dừng R8 final claim; các task dev vẫn có thể tiếp tục.
- [x] Hoàn thành R0.2 cho protocol theo seed và đoạn thời tiết. [Báo cáo](../../reports/research_iteration_2/r0_2/report.md)

#### R0.3 — Chốt interface, rules và run contract

- **Mục tiêu / RQ:** metadata nào thực sự có ở local policy và Kaggle inference; notebook runtime có đáp ứng rule hiện hành?
- **Lý thuyết:** causality, reproducibility, runtime packaging, license/attribution.
- **Phụ thuộc / reuse / input:** P8 interface report, official `evaluate.py`, `run_environment.py`, Kaggle overview, policies/reference notebooks.
- **Bước / deliverable:** ghi tên/shape observation/action, native bounds, policy API; snapshot competition rules; external notebook source/commit/license register; define standard manifest, episode validator, output language/encoding, output directory/resume policy.
- **Command / tests:** planned `python research/iteration2/audit_runtime.py --starter-kit starter-kit --write reports/research_iteration_2_runtime_audit.json`; test metadata on topology nhỏ/lớn và đối chiếu notebook compile/adapter. Chưa chạy Kaggle submit.
- **Acceptance:** runtime fields được chia runtime-available vs EDA-only; no unsupported future info; notebook <9h/offline target; external code không nhập vào project nếu license không rõ.
- **Chi phí / risk / STOP-GO:** 0 episode, <1 CPU-hour, <1 GB. Nếu Kaggle runtime contract không truy cập được, chỉ dùng documented local interface và đánh dấu rủi ro.
- [x] Hoàn thành R0.3. [Hợp đồng chạy và kiểm tra notebook local](../../reports/research_iteration_2/r0_3/run_contract.md)

### R1 — Controller Failure Analysis

#### R1.1 — Audit/census raw rollout theo case ưu tiên

- **Mục tiêu / RQ:** P5/P4/PID raw time series nào còn để phân tích, cột nào align đủ 8.640 steps?
- **Lý thuyết:** traceability và time-series schema.
- **Phụ thuộc / reuse / input:** P5 finalists trong `experiments/tuning/hybrid-p5-v1`, 54 M4 episodes, P6 diagnostics, P2 per-scenario CSV.
- **Bước / deliverable:** kiểm kê và hash `building_train_1/fairbanks_1`, `building_train_8/fairbanks_8`, ba generated Phoenix pairs, `building_train_7/minneapolis_2`, `building_0500/minneapolis_1`; ghi policy coverage/steps/files/missing columns. Không chạy simulator.
- **Command / tests:** planned `python research/controllers/audit_rollout_artifacts.py --cases configs/research_iteration_2/failure-cases-v1.yaml`; unit tests schema/duplicates/step count, integration đối chiếu một scorer row với summary file.
- **Baseline / gate:** P5 paired với P4/PID khi raw files còn; với P2 chỉ dùng summary score nếu raw missing. Pass khi mọi claim trong report gắn tới artifact path/hash hoặc được ghi “chưa có”.
- **Chi phí / risk / STOP-GO:** 0 episode; parse tối đa ~4 GB raw, 2–4 GB RAM, <1 CPU-hour. Nếu trajectory/PID output mất, không suy diễn mechanics; đề xuất rerun có mục đích ở R2.
- [x] Hoàn thành R1.1. [Báo cáo kiểm kê trace](../../reports/research_iteration_2/r1_1/report.md)

#### R1.2 — Tính comfort, saturation và component timeline

- **Mục tiêu / RQ:** điểm xấu xuất hiện khi comfort violation, startup, mode switch, damper/reheat/HWS saturation hay energy/carbon tăng?
- **Lý thuyết:** degree-hours, deadband, occupied weighting, transition/saturation metrics.
- **Phụ thuộc / reuse / input:** R1.1, raw telemetry, reward/energy/carbon source, official scorer.
- **Bước / deliverable:** tính per-zone/per-AHU timeline; summary startup windows, occupied/off-hours, heat/cool mismatch, HWS demand/pressure, actuator saturation; xuất bảng tail/case cards có unit/timezone. Tách observation/association khỏi causal claim.
- **Command / tests:** planned `python research/controllers/analyze_iteration2_failures.py --cases ... --output reports/research_iteration_2_failure_analysis.md`; unit tests per-step alignment, degree-hours và quantile; test reconciliation với reported scenario reward trong tolerance.
- **Design / baseline / acceptance:** paired case-by-case P5/PID/P4 trên cùng timestamps; include Fairbanks, Phoenix, Minneapolis and generated building. Pass khi metrics truy lại được raw file và mô tả không đổi scorer definition.
- **Chi phí / risk / STOP-GO:** 0 episode; CPU <2h, RAM 2–4 GB, output <1 GB. Nếu logs không có telemetry actuator, ghi “không xác định”; không tạo proxy như measured airflow từ capacity setpoint.
- [x] Hoàn thành R1.2. [Báo cáo comfort và reward](../../reports/research_iteration_2/r1_2/report.md)

#### R1.3 — Bảng giả thuyết và thí nghiệm bác bỏ

- **Mục tiêu / RQ:** limitation nào có evidence ưu tiên đủ mạnh để R2/R3 xử lý trước?
- **Lý thuyết:** mechanism vs correlation, confounder, paired intervention.
- **Phụ thuộc / reuse / input:** R1.1–R1.2, source audit P5.
- **Bước / deliverable:** mỗi dòng có predicted signal, supporting case, falsifying evidence, minimal code change, cohort, baseline, metric, cost, stop threshold. Hypotheses tối thiểu: mean dilution; exclusive AHU mode/mixed demand; delayed startup; max HWS pressure; airflow/economizer coupling; unused occupancy/time.
- **Command / tests:** không benchmark; review checklist cross-check mỗi hypothesis có field/action thật và không dùng future/hidden information.
- **Acceptance:** xếp ưu tiên bằng evidence/cost; mọi hypothesis có phép bác bỏ. Không chọn feature/candidate vì “nghe hợp lý”.
- **Chi phí / risk / STOP-GO:** 0 episode/CPU-hour. Nếu không tìm được evidence, giữ trong backlog, chưa tạo code branch.
- [x] Hoàn thành R1.3. [Bảng giả thuyết và phép bác bỏ](../../reports/research_iteration_2/r1_3/hypotheses.md)

### R2 — Strong Baseline Reproduction

#### R2.1 — Kiểm tra reference notebooks/controller và attribution

- **Mục tiêu / RQ:** có thể học/reproduce từ Hot Loop, Residual PPO, Probe ZT, CPU A/B một cách hợp lệ và tương thích không?
- **Lý thuyết:** license, attribution, reproducibility, version compatibility.
- **Phụ thuộc / reuse / input:** Kaggle page links trong audit, any downloaded `.ipynb`/source, official license/NOTICE.
- **Bước / deliverable:** lấy notebook qua public route được phép; đọc code cells/outputs/referenced deps; trích architecture, features, per-zone, plant coordination, schedule/precondition/off-hours, training/evaluation, negative findings/runtime; ghi từng claim là verified/reported/inferred/missing. Hash source và license; không copy exploit.
- **Command / tests:** `python research/iteration2/audit_reference_notebooks.py --inputs <downloaded-notebooks> --output reports/research_iteration_2_reference_notebooks.md`; tests notebook parser và link/source/attribution records; nếu không tải được, ghi status inaccessible.
- **Baseline / acceptance:** ưu tiên so architecture, không lấy leaderboard score làm baseline local. GO chỉ khi source/license/runtime compatible; nếu chưa thì bỏ reference khỏi reproduction set.
- **Chi phí / risk / STOP-GO:** 0 simulator episode; 1–4h đọc/audit. License mơ hồ = không chép code/model, nhưng có thể mô tả metadata public.
- [x] Hoàn thành R2.1. [Audit notebook và quyết định sử dụng](../../reports/research_iteration_2/r2_1/report.md)

#### R2.2 — Khôi phục đối chứng PID Water và evaluator policy adapter

- **Mục tiêu / RQ:** score lịch sử 0.05787 có tái tạo được trên đúng pinned source; có đủ raw telemetry ở case R1 cần không?
- **Lý thuyết:** policy registry, deterministic episode, interface validation, reward accounting.
- **Phụ thuộc / reuse / input:** baseline report/CSV, P5 run tree, official evaluator/scorer; `starter-kit` R0.1.
- **Bước / deliverable:** trước tiên tìm raw output ở backup; nếu mất, rerun đúng 30 chỉ khi cần full raw comparator hoặc rerun tối đa 12 case R1. Tạo project-owned adapter/runner `research/controllers/evaluate_iteration2.py` để chạy PID/reference candidates bằng official environment mà không sửa simulator; manifest resume/status/validator theo template cũ.
- **Command / tests:** planned `python research/controllers/evaluate_iteration2.py --manifest experiments/research-iteration-2/r2-reference/manifest.json --policy pid_water --workers 2`; tests action shape/bounds, scorer parity, full horizon and resume after partial failure.
- **Comparison / acceptance:** score đúng 30 pairs hoặc case-targeted; đối chiếu P2 `0.05787` nếu protocol/dependency hash giống; khác hash thì báo delta, không ép bằng số cũ. Baseline reference P5 dùng raw/score historical đã ghim.
- **Chi phí / risk / STOP-GO:** 0–30 episodes, 0–12 CPU-hour nếu tối đa 30; 2–4 GB RAM, 1–3 GB disk. Không rerun nếu source output đã đủ; stop nếu simulator/reward revision không khớp.
- [x] Hoàn thành R2.2. 3/3 trace mới hợp lệ, hai ca Fairbanks khớp reward lịch sử. [Báo cáo](../../reports/research_iteration_2/r2_2/progress.md)

#### R2.3 — Reference Per-Zone PI baseline

- **Mục tiêu / RQ:** một PI riêng từng zone, dùng band/action hiện hành, có tốt hơn P5/PID trên cùng pairs không?
- **Lý thuyết:** independent zone loop, PI tuning/anti-windup cơ bản, saturation.
- **Phụ thuộc / reuse / input:** adapter R2.2, official PID/P5, D0/D3; zone features/actions.
- **Bước / deliverable:** implement baseline đơn giản, shared parameters across zones, state reset theo episode; không thêm schedule/RL/dynamics; lưu config/source hashes và action telemetry.
- **Command / tests:** planned `evaluate_iteration2.py --policy reference_zone_pi --manifest ... --workers 2`; unit tests band/deadband, mode reset, zone mapping; chạy smoke ngắn trên topology nhỏ và lớn trước khi chấm điểm.
- **Design / baseline / acceptance:** Dùng 30 cặp public để đối chiếu P5/PID và kiểm tra độ tái lập. Khóa một cấu hình PI trước R2.5. Báo cáo score, comfort, energy và carbon.
- **Chi phí / risk / STOP-GO:** 30 episodes / 259.200 steps, 6–12 CPU-hour; 2–4 GB RAM, 0.5–1 GB output.
- [x] Hoàn thành R2.3. Đủ 30/30 lượt hợp lệ. Điểm PI theo zone 0.05815, PID Water 0.05787 và P5 0.04311. [Kết quả](../../reports/research_iteration_2/r2_3/benchmark.md)

#### R2.4 — PI với off-hours control

- **Mục tiêu / RQ:** setback/shutdown ngoài comfort period có giảm cost/carbon mà không làm xấu startup/comfort tail?
- **Lý thuyết:** occupancy/schedule gating, thermal lag, hysteresis.
- **Phụ thuộc / reuse / input:** R2.3, runtime schedule flags/metadata, R1 startup metrics.
- **Bước / deliverable:** tách chính sách PI+off-hours thành candidate riêng; log lý do off/on; chỉ dùng comfort schedule/observation causal; không hardcode calendar/date/station.
- **Command / tests:** `evaluate_iteration2.py --policy zone_pi_offhours --manifest ... --workers 2`; unit tests comfort transitions/timezone/holidays, initial/final schedule flags, controller reset; smoke topology two sizes.
- **Design / baseline / acceptance:** So sánh trên 30 cặp public với R2.3/P5. Khóa một cấu hình trước R2.5. Đánh giá ứng viên trên D3 theo điểm tổng, startup và tail.
- **Chi phí / risk / STOP-GO:** 30 episodes / 259.200 steps, 6–12 CPU-hour; 2–4 GB RAM, ~0.5–1 GB. Nếu setback làm startup tail tăng quá 10%, STOP.
- [x] Hoàn thành R2.4. [Benchmark D0](../../reports/research_iteration_2/r2_4/benchmark.md) có đủ 30 cặp. PI có setback đạt gate startup trên D0, với điểm trung bình 0.05867 so với 0.05815 của PI thuần.

#### R2.5 — So sánh bốn policy trên D3

- **Mục tiêu / RQ:** PI theo zone hoặc PI có setback ngoài giờ có cải thiện P5 trên nhóm chưa dùng để chọn P5 không?
- **Lý thuyết / lý do:** So sánh theo cặp tách ảnh hưởng controller khỏi độ khó của kịch bản.
- **Phụ thuộc / input / reuse:** D3 đã khóa ở R0, runner R2.2 và cấu hình cố định từ R2.3–R2.4.
- **Bước / deliverable:** Chạy P5, PID Water, PI theo zone và PI có setback trên cùng 12 cặp D3. Lưu manifest, bảng chênh lệch từng cặp và các chỉ số comfort, energy, carbon, runtime.
- **Command / tests:** `evaluate_iteration2.py --manifest <r2-d3-manifest> --policy-set p5,pid_water,reference_zone_pi,zone_pi_offhours --workers 2`; kiểm tra đủ 48 bản ghi, mỗi lượt đủ 8.640 bước và khớp phiên bản scorer.
- **Baseline / acceptance / STOP-GO:** Dùng P5 làm mốc chính và PID Water làm đối chứng. Ứng viên cải thiện điểm trung bình ≥5% và qua gate P90/worst mới đủ điều kiện để chọn. Nếu thiếu kết quả theo cặp, hoàn tất hoặc đánh dấu chưa đủ dữ liệu.
- **Chi phí / rủi ro:** 48 lượt, 414.720 bước, khoảng 10–19 giờ CPU. Cỡ mẫu nhỏ nên ghi mức bất định và tránh chỉnh lại ứng viên dựa trên kết quả này.
- [x] Hoàn thành R2.5. [Benchmark D3](../../reports/research_iteration_2/r2_5/benchmark.md) có đủ 48 lượt và 12 cặp.

#### R2.6 — Chọn và khóa controller nền

- **Mục tiêu / RQ:** controller đơn giản nào là base mạnh nhất trước khi thêm structural changes?
- **Lý thuyết:** model selection, paired diff, threshold/tail metrics.
- **Phụ thuộc / reuse / input:** PID Water, P5, R2.3/R2.4, D3; external notebook audit chỉ thêm nếu license pass.
- **Bước / deliverable:** tổng hợp score/comfort/energy/carbon/runtime; chọn tối đa một rule baseline; khóa config/source hash trước R3; ghi negative results.
- **Command / tests:** scorer existing + `python research/iteration2/select_base.py --manifest ...`; tests score reproduction, policy counts, no D5 path referenced.
- **Acceptance:** Chọn trên bằng chứng D3 của R2.5 với gate điểm và tail. Giữ P5 nếu ứng viên chưa đạt. Kiểm định nhóm ở D4 diễn ra trong nhánh cải tiến tiếp theo.
- **Chi phí / risk / STOP-GO:** 0 new episode nếu dùng R2 runs; 0.5–1 GB report.
- [x] Hoàn thành R2.6. [Quyết định khóa Hybrid P5](../../reports/research_iteration_2/r2_6/benchmark.md) và checksum cấu hình, mã nguồn đã lưu.

### R3 — Decoupled Per-Zone Control

R3 dùng chung tối đa hai suất chạy sâu. Bốn task R3.1/R3.2/R3.4/R3.5 chạy 8 lượt sàng lọc mỗi task, R3.3 chạy 40 lượt. Sau sàng lọc, tối đa hai ứng viên chạy mỗi ứng viên 30 cặp D3 và 18 cặp D4. Trần ứng viên là 168 lượt. Các lượt bổ sung để chạy lại controller đối chứng có dự phòng riêng trong experiment strategy.

#### R3.1 — Per-zone proportional demand trên base

- **Mục tiêu / RQ:** per-zone proportional command giúp zone tail mà không làm actuator chung dao động?
- **Lý thuyết:** shared AHU vs local VAV control, normalized errors, physical bounds.
- **Phụ thuộc / reuse / input:** base khóa R2.6, R1 cases, zone/action extractors.
- **Bước / deliverable:** thêm đúng một proportional zone-demand path; giữ SAT/schedule/HWS logic khác nguyên; action reason log.
- **Command / tests:** `evaluate_iteration2.py --policy zone_p_only --manifest ...`; tests one-hot zone mapping, in-deadband no heat/reheat, range clipping; integration ở 30-zone và 85-zone.
- **Design / baseline / gate:** P5/base; 8 D2 full-horizon screening pairs, finalist D3 then D4; ≥5% gain + tail gate.
- **Chi phí / risk / STOP-GO:** 8 lượt sàng lọc. Chỉ chạy sâu nếu đạt gate và có suất chung của R3.
- [x] Hoàn thành R3.1. STOP tại D2 vì điểm trung bình xấu hơn 0,037%. P theo zone tiếp tục làm đối chứng trong R3.2. [Báo cáo](../../reports/research_iteration_2/r3_1/report.md)

#### R3.2 — Separate heat/cool PI integrators and anti-windup

- **Mục tiêu / RQ:** tách integrator theo zone/mode và anti-windup có giảm overshoot/slow recovery?
- **Lý thuyết:** integral accumulation, derivative scaling, saturation, bumpless transfer.
- **Phụ thuộc / reuse / input:** R3.1, P5 AHU integrator code, R1 saturation cases.
- **Bước / deliverable:** candidate so với R3.1 chỉ thêm tách heating/cooling state + conditional integration hoặc back-calculation; ghi reset semantics.
- **Command / tests:** `evaluate_iteration2.py --policy zone_pi_antiwindup --manifest ...`; tests saturated 100 steps rồi thả demand, mode reversal, episode reset, no integral cross-zone.
- **Design / baseline / gate:** R3.1 paired; 8 D2 screen, finalist D3/D4; primary/tail gates.
- **Chi phí / risk / STOP-GO:** 8 lượt sàng lọc và dùng suất chạy sâu chung nếu được chọn. Kiểm tra đơn vị gain theo bước 5 phút trước khi chạy.
- [x] Hoàn thành R3.2. PASS D2 và D4. STOP tại D3 vì P90 tăng 10,00% so với Hybrid P5, vượt giới hạn 5%. Hybrid P5 được giữ làm controller nền. [Chẩn đoán D2](../../reports/research_iteration_2/r3_2/d2_diagnostics.md) · [Gate D3](../../reports/research_iteration_2/r3_gate/d3_gate.md) · [Gate D4](../../reports/research_iteration_2/r3_gate/d4_progress.md)

#### R3.3 — Tail-aware AHU aggregation

- **Mục tiêu / RQ:** max/P90/capacity-weighted/top-k/mean-tail giảm reward do severe zone mà không overheat/cool cả AHU?
- **Lý thuyết:** mean vs quantile, capacity weights; flow setpoint là capacity proxy chứ không measured airflow.
- **Phụ thuộc / reuse / input:** P5 aggregator, existing mean/max/P90 summaries, R1 per-zone failures.
- **Bước / deliverable:** giữ downstream control không đổi; expose candidates separately: mean, P90, max, capacity-weighted mean, top-k mean, mean+tail blend. Bảo vệ degenerate zero/missing weight.
- **Command / tests:** `evaluate_iteration2.py --policy hybrid_agg_<name> --manifest ...`; unit tests known arrays, percentile/weight semantics, missing/zero capacities; ensure aggregation ID included in hash.
- **Design / baseline / gate:** 5 phương án ngoài mean × 8 cặp D2 = 40 lượt sàng lọc. Mean là đối chứng cố định. Ứng viên qua gate dùng suất chạy sâu chung của R3.
- **Chi phí / risk / STOP-GO:** 40 lượt sàng lọc, khoảng 8–16 giờ CPU. Loại biến thể có trọng số thiếu cơ sở vật lý.
- [x] Hoàn thành R3.3. Capacity-weighted dừng ở tiền kiểm. Bốn biến thể còn lại dừng sau tám ca D2 vì mức giảm điểm trung bình dưới 5%. [Kết quả D2](../../reports/research_iteration_2/r3_gate/d2_screening.md)

#### R3.4 — Mixed heating/cooling và reheat coordination

- **Mục tiêu / RQ:** AHU cooling mode có cần tiếp tục zone heating/reheat trong vùng demand đối nghịch, và lợi ích comfort có bù energy không?
- **Lý thuyết:** simultaneous loads, reheat-after-cooling, central HWS, AHU airflow.
- **Phụ thuộc / reuse / input:** R1 mixed-demand evidence, R2 base, official action constraints.
- **Bước / deliverable:** thử independent per-zone heating/cooling demand với rule rõ ràng cho HWS enable; không ép mixed mode nếu simulator/action semantics không support. Ghi khi reheat tạo gas load hoặc AHU supply conflicts.
- **Command / tests:** `evaluate_iteration2.py --policy mixed_demand_coord --manifest ...`; tests heating-only/cooling-only/simultaneous/neutral zones, HWS enable and action bounds.
- **Design / baseline / gate:** base và R3 best candidate; 8 D2 screen, full D3/D4 nếu pass; yêu cầu improvement và không có severe energy/carbon/tail regression.
- **Chi phí / risk / STOP-GO:** 8 lượt sàng lọc và dùng suất chạy sâu chung nếu được chọn. Dừng trước benchmark nếu reheat thiếu điều kiện vận hành hoặc dữ liệu đầu vào cần thiết.
- [x] Hoàn thành R3.4. STOP sau đủ tám ca D2, mức giảm điểm trung bình 0,40% dưới ngưỡng 5%. [Báo cáo](../../reports/research_iteration_2/r3_4/preparation.md)

#### R3.5 — Adaptive damper allocation

- **Mục tiêu / RQ:** demand/capacity-aware damper distribution cải thiện zone flow mà không đánh đổi ventilation floor?
- **Lý thuyết:** VAV flow limits, max-flow capacity, fan pressure, damper saturation.
- **Phụ thuộc / reuse / input:** R1 airflow/damper telemetry, R2 base, metadata zone airflow capacities.
- **Bước / deliverable:** làm một rule phân bổ lưu lượng theo zone error và capacity; không gọi setpoint là measured flow; coordination chỉ trong bounds.
- **Command / tests:** `evaluate_iteration2.py --policy adaptive_damper --manifest ...`; unit tests minimum airflow, zero demand, capacity sum, variable topology; integration validate action ranges.
- **Design / baseline / gate:** base + same SAT/pressure; 8 D2 screen, D3/D4 finalist; ≥5% primary gain và tail pass.
- **Chi phí / risk / STOP-GO:** 8 lượt sàng lọc và dùng suất chạy sâu chung nếu được chọn. Nếu thiếu phép đo lưu lượng thực, mô tả phương án dựa trên công suất thiết kế.
- [x] Hoàn thành R3.5. STOP sau đủ tám ca D2, mức giảm điểm trung bình 0,42% dưới ngưỡng 5%. [Báo cáo](../../reports/research_iteration_2/r3_5/preparation.md)

### R4 — Schedule-Aware and Predictive Rule-Based Control

Chạy một phương án trên 8 cặp D2 cho mỗi task R4.1–R4.3. Tối đa hai ứng viên dùng chung 96 lượt D3/D4. Trần ứng viên của R4 là 120 lượt.

#### R4.1 — Schedule-aware preheating/precooling

- **Mục tiêu / RQ:** khởi động trước khi comfort period sắp đến có giảm startup penalty không?
- **Lý thuyết:** thermal inertia, comfort_mode_soon, current schedule, causal horizon.
- **Phụ thuộc / reuse / input:** R3 best, R1 startup cases, permitted schedule/observation fields.
- **Bước / deliverable:** rule trigger từ current/soon comfort flags, limit horizon theo observation; log “why preconditioned”.
- **Command / tests:** `evaluate_iteration2.py --policy schedule_precondition --manifest ...`; unit tests soon/missing flags, local time/day transition, no future read.
- **Design / baseline / gate:** R3 best; 8 D2 screen; tối đa hai finalist 30 D3 +18 D4 each; compare comfort gain vs energy/carbon and tail.
- **Chi phí / risk / STOP-GO:** phase cap 120 episodes / 24–48 CPUh. Nếu comfort mode/schedule không được runtime contract cấp ổn định thì không dùng.
- [x] Hoàn thành R4.1. STOP D2 vì khởi động theo lịch giảm điểm trung bình 1,41%, dưới ngưỡng 5%. [Gate R4](../../reports/research_iteration_2/r4/d2_gate.md)

#### R4.2 — Off-hours setback/shutdown

- **Mục tiêu / RQ:** tắt/setback khi không có comfort demand có giảm energy/carbon mà giữ warm-up margin không?
- **Lý thuyết:** occupancy aggregation, setback, hysteresis, thermal time constant.
- **Phụ thuộc / reuse / input:** R4.1 and R1 off-hours timeline, global occupancy limitation.
- **Bước / deliverable:** chọn trước một quy tắc setback từ cờ lịch hoặc occupancy toàn tòa nhà theo trường runtime đã xác minh. So với controller nền trên cùng cặp. Ghi nhận trường hợp occupancy thiếu.
- **Command / tests:** `evaluate_iteration2.py --policy offhours_setback --manifest ...`; tests zero/unknown occupancy, holidays, turn-on thresholds and delayed temperature drop.
- **Design / baseline / gate:** paired R3 best; same screening/finalist protocol; tail/startup gate must pass.
- **Chi phí / risk / STOP-GO:** share R4 budget; stop if unknown occupancy is treated as zero or low occupancy disables safety.
- [x] Hoàn thành R4.2. STOP D2 vì setback ngoài giờ làm điểm trung bình tăng 0,0024%. P90 khởi động bằng đối chứng. [Gate R4](../../reports/research_iteration_2/r4/d2_gate.md)

#### R4.3 — Temperature trend anticipation and comfort margin

- **Mục tiêu / RQ:** recent causal slope and modest margin can anticipate crossings better than current-error logic?
- **Lý thuyết:** derivative noise, trend clipping, margin vs forecast uncertainty.
- **Phụ thuộc / reuse / input:** R4.1–R4.2 screen evidence; zone previous-temperature state; outside-air delta if available.
- **Bước / deliverable:** one bounded-trend candidate; explicit reset, horizon and clamp; schedule flag only if allowed; no learned dynamics in R4.
- **Command / tests:** `evaluate_iteration2.py --policy bounded_trend_rule --manifest ...`; tests constant/sudden trend/noise/outlier and episode reset.
- **Design / baseline / gate:** R3 best; screen 8 pairs, full only if candidate improves under threshold and avoids chatter.
- **Chi phí / risk / STOP-GO:** share R4 budget; if noise causes over-action or false prediction, STOP.
- [x] Hoàn thành R4.3. STOP D2 vì giảm điểm trung bình 0,42% và làm P90 số lần đảo chiều nhanh của AHU tăng 50,03%. [Gate R4](../../reports/research_iteration_2/r4/d2_gate.md)

### R5 — Joint HVAC Action Optimization

Mỗi task R5.1–R5.4 có một ứng viên chạy 8 cặp D2. Tối đa hai ứng viên dùng chung 96 lượt D3/D4. Trần ứng viên của R5 là 128 lượt.

#### R5.1 — Supply-air temperature reset

- **Mục tiêu / RQ:** SAT reset theo zone demand/outdoor temperature giảm cooling energy mà giữ comfort?
- **Lý thuyết:** supply air cooling capacity, mixed-air limit, coil/economizer interaction.
- **Phụ thuộc / reuse / input:** R4 base, R1 SAT/action saturation, official SAT bounds.
- **Bước / deliverable:** implement one bounded reset curve with occupancy/setpoint context allowed; isolate from water/pressure reset.
- **Command / tests:** `evaluate_iteration2.py --policy sat_reset --manifest ...`; tests native min/max, action sign and cold-air limitation.
- **Design / baseline / gate:** same reset controller without SAT change; 8 screen and finalist protocol. Require full-score + tail gate and report energy/carbon.
- **Chi phí / risk / STOP-GO:** 8 lượt sàng lọc. Dừng điều chỉnh nếu SAT không có ảnh hưởng đo được trong điều kiện khảo sát.
- [x] Hoàn thành R5.1. STOP D2 vì không có lần đổi lệnh SAT và điểm bằng Hybrid P5. [Gate R5](../../reports/research_iteration_2/r5/d2_gate.md)

#### R5.2 — Static pressure, recirculation/economizer reset

- **Mục tiêu / RQ:** pressure/recirculation theo demand và OA/return condition có giảm fan load hoặc cooling cost?
- **Lý thuyết:** fan power vs flow/pressure, ventilation minimum, economizer balance.
- **Phụ thuộc / reuse / input:** R1 telemetry, P5 `_command_recirculation`, official physical limits.
- **Bước / deliverable:** chọn trước một thay đổi giữa pressure reset và ước lượng return air theo bằng chứng R1. Chỉ tính trung bình có trọng số lưu lượng khi có phép đo lưu lượng thực. Đối chứng giữ nguyên hai action.
- **Command / tests:** `evaluate_iteration2.py --policy airside_reset --manifest ...`; tests ventilation floor, OA colder/hotter than return, damper saturation, pressure native bounds.
- **Design / baseline / gate:** sàng lọc một ứng viên trên 8 cặp với cùng controller nền. Ứng viên qua gate dùng suất chạy sâu chung.
- **Chi phí / risk / STOP-GO:** share R5 cap. Nếu action simulator tự áp ràng buộc khác giả định, STOP và update mechanism report trước.
- [x] Hoàn thành R5.2. STOP D2 vì không có lần đổi lệnh áp suất gió và điểm bằng Hybrid P5. [Gate R5](../../reports/research_iteration_2/r5/d2_gate.md)

#### R5.3 — Demand-based hot-water reset

- **Mục tiêu / RQ:** pump pressure/supply-water temperature theo reheat demand cải thiện energy/carbon mà không làm heating tail?
- **Lý thuyết:** boiler/coil transfer, pump differential pressure, valve authority, reset curve.
- **Phụ thuộc / reuse / input:** R1 HWS/reheat saturation, P5 water reset, official native limits and reward cost.
- **Bước / deliverable:** chọn trước một thay đổi giữa pump pressure reset và water-temperature reset theo bằng chứng R1. Ghi valve opening, HWS state và zone shortfall.
- **Command / tests:** `evaluate_iteration2.py --policy hws_reset --manifest ...`; tests no heat, low/moderate/high demand, valve authority and bounds.
- **Design / baseline / gate:** so với controller nền trên 8 cặp. Chỉ đề cử chạy sâu nếu startup, nhóm lạnh và điểm tổng qua gate.
- **Chi phí / risk / STOP-GO:** share R5 cap; stop if reduced pressure starves coil/comfort or reward improvement comes from invalid simulator behavior.
- [x] Hoàn thành R5.3. STOP D2 vì giảm điểm tổng 0,023% và điểm nhóm lạnh 0,053%, đều dưới ngưỡng 5%. [Gate R5](../../reports/research_iteration_2/r5/d2_gate.md)

#### R5.4 — Joint candidate search và ablation

- **Mục tiêu / RQ:** các reset độc lập có tương tác tích cực/tiêu cực khi phối hợp?
- **Lý thuyết:** constrained search, interaction effect, ablation design.
- **Phụ thuộc / reuse / input:** chỉ R5.1–R5.3 components đã pass riêng; frozen D3.
- **Bước / deliverable:** khóa trước một tổ hợp từ các thành phần qua sàng lọc rồi chạy 8 cặp D2. Dùng kết quả từng thành phần trên cùng cặp để phân tích tương tác. Ghi tổ hợp đủ điều kiện chạy D3/D4.
- **Command / tests:** `python research/controllers/tune_iteration2_actions.py --manifest ... --max-finalists 2`; tests deterministic generation/config hashes, action constraints, full-scenario pairing.
- **Acceptance:** joint candidate đạt primary ≥5% trên D3, confirm D4, P90/worst bounds, no physical violations. Nếu không, giữ single best component/base.
- **Chi phí / risk / STOP-GO:** tổng R5 tối đa 128 lượt ứng viên, khoảng 26–52 giờ CPU. Dừng nếu hết ứng viên đạt gate.
- [x] Hoàn thành R5.4 theo nhánh STOP. Không có reset độc lập qua gate, vì vậy giữ Hybrid P5. [Gate R5](../../reports/research_iteration_2/r5/d2_gate.md)

### R6 — Physics-Informed Adaptive Control

#### R6.1 — Data/protocol cho RC/RLS

- **Mục tiêu / RQ:** transition P6 hiện có bao phủ đủ zone/building/action regimes cho model vật lý?
- **Lý thuyết:** lumped RC network, state/disturbance/action, parameter identifiability.
- **Phụ thuộc / reuse / input:** 30 episode P6, P6 manifest/folds, R1 actuator coverage; new independent seeds only if missing coverage.
- **Bước / deliverable:** inspect labels/sensors/provenance; choose simple model and bound parameters before fit; define held-out folds, persistence and Ridge/HGB baselines.
- **Command / tests:** planned `python research/model/prepare_rc_dataset.py --manifest experiments/model/dynamics-p6-v1/manifest.json`; tests no future feature leak, group-disjoint folds, bounded features.
- **Acceptance:** tái tạo được manifest dữ liệu. Nếu thiếu độ phủ, thu tối đa 24 lượt bổ sung. Dừng nếu vẫn không nhận diện được tham số hoặc thiếu độ phủ.
- **Chi phí / risk:** 0–24 lượt, tối đa khoảng 9,6 giờ CPU mô phỏng. Bảng dữ liệu dự trù 4–8 GB RAM.
- [x] Hoàn thành R6.1. 30 episode đã kiểm checksum và hai fold có đủ độ phủ để fit mô hình ngoại tuyến. [Báo cáo](../../reports/research_iteration_2/r6_1/report.md)

#### R6.2 — Fit RC/RLS/multi-step candidates

- **Mục tiêu / RQ:** constrained physical model or multi-step objective có cải thiện rollout so với baselines?
- **Lý thuyết:** recursive least squares, forgetting factor, multi-step loss, state initialization.
- **Phụ thuộc / reuse / input:** R6.1 approved dataset and exact P6 negative results.
- **Bước / deliverable:** fit one simple RC/RLS then at most one multi-step alternative; produce parameters/diagnostics and all horizons (1/3/6/12/24 if supported).
- **Command / tests:** `python research/model/train_rc_dynamics.py --config configs/research_iteration_2/r6-dynamics-v1.yaml`; tests finite/bounded params, reset, one-step equivalence, physical ranges.
- **Baseline/gate:** persistence, Ridge, HGB; leave-building and leave-weather groups; six-step gate must beat persistence and best linear baseline on every fold, with ≥5% margin recommended.
- **Chi phí / risk / STOP-GO:** reuse data; fitting target ≤1 CPU-hour based on prior 727s P6 train/eval report; no simulator episode unless R6.1 approved additional data.
- [x] Hoàn thành R6.2 với kết quả STOP. RC thua persistence ở horizon 6 trên cả hai fold. [Báo cáo](../../reports/research_iteration_2/r6_2/report.md)

#### R6.3 — Closed-loop control eligibility test

- **Mục tiêu / RQ:** predictor qua gate có cải thiện HVAC closed loop khi dùng cho MPC không?
- **Lý thuyết:** receding horizon, action constraints, model bias accumulation, safety fallback.
- **Phụ thuộc / reuse / input:** R6.2 prediction gate pass; base policy R2/R5; D4.
- **Bước / deliverable:** build tiny candidate set MPC only, bounded horizon/action; compare base on same episodes; log optimizer feasibility, runtime and fallback.
- **Command / tests:** `evaluate_iteration2.py --policy rc_mpc_pilot --manifest ...`; tests action bounds, solver timeout/fallback, no hidden future input.
- **Acceptance:** >=5% full-horizon D4 improvement with tail gate, no infeasible action/runtime violation. Prediction pass alone is insufficient.
- **Chi phí / risk / STOP-GO:** tối đa 12 cặp D4 × 2 policy = 24 lượt, khoảng 4,8–9,6 giờ CPU. Nếu trượt gate dự báo hoặc điều khiển vòng kín, giữ controller dựa trên quy tắc.
- [x] Đóng R6.3 theo gate STOP của R6.2. Không chạy MPC D4. [Quyết định](../../reports/research_iteration_2/r6_2/report.md#r63--quyết-định)

### R7 — Residual Reinforcement Learning

#### R7.1 — Simulator wrapper và zero-residual equivalence

- **Mục tiêu / RQ:** rollout wrapper có tái tạo chính xác base policy trước khi PPO không?
- **Lý thuyết:** MDP step/reset, action conversion, reward timing.
- **Phụ thuộc / reuse / input:** R2/R3 selected base, official `Policy` interface, transition collector.
- **Bước / deliverable:** create isolated wrapper; zero residual output returns base action exactly; compare trajectory/rewards to official evaluator.
- **Command / tests:** `python research/rl/validate_residual_wrapper.py --policy <base_id> --scenarios ...`. Kiểm tra action, reset, terminated/truncated, shape và bounds. Chọn hai cặp có trace đối chứng đúng hash, một topology nhỏ và một lớn, ưu tiên khác chế độ khí hậu.
- **Acceptance:** no PPO until action-by-action and reward equivalence pass for topology small/large and hot/cold cases.
- **Chi phí / risk / STOP-GO:** 2 lượt đầy đủ, khoảng 0,4–0,8 giờ CPU. Dừng nếu thiếu trace đối chứng phù hợp hoặc wrapper sai khác ngoài tolerance.
- [x] Hoàn thành R7.1. PASS trên hai ca đủ 8.640 bước mỗi ca, tương ứng 27 zone/3 AHU và 179 zone/18 AHU. Action và reward khớp với Hybrid P5 khi residual bằng 0. [Biên nhận](../../reports/research_iteration_2/r7_1/results.json)

#### R7.2 — Bounded residual architecture

- **Mục tiêu / RQ:** shared zone/AHU/plant modules xử lý variable-size building mà không phụ thuộc index?
- **Lý thuyết:** parameter sharing, permutation invariance, masking, centralized critic.
- **Phụ thuộc / reuse / input:** wrapper R7.1, selected base policy and action spec.
- **Bước / deliverable:** continuous-only residual actor; zero output init; `clip(base+delta)`; shared entities and aggregation; fixed base discrete actions. Include model size/inference profiling.
- **Command / tests:** planned `python -m pytest research/rl/tests/test_residual_policy.py -q`; tests permutation, variable 30/85 zones, 3/9 AHU, zero residual, bounds/finiteness and serialization.
- **Acceptance:** all unit/integration tests pass, model under runtime budget; no data-dependent hidden ID input.
- **Chi phí / risk / STOP-GO:** 0 sim training episode; 1–3 GB RAM; if permutation/zero init fails, don't train.
- [x] Hoàn thành R7.2. Actor giới hạn residual trong ±0,10 và có 1.640 tham số. Bộ kiểm thử trước huấn luyện đạt 12/12. [Kiến trúc và latency](../../reports/research_iteration_2/r7_2/preparation.md)

#### R7.3 — PPO small pilot

- **Mục tiêu / RQ:** PPO residual có thể học cải thiện nhỏ, ổn định trên generated-building development?
- **Lý thuyết:** PPO clipped objective, value function/advantage, policy entropy, reward scaling.
- **Phụ thuộc / reuse / input:** R7.1–R7.2 pass, base selected, D2 training and D3 dev split locked.
- **Bước / deliverable:** tổng tối đa 100.000 transitions cho ba seed. Lưu checkpoint, giữ action rời rạc của controller nền và đánh giá ba seed cùng controller nền trên hai cặp D3 đã chọn trước.
- **Command / tests:** `python research/rl/train_residual_ppo.py --config configs/research_iteration_2/r7-ppo-pilot.yaml --max-transitions 100000`; tests deterministic rollout/NaN guard/checkpoint resume.
- **Baseline/gate:** zero-residual base; ≥5% D3 score improvement; P90/worst, action and 3-seed consistency pass.
- **Chi phí / risk / STOP-GO:** 100k transitions (~12 episode equivalents) + 8 full dev episodes, 4–8 CPUh simulation +1–4 train; no millions. If CPU convergence/validation fails, STOP.
- [x] Hoàn thành R7.3. Đã huấn luyện 100.000 transition trên 3 seed và xác minh 8 lượt D3. Seed tốt nhất giảm điểm 0,66%, dưới ngưỡng 5%. [Gate R7](../../reports/research_iteration_2/r7_4/d3_gate.md)

#### R7.4 — Pilot validation/scale decision

- **Mục tiêu / RQ:** candidate đã pass pilot có ổn định trên independent generated buildings/weather không?
- **Lý thuyết:** generalization, run-to-run variance, tail risk, checkpoint selection.
- **Phụ thuộc / reuse / input:** R7.3 pilot ledger, frozen D4 subset, current base.
- **Bước / deliverable:** đánh giá đủ 8.640 bước trên ba cặp D4 cho từng seed và controller nền. Báo cáo tail, comfort, energy, carbon, runtime và quyết định có đề xuất pilot lớn hơn hay không. Cỡ mẫu pilot chỉ đủ cho quyết định tiếp tục thử nghiệm.
- **Command / tests:** `python research/rl/evaluate_residual.py --manifest ... --checkpoints ... --workers 1`; validate all episodes/hashes before scorer.
- **Acceptance:** D4 improvement and tail gates pass. Chỉ khi đó đề xuất budget scale riêng; không tự tăng training trong task này.
- **Chi phí / risk / STOP-GO:** tối đa 12 additional full episodes (2.4–4.8 CPUh); metric collapse/negative seed => STOP, retain base.
- [x] Hoàn thành R7.4 theo nhánh STOP. Pilot trượt D3, vì vậy giữ Hybrid P5 và đóng nhánh R7 trước D4. [Quyết định](../../reports/research_iteration_2/r7_4/final_gate.json)

### R8 — Generalization, Model Selection and Submission

#### R8.1 — Freeze D5 independent final

- **Mục tiêu / RQ:** D5 thực sự chưa dùng để feature/parameter/model choice chưa?
- **Lý thuyết:** untouched final test, group shift, external data provenance.
- **Phụ thuộc / reuse / input:** R0 split registry, R5/R6/R7 frozen candidates, external weather license if required.
- **Bước / deliverable:** create D5 30 pair manifest, 6 new building seeds ×5 new weather stations/groups, lock checksums. Nếu không tạo được station-disjoint weather hợp lệ, công bố fallback name là held-out strip/building chứ không claim final unseen station.
- **Command / tests:** `python research/iteration2/freeze_final_manifest.py --output configs/research_iteration_2/d5-final.yaml`; tests no seed/weather overlap with D0–D4 and no manifest mutation.
- **Acceptance:** D5 locked trước khi candidate scores được đọc; source/license OK; official scenario count/horizon matched.
- **Chi phí / risk / STOP-GO:** tạo file 0 sim episode; external-weather prep 2–8h. Nếu station group không độc lập, D5 claims thu hẹp hoặc hoãn.
- [x] Hoàn thành R8.1 cho phạm vi tòa nhà và đoạn thời tiết chưa thấy. Đã khóa 30 kịch bản trước khi có kết quả chọn controller. [Báo cáo](../../reports/research_iteration_2/r8_1/report.md)

#### R8.2 — Final paired controller comparison

- **Mục tiêu / RQ:** candidate nào có evidence tốt nhất trên independent final groups?
- **Lý thuyết:** paired scoring, tail risk, selection bias.
- **Phụ thuộc / reuse / input:** D5 locked; incumbent plus tối đa 2 finalists đã qua D4.
- **Bước / deliverable:** chạy incumbent và finalists trên cùng 30 pair, đủ steps; report mean/median/P90/worst/comfort/energy/carbon/runtime; bootstrap theo groups.
- **Command / tests:** `evaluate_iteration2.py --manifest ... --policy-set incumbent,finalist --workers 2`; tests 30×2=60 validation records, all 8640, scorer/checksums.
- **Acceptance:** ≥5% primary gain vs base, D4 direction consistent, tail P90 ≤+5% and worst ≤+10%, no invalid action. Nếu fail/inconclusive, giữ incumbent và không tune theo D5.
- **Chi phí / risk / STOP-GO:** 60 episodes /518.400 steps, 12–24 CPUh, 2–4 GB RAM, 1–2 GB output.
- [ ] Hoàn thành R8.2. Đã dừng runner theo yêu cầu sau 15/30 ca hợp lệ. [Báo cáo tại thời điểm dừng](../../reports/research_iteration_2/phase_results_at_stop.md#r8--đánh-giá-cuối-và-notebook--dừng-theo-yêu-cầu)

#### R8.3 — Package notebook và offline runtime validation

- **Mục tiêu / RQ:** notebook có tự chứa và chạy inference local/Kaggle contract trong ≤9h?
- **Lý thuyết:** packaging, import boundary, CPU/memory runtime, deterministic prediction.
- **Phụ thuộc / reuse / input:** selected model/source/config hashes, P8 notebook builder/validator, competition rules snapshot.
- **Bước / deliverable:** tạo notebook mới giữ source manifest/license attribution; compile cells, validate local scenarios small/large; run representative offline workload; không tải internet/package.
- **Command / tests:** reuse `research/submission/build_notebook.py`, `validate_notebook.py`; unit tests notebook source/hash, action interface/bounds, no network install; local runtime under conservative cap.
- **Acceptance:** embedded code/config hashes match selected source; successful full local validation; budget <=9h when estimated on CPU; use only API fields allowed.
- **Chi phí / risk / STOP-GO:** 0 full competition episodes; 8 local validation episodes existed in P8; add only required checks, ~1–3h. Runtime risk on Kaggle hardware remains until actual commit run.
- **Mốc tạm dừng theo yêu cầu người dùng:** Khi R8.3 có notebook đạt kiểm định offline và ngưỡng runtime, gửi notebook cùng báo cáo D5 để người dùng tự nộp thử. Tạm dừng công việc sau mốc này và chờ kết quả người dùng cung cấp trước khi tiếp tục phần đối chiếu Kaggle của R8.4.
- [ ] Hoàn thành R8.3.

#### R8.4 — Matched PID Water Kaggle comparator và report closeout

- **Mục tiêu / RQ:** P5 có thắng reference PID trên cùng hidden evaluation không?
- **Lý thuyết:** matched control, notebook submission, limits of public leaderboard.
- **Phụ thuộc / reuse / input:** R8.3 notebook package; user has to manually trigger Kaggle submission.
- **Bước / deliverable:** package PID Water baseline notebook with same inference interface; ask user to submit manually; record screenshot/score/version only after user provides evidence; no auto API submission. Write final Iteration 2 summary with positive and negative results.
- **Command / tests:** run local notebook validation; no Kaggle submission command. Confirm notebook run from Kaggle UI with user-controlled submit.
- **Acceptance:** matched Kaggle result only if both use same version/runtime evaluation conditions; otherwise label comparison unavailable. Preserve old score and reports.
- **Chi phí / risk / STOP-GO:** no local episodes if using old baseline; one Kaggle notebook run consumes platform runtime. Stop any conclusion based on unmatched score.
- [ ] Hoàn thành R8.4.

## 4. Task ordering rule

Chỉ bắt đầu **một task card** mỗi lượt. Task chỉ được đánh dấu xong khi deliverables, tests/validator, experiment budget and acceptance conditions của chính task đó đạt; sau đó cập nhật report/checklist rồi mới chuyển task tiếp theo. Tests/benchmark command trong plan là lệnh tương lai, không được chạy trong planning task.

## 5. Task đầu tiên nên làm

**R3 — Sàng lọc thay đổi cấu trúc controller.** Dùng Hybrid P5 đã khóa ở R2.6 làm đối chứng và áp dụng gate D2/D3/D4 cho các ứng viên.

## 6. Tài liệu đi kèm

- [Repository audit](research_iteration_2_audit.md)
- [Experimental protocol và compute plan](research_iteration_2_experiment_strategy.md)
- [Learning roadmap](research_iteration_2_learning_roadmap.md)
- Historical P1–P8 giữ ở [implementation plan](implementation_plan.md) và [full implementation report](../../reports/full_implementation_report.md).
