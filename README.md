# NeurIPS 2026 Smart Buildings — Điều khiển HVAC

Dự án xây bộ điều khiển HVAC để giữ tiện nghi trong khi giảm chi phí năng lượng và phát thải. Điểm mỗi bước kết hợp tiện nghi 60%, chi phí năng lượng 20% và carbon 20%. Điểm càng thấp càng tốt. Các điểm local, sàng lọc, dev và Kaggle được ghi kèm tập chấm để so sánh đúng điều kiện.

[**T14 · Chọn giờ khởi động theo trạng thái**](reports/t14/README.md) · [**Báo cáo v23c A–H và điểm Kaggle**](reports/v23c/README.md) · [Luồng thử nghiệm và kết quả](docs/FLOW.md) · [Sổ thử nghiệm đang theo dõi](docs/experiments/README.md) · [Tiến độ từng phase](#kết-quả-từng-phase) · [Lịch sử HVAC](docs/VERSIONS.md) · [Danh mục notebook](kaggle_submission/README.md) · [Kiến trúc](docs/ARCHITECTURE.md)

<!-- hvac-versions:start -->
## Phương pháp và kết quả

| Phương pháp | Bản cha | Kết quả local (điểm thấp hơn tốt hơn) | Kaggle | Quyết định |
|---|---|---|---:|---|
| [v3 · Tối ưu CMA-ES](reports/versions/v3.md) | v2 | Dev 14 cặp −1,594% | 0.00944 | Đối chứng cho các nhánh từ v3 |
| [v4 · Tắt AHU cuối ca](reports/versions/v4.md) | v3 | Dev 14 cặp −0,128% | 0.00953 | Cải thiện dev, điểm Kaggle cao hơn v3 |
| [v6 Rule · Làm mát trước giờ](docs/experiments/preflush.md) | v3 | Pilot Denver −2,41%; Phoenix 4 hòa | **0.00941** | **Nền cho thử nghiệm mới** |
| [v6 ML · Học thời điểm làm mát](docs/experiments/preflush.md) | v3 | Pilot Denver −2,13%; Phoenix 4 hòa | **0.00941** | Hòa Rule ở độ chính xác hiển thị |
| [v8 · Nước nóng theo tải coil](docs/experiments/coil-hot-water.md) | v3 | Pilot 2 ca −0,118%; gas Atlanta −1,134% | 0.00944 | Đối chứng cho bản ghép |
| [v9 · Áp suất quạt trung gian](docs/experiments/fan-pressure.md) | v3 | Pilot 3 ca −0,0353%; điện quạt −0,541 kWh/ca | 0.00943 | Tốt hơn v3 0,106% |
| [v10 · Preflush + coil](docs/experiments/preflush-coil-hot-water.md) | v6 Rule | Pilot 2 ca −0,057% so với Rule sau bù nhiệt; bồn Phoenix 8 lệch 6,156 K | **0.00941** | Hòa v6 Rule ở độ chính xác hiển thị; trượt tiêu chí hồi phục |
| [Geometry Prior + RLS](docs/experiments/v6-geometry-rls.md) | v6 Rule | Pilot 3 ca, điểm đã bù B−A +0,303%, C−A +0,165%, C−B -0,138% | — | Dừng vì phạt tiện nghi ở Denver |
| [Áp suất quạt trung gian trên v6 Rule](docs/experiments/v6-fan-pressure.md) | v6 Rule | Pilot 3 cặp −0,176408 kWh quạt/ca, −1,41098e−06 điểm/bước | — | Dừng vì vượt dung sai tiện nghi |
| [SAT trung gian sau preflush](docs/experiments/v6-sat-midpoint.md) | v6 Rule | Pilot 3 cặp hồi phục, +1,27804e−07 điểm/bước | — | Dừng vì tăng điểm và vượt dung sai tiện nghi Denver |

[Hướng đã dừng và kế hoạch](docs/experiments/README.md) · [Dữ liệu cho world model](docs/experiments/world-model-preflush.md)

<details><summary>Lịch sử phiên bản đã đăng ký và điểm dev</summary>

Tốt nhất trong các policy đã đăng ký ở bảng dưới · `v6` đạt **0.00941** trên Kaggle.

[Điểm Kaggle của toàn bộ bài nộp, gồm hai bản v6](docs/experiments/kaggle-results.md) · [Bản nền và kế hoạch thử tiếp](docs/experiments/README.md)

| Bản | Thay đổi | Dev (14 cặp) | Kaggle | Quyết định |
| --- | --- | ---: | ---: | --- |
| [`v0`](reports/versions/v0.md) | HBD nguyên bản | 0.00939262 | 0.00953 | giữ |
| [`v1`](reports/versions/v1.md) | Tách HBD thành các module | 0.00939262 | 0.00953 | giữ |
| [`v2`](reports/versions/v2.md) | Chốt áp suất làm mát khi trời nóng | 0.00937526 | — | giữ |
| [`v3`](reports/versions/v3.md) | Bộ tham số CMA-ES g04-06 (15 tham số) | 0.00922580 | 0.00944 | giữ |
| [`v4`](reports/versions/v4.md) | Tắt AHU ở bước cuối ca tiện nghi | 0.00921402 | 0.00953 | giữ |
| [`v5`](reports/versions/v5.md) | Hạ điểm đặt nước nóng trong giờ cuối khi van còn dư | 0.00921402 | — | loại |
| [`v6`](reports/versions/v6.md) | Làm mát sớm theo quy tắc đã chấm Kaggle | 0.00904781 | 0.00941 | giữ |
| [`v7`](reports/versions/v7.md) | Ghép bước cuối ca và làm mát sớm | 0.00903540 | 0.00950 | loại theo điểm Kaggle public |
| [`v8`](reports/versions/v8.md) | Điểm đặt nước nóng 4C theo tải coil | — | 0.00944 | giữ làm đối chiếu |
| [`v9`](reports/versions/v9.md) | Áp suất quạt trung gian | — | 0.00943 | giữ làm biến thể v3 |
| [`v20`](reports/versions/v20.md) | Chốt v6_preflush làm nền cho CMA-ES lượt 3 | — | — | dùng làm nền T6 |

Điểm v1 kế thừa v0 vì hai policy khớp lệnh từng byte trên hai tòa thử. Điểm Kaggle của v0 và v3 lấy từ các notebook đã nộp có lệnh tương đương.

[Bảng đầy đủ gồm sàng lọc, kết quả bị loại và báo cáo từng phiên bản](docs/VERSIONS.md)

</details>
<!-- hvac-versions:end -->

## Kết quả từng phase

### Lộ trình triển khai P1–P8

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| P1 · Kiểm kê dữ liệu | Kiểm tra kịch bản, topology, thời tiết và giao diện simulator. | Khóa tập 30 cặp public, mỗi cặp 8.640 bước, với tòa từ 30 đến 85 phòng. [EDA](reports/eda/report.md) |
| P2 · Bộ điều khiển đối chứng | Chấm 5 bộ điều khiển chuẩn trên 30 cặp public. | Hoàn tất 150 lượt. PID Water có điểm thấp nhất trong nhóm chuẩn, **0.05787**. [Báo cáo](reports/baselines/baseline-reference-30x8640-v1.md) |
| P3 · Đặc trưng và giao diện | Đọc quan sát theo tên trường và ánh xạ lệnh theo `action_spec`. | Kiểm tra xử lý số phòng và AHU thay đổi theo tòa. [Kế hoạch triển khai](docs/implementation_plan.md) |
| P4 · Hybrid HVAC | Ghép điều khiển AHU, từng phòng và nước nóng. | **0.04653** trên 30 cặp public. Qua kiểm định theo nhóm tòa và thời tiết M4. [Chấm P4](reports/controllers/hybrid-p4-v1.md) · [Holdout M4](reports/controllers/hybrid-m4-grouped-holdout-v1.md) |
| P5 · Tinh chỉnh Hybrid | Chấm các cấu hình và khóa `reheat_mode=binary`. | **0.04311** trên 30 cặp public, giảm **7,36%** so với P4. [Báo cáo](reports/tuning/hybrid-p5-v1.md) |
| P6 · Mô hình nhiệt | Thu 259.200 bước từ 30 lượt và đánh giá Ridge/HGB theo nhóm tòa, thời tiết. | HGB dự báo một bước tốt hơn đối chứng, nhưng trượt điều kiện dự báo 6 bước. [Báo cáo](reports/model/dynamics_validation.md) |
| P7 · Quyết định MPC | Dùng kiểm định P6 để quyết định có tích hợp MPC. | Dừng hướng MPC và giữ Hybrid P5. [Báo cáo](reports/generalization.md) |
| P8 · Đóng gói Kaggle | Nhúng Hybrid P5 vào notebook và xác minh lệnh trên 8 kịch bản. | Lượt Kaggle Hybrid P5 đạt **0.05893**. [Báo cáo](reports/submission/final.md) |

[Tổng kết lộ trình P1–P8 và giới hạn các phép so sánh](reports/full_implementation_report.md)

### Research Iteration 2 · R0–R8

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| R0 · Khóa môi trường | Ghim starter kit, Python 3.12.13 và các tập kiểm thử. | 42 test đạt. Sinh và xác minh 56 kịch bản D2–D4. [Báo cáo](reports/research_iteration_2/r0_2/report.md) |
| R1 · Phân tích ca yếu | Bóc tách tiện nghi, năng lượng và lịch chạy trên 15 trace. | Xác định các giả thuyết cho điều phối AHU, khởi động và reset lệnh. [Báo cáo](reports/research_iteration_2/r1_2/report.md) |
| R2 · Khóa đối chứng | Chấm Hybrid P5, PID Water và hai biến thể PI trên 12 cặp D3. | Giữ P5 với **0.05251**, so với PID Water **0.05780** và PI **0.05676**. [Báo cáo](reports/research_iteration_2/r2_5/benchmark.md) |
| R3 · Điều khiển theo phòng | Chấm PI có anti-windup và các cách gộp tải AHU trong 216 lượt. | PI giảm **21,74%** trên D4, nhưng P90 D3 tăng **10,00%** và vượt ngưỡng **5%**. Giữ P5. [Gate D3](reports/research_iteration_2/r3_gate/d3_gate.md) · [Chấm D4](reports/research_iteration_2/r3_gate/d4_progress.md) |
| R4 · Lịch và xu hướng nhiệt | Thử khởi động sớm, setback và đón trước xu hướng trong 32 lượt D2. | Khởi động sớm tốt nhất, giảm **1,41%**. Dừng tại D2 với ngưỡng giảm **5%**. [Báo cáo](reports/research_iteration_2/r4/d2_gate.md) |
| R5 · Reset lệnh HVAC | Thử reset nhiệt gió cấp, áp suất và nước nóng trong 32 lượt D2. | Reset nước nóng giảm **0,023%**. Dừng tại D2. [Báo cáo](reports/research_iteration_2/r5/d2_gate.md) |
| R6 · Mô hình RC | So dự báo nhiệt độ 30 phút với mốc giữ nguyên nhiệt độ. | Mô hình thua đối chứng ở cả hai nhóm kiểm định. Dừng trước MPC vòng kín. [Báo cáo](reports/research_iteration_2/r6_2/report.md) |
| R7 · Residual PPO | Huấn luyện 100.000 transition và kiểm tra trên D3. | Seed tốt nhất giảm **0,66%**. Pilot dừng tại D3. [Báo cáo](reports/research_iteration_2/r7_4/d3_gate.md) |
| R8 · Đánh giá cuối | Khóa 30 ca D5 và kiểm tra notebook PID Water đối chứng. | Dừng D5 sau **15/30 ca** theo yêu cầu. PID Water khớp **17.280 lệnh** offline, chưa có điểm Kaggle. [Báo cáo từng phase](reports/research_iteration_2/phase_results_at_stop.md) |

[Kế hoạch R0–R8](docs/research_iteration_2_plan.md) · [Chiến lược chia tập](docs/research_iteration_2_experiment_strategy.md) · [Lộ trình kiến thức](docs/research_iteration_2_learning_roadmap.md)

### Nghiên cứu nhận biết phòng trống · P0–P6

| Phase | Làm gì | Kết quả |
| --- | --- | --- |
| P0 · ColdTank | Khóa đối chứng Round 2. | Kaggle **0.00984**. [Báo cáo](reports/occupancy/p0.md) |
| P1 · Bộ ghi quan sát | Ghi cảm biến, hành động và nhãn người từng phòng. | Qua **6/6 kiểm thử** và xác minh tổng người quan sát trễ một bước. [Báo cáo](reports/occupancy/p1.md) |
| P2 · Dữ liệu có nhãn | Sinh lượt mô phỏng 7 ngày qua năm khí hậu. | Xác minh **100 lượt** đầu tiên, gồm 80 lượt huấn luyện và 20 lượt chọn mô hình. [Báo cáo](reports/occupancy/p2.md) |
| P3 · Nhận biết phòng trống | So các mô hình và mở rộng tập huấn luyện. | Mức phủ cao nhất khi bỏ điều kiện lợi ích đạt **0,095%**, dưới mục tiêu **50%**. [Báo cáo](reports/occupancy/p3_expanded.md) |
| P4 · Nới dải nhiệt | Thử nới nhiệt độ ở phòng được nhận diện trống. | Trên năm khí hậu, các mức nới chưa cùng đạt ngưỡng tiết kiệm và giới hạn phạt tiện nghi. [Báo cáo](reports/occupancy/p4_5.md) |
| P5 · Xác nhận D5 | Chấm nới **1,5 K** đến 19:00. | Điểm giảm **0,211%** trên **30 cặp** D5. [Báo cáo](reports/occupancy/p5_2.md) |
| P6 · Đóng gói Kaggle | Nhúng mô hình và ngưỡng đã khóa. | Kaggle **0.00980**, so với P0 **0.00984**. [Báo cáo](reports/occupancy/p6.md) |

[Kế hoạch nhận biết phòng trống](docs/occupancy_inference_plan.md) · [Danh mục notebook](kaggle_submission/README.md)

## Chạy nhanh HVAC

Trong môi trường R2 và workspace có các bộ dữ liệu nghiên cứu, chạy từ gốc repo.

```powershell
..\.venv-r2\Scripts\python.exe -X utf8 -m tools.run_version v4 --suite screen
..\.venv-r2\Scripts\python.exe -X utf8 -m tools.build_notebook v4
..\.venv-r2\Scripts\python.exe -X utf8 -m tools.update_versions
```

`screen` dùng 5 cặp, còn `dev` dùng 14 cặp. `build_notebook` sinh notebook từ policy và đối chiếu lệnh trước khi ghi file. Khi có điểm mới, cập nhật `hvac/versions.json` rồi sinh lại bảng. [Kiến trúc và đầu vào tái lập](docs/ARCHITECTURE.md)

## Cấu trúc repo

- `hvac/` — controller v0–v5, bộ tham số và lịch sử kết quả.
- `tools/` — chấm theo phiên bản, sinh notebook và cập nhật bảng kết quả.
- `kaggle_submission/` — notebook đối chứng, thử nghiệm và các bản dùng trên Kaggle.
- `docs/` — repository audit, experiment strategy, and phase-by-phase implementation plan/checklist.
- `research/eda/` — reproducible data inventory, runtime interface inspection, and EDA plotting tools.
- `research/baselines/` — baseline run, validation, reconciliation, and hybrid evaluator wrapper.
- `research/controllers/` — frozen-manifest preparation, resumable full-horizon runner, ablation/report tools, and the project-owned starter-kit overlay.
- `research/controllers/starter-kit-overlay/` — P3 feature code and P4 hybrid policy/tests that can be copied into a compatible official starter-kit checkout.
- `tests/` — kiểm thử EDA, hành vi controller HVAC và khớp lệnh từng byte.
- `reports/` — compact EDA, baseline, ablation, and full-hybrid summaries and per-scenario tables.
- `experiments/` — only compact run manifests, scorer outputs, status, and validation metadata are tracked. Raw trajectories and plots remain local because they are large.

## Setup

Use Python 3.12.13 and the dependency lock instructions recorded in the run manifest. Clone the official starter kit at the audited revision, then install the project-owned overlay:

```powershell
git clone https://github.com/smart-buildings-2026/starter-kit.git starter-kit
git -C starter-kit checkout -b codex/local-dev 1fb75606d12e016463fbc63de704967c5b2bf9d5
powershell -ExecutionPolicy Bypass -File research/controllers/prepare_starter_kit_overlay.ps1
```

The overlay script verifies the starter-kit commit. It copies only the project policy/helper/test files when the destination is absent, leaves byte-identical files in place, and stops if a destination already contains different content. It does not replace simulator files.

## Tests and reproducing results

Run policy tests from `starter-kit/` after applying the overlay:

```powershell
python -m pytest smart_buildings/baselines/hybrid_policy_test.py smart_buildings/baselines/policy_features_test.py -q
```

Run project tests and regenerate the report from saved artifacts at the workspace root:

```powershell
python -m pytest tests research/controllers/test_analyze_hybrid_full_run.py -q
python research/controllers/analyze_hybrid_full_run.py
```

To resume/reproduce the official P4.5 run (30 pairs × 8,640 steps; one worker is recommended for memory use), use the Python 3.12 environment from the manifest:

```powershell
python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1
```

The runner skips validated episodes, validates the full manifest, and invokes the official scorer only after all 30 episodes pass. It writes raw results locally under `experiments/controllers/hybrid-p4-v1/`; those large trajectories are excluded from Git. The committed report and scenario CSV preserve the aggregate result.

## Competition and validation limits

The score above uses the official equal-weight metric over the 30 public training scenario pairs. It does not establish performance on hidden evaluation, generated buildings, or held-out weather/building groups. See `reports/controllers/hybrid-p4-v1.md` and `docs/experiment_strategy.md` for grouped-validation requirements and known weak cases.
