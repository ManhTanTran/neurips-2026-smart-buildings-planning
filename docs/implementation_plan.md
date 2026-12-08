# Lộ trình triển khai — Smart Buildings HVAC Policy

**Trạng thái:** toàn bộ Phase 1–8 đã được triển khai/đóng. P5 chọn `reheat_mode=binary`, score local `0.04311` trên 30 public pairs; M4 gate PASS. P6 dynamics gate FAIL ở six-step rollout nên P7 đóng bằng STOP, giữ P5 và không thêm MPC/GNN/residual RL. Phase 8 local validation PASS; notebook P5 người dùng nộp có source khớp bản đã khóa, Kaggle hiển thị `Succeeded` với score `0.05893`. Báo cáo tổng hợp: [full implementation report](../reports/full_implementation_report.md).
**Nguyên tắc làm việc:** thực hiện đúng một task tại một thời điểm. Sau mỗi task sẽ báo thay đổi, lệnh/test đã chạy, kết quả và cập nhật checklist; dừng trước task kế tiếp để chờ chỉ dẫn. Chỉ commit/push hoặc cài dependency lớn khi được yêu cầu cụ thể; không sửa file ngoài phạm vi task hiện tại.

## Repository Setup (2026-11-21)

- Workspace root: `D:\Work\Machine learning`.
- Official starter kit: `D:\Work\Machine learning\starter-kit`, remote `https://github.com/smart-buildings-2026/starter-kit.git`.
- Local branch: `codex/local-dev`; HEAD: `1fb75606d12e016463fbc63de704967c5b2bf9d5` (commit đã audit). Working tree của checkout sạch.
- Script đặt trực tiếp tại project root có thể lấy checkout bằng `Path(__file__).resolve().parent / "starter-kit"`. Script trong `research/eda/` nên tìm project root từ `Path(__file__).resolve().parents[2]`, rồi nối `/ "starter-kit"`; không dựa vào current working directory.
- P1.1 hoàn tất ngày 2026-11-21; P1.2–P1.4 hoàn tất ngày 2026-11-23; P2.1 hoàn tất ngày 2026-11-25 trên commit đã pin.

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
- **M1 — Interface and EDA frozen:** report dữ liệu, mapping observation/action, figures tái tạo được. ✅
- **M2 — Baseline benchmark:** reference policies chạy đủ horizon và lưu artifacts có provenance. ✅
- **M3 — Dynamic feature layer:** feature extractor tổng quát, unit tests qua building nhỏ/lớn. ✅
- **M4 — Hybrid policy và grouped-holdout gate:** P4 default tốt hơn `pid_water` `18.93%` trên leave-building cohort và `10.64%` trên leave-weather cohort; P5 selected cũng thấp hơn P4 trên cả hai. 54/54 episode đủ 8.640 bước; gate PASS. ✅
- **M5 — Parameter selection:** seeded search, trial ledger, full-horizon finalist và transfer proxy hoàn tất; chọn `reheat_mode=binary` với score `0.04311` trên 30 public pairs. Group scores là diagnostic sau lựa chọn, không phải holdout độc lập. ✅
- **M6 — Dynamics decision:** có quyết định dựa trên held-out metrics về model/MPC; có thể dừng ở rule-based nếu không cải thiện.
- **M7 — Submission ready:** notebook đáp ứng interface và runtime Kaggle, tái tạo local score.

## Checklist tiến độ

- [x] Kiểm toán repository chính thức; sau đó thiết lập checkout đã ghim commit tại workspace.
- [x] Tạo roadmap và chiến lược thí nghiệm.
- [x] P1.1 — Reproducible Data Inventory.
- [x] P1.2 — Runtime Interface Inventory.
- [x] P1.3 — Floor plan, topology, materials, schedule và weather EDA.
- [x] P1.4 — Complete Exploratory Data Analysis Report.
- [x] P1 — Data Exploration & EDA.
- [x] P2.1 — Freeze reproducible baseline run manifest.
- [x] P2.2 — Execute reproducible baseline evaluation.
- [x] P2.3 — Official scoring and reward-component diagnostics.
- [x] P2.4 — Reconcile measured results with shipped baseline returns.
- [x] P2 — Baseline Benchmarking.
- [x] P3 — Feature Engineering.
- [x] P4.1–P4.5 — Hybrid controller, ablations và full public-set benchmark.
- [x] M4 acceptance gate — P4 và P5 đã chạy trên 6 leave-building pairs và 12 leave-weather pairs độc lập; 54/54 episode đủ horizon, P4 thắng `pid_water` ở cả hai cohort. Xem `reports/controllers/hybrid-m4-grouped-holdout-v1.md`.
- [x] P5 — Parameter Optimization (seeded search, full-horizon finalists, frozen config, transfer proxy; xem `reports/tuning/hybrid-p5-v1.md`).
- [ ] P6 — ML Dynamics Modeling.
- [ ] P7 — MPC & Generalization.
- [ ] P8 — Kaggle Submission.

---

## Phase 1 — Data Exploration & EDA

### P1.1 — Reproducible Data Inventory (hoàn tất 2026-11-21)

- [x] Đọc manifest và lưu nguyên danh sách cặp building/weather; không tạo cross product.
- [x] Khám phá field schema thật của building YAML, weather preset YAML, scenario config YAML và weather CSV.
- [x] Kiểm tra materialized scenario artifacts, pair trùng, weather strip reuse và mapping không nhất quán.
- [x] Trích số tầng/AHU từ YAML; trích số zone và quan hệ AHU–zone từ danh sách room trong config.gin.
- [x] Ghi missing-data/issue lists và nêu rõ dữ liệu không giải mã hoặc cần runtime ở P1.2.
- [x] Sinh JSON ổn định tại reports/eda/data_inventory.json; output bị chặn nếu nằm trong source checkout.
- [x] Viết hướng dẫn tại research/eda/README.md và test tại tests/eda/test_inspect_data.py.
- **Lệnh chạy:** python research/eda/inspect_data.py
- **Lệnh kiểm thử:** python -B -m pytest tests/eda/test_inspect_data.py -q — 6 tests passed.
- **Môi trường kiểm thử:** Python 3.10.11, PyYAML 6.0.3, pytest 8.4.2. Python 3.12 có trên máy nhưng thiếu PyYAML/pytest và virtualenv; không cài dependency. Script inventory không import simulator; starter-kit yêu cầu Python >=3.12 cho runtime chính thức, cần dùng môi trường đó khi làm P1.2.
- **Source:** starter-kit commit 1fb75606d12e016463fbc63de704967c5b2bf9d5, branch codex/local-dev; working tree source sạch.
- **Kết quả tĩnh:** 6 building definitions; 48 weather strips; 6 weather CSV, mỗi file 8.760 dòng; 30 cặp manifest/materialized; 5 CSV weather inputs được dùng trong training manifest; không phát hiện thiếu artifact, trùng cặp, strip reuse hoặc ô CSV trống.

| Building | Số tầng | AHU khai báo | Zone từ room mapping |
|---|---:|---:|---:|
| building_train_1 | 3 | 4 | 39 |
| building_train_2 | 2 | 9 | 85 |
| building_train_4 | 3 | 6 | 54 |
| building_train_5 | 4 | 8 | 79 |
| building_train_7 | 2 | 4 | 36 |
| building_train_8 | 2 | 3 | 30 |

Không khởi tạo simulator, không chạy benchmark/huấn luyện và không sửa file trong starter-kit. Nội dung floor_plan.npy/zone_map.npy chỉ được kiểm tra sự tồn tại; runtime observation/action metadata để P1.2.

### P1.2 — Runtime Interface Inventory (hoàn tất 2026-11-23)

- [x] Chọn động scenario đại diện từ inventory P1.1: building ít zone nhất và nhiều zone nhất; không hardcode building ID hoặc vector size.
- [x] Đọc runtime `observation_field_names`, observation normalization metadata, `action_spec`, action normalization/native ranges, action-index layout và mapping AHU–zone.
- [x] Đối chiếu observation runtime shape với số `observation_field_names`; xác nhận action dimensions bằng topology runtime và công thức `K + 1`, `3K + 2 + 2V`.
- [x] Chạy smoke test 10 bước trên mỗi scenario; không tạo score/benchmark và không ghi vào source tree.
- [x] Lưu JSON và bảng kết quả; thêm lệnh tái tạo và test.
- **Lệnh chuẩn bị môi trường:** đặt `UV_PROJECT_ENVIRONMENT` ngoài workspace, rồi chạy `uv sync --project starter-kit --python 3.12 --frozen --no-install-project`.
- **Lệnh chạy:** `uv run --project starter-kit --python 3.12 --frozen --no-sync python research/eda/inspect_interface.py`.
- **Lệnh kiểm thử:** `python -B -m pytest tests/eda/test_inspect_interface.py tests/eda/test_inspect_data.py -q` — 12 tests passed.
- **Kết quả:** `reports/eda/interface_inventory.json`, bảng tại `reports/eda/interface_inventory.md`; hướng dẫn ở `research/eda/README.md`.
- **Runtime:** Python 3.12.13, NumPy 2.0.2, starter-kit commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`.

| Chọn | Scenario | K | V | Observation fields | Discrete action | Continuous action | Kiểm tra |
|---|---|---:|---:|---:|---:|---:|---|
| Ít zone nhất | `building_train_8 / atlanta_1` | 3 | 30 | 283 | 4 | 71 | Pass |
| Nhiều zone nhất | `building_train_2 / atlanta_3` | 9 | 85 | 703 | 10 | 199 | Pass |

- **Reproducibility:** hai lần chạy với cùng source/runtime tạo JSON cùng SHA-256 `3DCB4EEF1BFA31D9271CA9D628B3A808805456EA6CF550F91EF5F2603C49B121`; `starter-kit` working tree sạch sau chạy.
- **Sai khác cần lưu ý:** docstring trong `transfer_policy.py` ghi 271 observation fields cho `building_train_8`, nhưng runtime hiện tại trả về 283 cho `building_train_8 / atlanta_1`. Đã ghi rõ tại `docs/repository_audit.md`; không sửa starter-kit. Kích thước ghi cho `building_train_1` chưa được P1.2 xác minh lại.
- **Rủi ro vận hành:** `run_environment.py` trong checkout đặt `_metrics_path = None`, còn Environment dùng `metrics_path`; inspector P1.2 tắt thuộc tính runtime đúng trước smoke test và kiểm tra starter-kit Git status trước/sau.
- **Giới hạn:** runtime chỉ kiểm tra hai building biên; P1.3 đã bổ sung phân tích tĩnh toàn bộ building, floor plan và weather. Smoke test không phải benchmark.

### P1.3 — Building, topology, material, schedule và weather EDA (hoàn tất 2026-11-23)

- [x] Đọc trực tiếp `training_set.yaml` và xác nhận danh sách cặp với inventory P1.1; không tạo tích Descartes.
- [x] Đọc `floor_plan.npy` và `zone_map.npy` cho từng building; xác minh mã `0/1/2`, shape khớp và map nhất quán giữa các weather scenario cùng building.
- [x] Trích số tầng/kích thước grid từ building YAML, số zone theo AHU từ room mapping P1.1 và modeled interior area từ số cell `zone_map == 0` cùng `control_volume_cm` trong `config.gin`.
- [x] Đọc các material field YAML, toàn bộ setpoint schedule config và từng weather episode theo start/duration trong scenario YAML.
- [x] Tạo 7 họ biểu đồ ở cả PNG và SVG; từng biểu đồ có tiêu đề, đơn vị trên trục/chú giải và nguồn dữ liệu.
- [x] Thêm integration tests chạy trên dữ liệu thật; kiểm tra count, map/topology/area, weather windows, output PNG/SVG và chặn ghi trong starter-kit.
- **Lệnh chạy:** `python -B research/eda/plot_distributions.py`.
- **Lệnh kiểm thử:** `python -B -m pytest tests/eda -q` — 17 tests passed.
- **Môi trường:** Python 3.10.11, NumPy 2.2.6, pandas 2.3.3, Matplotlib 3.10.8, PyYAML 6.0.3, pytest 8.4.2.
- **Output:** `research/eda/plot_distributions.py`; 14 artifacts dưới `reports/eda/figures/` (7 tên biểu đồ × PNG/SVG); hướng dẫn và giới hạn ở `research/eda/README.md`.
- **Số liệu nguồn:** 6 building, 30 weather strips, 5 CSV weather input và 30 scenario trong manifest. Có 30 cửa sổ episode, mỗi cửa sổ 720 dòng hourly; OAT nguồn `TempC` trải từ −42.0 đến 46.1 °C, humidity từ 10 đến 100%.
- **Topology/building:** 30–85 zone và 3–9 AHU mỗi building; số tầng từ 2 đến 4. Modeled interior area là tổng cell nội thất theo `zone_map` (không tính cell tường/door barrier), đổi đơn vị bằng kích thước CV của simulator; không phải gross floor area.
- **Schedule/material:** 30 scenario config có cùng một bộ setpoint config; biểu đồ chuyển setpoint K sang °C. Material heatmap hiển thị số YAML thô, chỉ màu được chuẩn hóa riêng từng property vì unit của các field khác nhau.
- **Giới hạn dữ liệu:** map xếp tầng dọc nhưng không gắn floor ID cho từng cell; floor count lấy từ YAML. Không suy diễn runtime setpoint thực tế, material unit chung hoặc dữ liệu cho scenario ngoài manifest. Không khởi tạo simulator, benchmark/huấn luyện hay ghi vào starter-kit.

### P1.4 — Complete Exploratory Data Analysis Report (hoàn tất 2026-11-23)

- [x] Đọc lại ba tài liệu kế hoạch, hướng dẫn EDA, inventory P1.1–P1.2, source P1.3 và cả 7 biểu đồ PNG hiện có.
- [x] Tạo `reports/eda/report.md` với dataset/building/weather/HVAC/schema/quality/ML implications; phân biệt observed facts, hypotheses và proposed experiments.
- [x] Nhúng đủ 7 biểu đồ bằng relative paths; với mỗi biểu đồ ghi tên, nội dung, quan sát từ dữ liệu, ý nghĩa HVAC và giới hạn diễn giải.
- [x] Đối chiếu counts, scenario pairing, topology, weather ranges/windows, observation/action metadata và các giới hạn geometry/material với dữ liệu local; không dùng hidden-test data.
- [x] Kiểm tra source `ReplayWeatherController` và config để phân biệt 720 giờ dữ liệu thời tiết với 8.640 bước điều khiển 5 phút; xác nhận nội suy tuyến tính theo timestamp UTC.
- [x] Rà soát giới hạn modeled interior area trên map tầng xếp chồng; không gọi đây là gross floor area, không gán floor ID cho cell, không áp một đơn vị chung cho material fields.
- [x] Xác minh các liên kết figure và tái tạo inventory/figures trong thư mục tạm; chạy lại toàn bộ EDA tests.
- **Lệnh kiểm thử:** `python -B -m pytest tests/eda -q` — 17 tests passed.
- **Lệnh tái tạo:** `python research/eda/inspect_data.py --output <temp>/p1_4_inventory.json`; `python -B research/eda/plot_distributions.py --output-dir <temp>/p1_4_figures`.
- **Kết quả validation:** 6 building; 48 weather strips và 6 CSV khả dụng, trong đó 30 strips/5 CSV được dùng cho 30 scenario manifest; mỗi window 720 hourly rows. 2-D stacked maps cho modeled interior area tổng cộng 3,083.5–9,232.4 m². OAT −42.0–46.1 °C, RH 10–100%. Bảy đường dẫn PNG hợp lệ; regenerated artifacts/statistics matched source outputs. Không chạy benchmark hoặc huấn luyện.
- **Deliverable:** `reports/eda/report.md`; không sửa simulator, controller hoặc dữ liệu source.

1. **Mục tiêu:** lập bản đồ dữ liệu, trường observation, normalization, topology AHU–zone, action và phân bố climate/building; lưu report có thể tái tạo.
2. **Kiến thức nền:** YAML/CSV/NumPy, pandas/matplotlib, nhiệt động HVAC cơ bản, simulator metadata.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P1.1 | Tạo inventory script đọc training_set.yaml, building YAML, weather presets/CSV và scenario artifacts; kiểm tra thiếu file, duplicate pair, strip reuse, số liệu schema. | research/eda/inspect_data.py; reports/eda/data_inventory.json; research/eda/README.md; tests tại tests/eda/test_inspect_data.py. | Repo starter kit khả dụng |
| P1.2 (hoàn tất) | Dùng metadata runtime của `run_environment.py` cho building ít zone và nhiều zone; xuất `observation_field_names`, `action_spec`, normalization/action ranges, zone-to-AHU map. | `reports/eda/interface_inventory.json`, bảng `reports/eda/interface_inventory.md`; action shapes khớp topology và công thức `3K+2+2V`, `K+1`. | P1.1 |
| P1.3 (hoàn tất) | Phân tích floor plan/zone map, số zone theo AHU, vật liệu, lịch và weather windows; vẽ phân bố OAT, humidity, setpoint, zones/AHU, số tầng/diện tích. | `research/eda/plot_distributions.py`, PNG/SVG dưới `reports/eda/figures/`; mỗi biểu đồ có title, unit, source; 17 EDA tests pass. | P1.1–P1.2 |
| P1.4 (hoàn tất) | Đóng gói report EDA với phương pháp, nguồn, giới hạn, câu hỏi còn mở và lệnh tái tạo. | `reports/eda/report.md`; 7 relative figure links, report statistics cross-checked against inventory/runtime metadata, inventory/figure reproduction completed, 17 tests passed. | P1.1–P1.3 |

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
10. **Dependencies:** starter-kit checkout đã có tại `./starter-kit` ở commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`; cần Python environment tương thích khi bắt đầu triển khai.
11. **Risks/common mistakes:** coi training manifest là cross product; dùng nhầm `minneapolis` như training climate; nhầm timezone của schedule; dùng sensor normalized như Kelvin; đọc file `.npy` sai trục; chạy full rollout khi chỉ cần inspect; ghi observation shape của một building thành hằng số toàn cục.
12. **Effort:** Medium.

## Phase 2 — Baseline Benchmarking

1. **Mục tiêu:** tái lập benchmark policy có sẵn trên cùng 30 scenario và tách điểm số tổng khỏi phân tích nguyên nhân.
2. **Kiến thức nền:** evaluator, reward decomposition, deterministic simulation, quản lý output/artifact.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
| P2.1 (hoàn tất) | Chọn run ID cố định; ghi commit, Python/dependency versions, danh sách scenario, horizon và commands. | `experiments/baselines/baseline-reference-30x8640-v1/manifest.json`; 30 cặp, horizon 8.640, dependency lock/hash và lệnh evaluator/scorer được xác thực từ source. | M1 |
| P2.2 (hoàn tất 2026-11-26) | Chạy `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, `transfer` trên đủ training scenarios ở 8.640 bước; chạy `all_off` riêng nếu cần diagnostic. | 150 episode official được validator full xác nhận; `reports/baselines/baseline-reference-30x8640-v1.md`. | P2.1 |
   | P2.3 | Tính metric leaderboard theo scorer; đọc reward components và phân rã theo building/weather để xác định cold/hot failure mode. | Bảng score thực đo và diagnostic tables/plots; diagnostic nhóm không thay metric chính. | P2.2 |
   | P2.4 | Lưu baseline manifest và report; so sánh reference outputs với `baseline_returns.json`, điều tra sai khác. | `reports/baselines/<run_id>.md`; score có thể tái tạo từ result tree. | P2.2–P2.3 |

### P2.1 — Freeze reproducible baseline run manifest (hoàn tất 2026-11-25)

- [x] Xác nhận dependency M1/Phase 1 đã hoàn tất trước khi bắt đầu.
- [x] Chọn run ID `baseline-reference-30x8640-v1`; kiểm tra đường dẫn trước khi tạo, không ghi đè kết quả cũ.
- [x] Ghi starter-kit remote, branch, commit `1fb75606d12e016463fbc63de704967c5b2bf9d5` và working-tree state sạch.
- [x] Ghi Python 3.12.13, uv 0.11.0, các direct dependency pins, số package trong lock và SHA-256 của `uv.lock`, evaluator, scorer, baseline returns và training manifest.
- [x] Đóng băng đúng 30 scenario keys từ `training_set.yaml`; xác nhận danh sách trùng inventory P1.1, mỗi scenario có 30 ngày và timestep 300 giây.
- [x] Ghi policies `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, `transfer`; giữ `all_off` ngoài run chính như diagnostic tùy chọn.
- [x] Ghi lệnh uv sync, lệnh evaluation ở 8.640 bước với scenario filters, lệnh pre-score kiểm tra đúng 30 keys/`total_steps`, scorer và guard không ghi đè run đã có output.
- [x] Xác nhận `baseline_returns.json` có đủ 30 scenario keys và bốn reference baseline; không coi đó là kết quả benchmark mới.
- **Deliverable:** `experiments/baselines/baseline-reference-30x8640-v1/manifest.json`.
- **Validation:** JSON manifest parse được; source hashes khớp; 30 scenario keys từ YAML khớp inventory; tất cả 30 config là 30 ngày/300 giây; scorer baseline returns có đủ 30 keys. Thư mục run hiện chỉ có manifest.
- **Môi trường:** Python 3.12.13 có sẵn và được chọn; uv project environment chưa được đồng bộ. Version pins và lock hash đã ghi; lệnh tạo môi trường được lưu để chạy trước P2.2.
- **Chưa thực hiện:** không chạy simulator, benchmark, scoring hoặc huấn luyện; không ghi score vào manifest.

### P2.2 — Execute reproducible baseline evaluation (hoàn tất 2026-11-26)

- [x] Đọc implementation plan, experiment strategy, EDA report và frozen manifest; xác nhận P2.1 hoàn tất.
- [x] Kiểm tra starter-kit ở commit `1fb75606d12e016463fbc63de704967c5b2bf9d5`, branch `codex/local-dev`, working tree sạch; SHA-256 của các source trong manifest khớp.
- [x] Đồng bộ environment theo lệnh manifest: Python 3.12.13, uv 0.11.0, `uv sync --project starter-kit --python 3.12.13 --frozen --no-install-project`; 58 package được cài từ lock, không thêm extras/dev hay nâng version tùy ý.
- [x] Xác nhận 22 direct dependency pins, import `smart_buildings.evaluate` thành công và `--help` exit 0; policy map chứa đủ năm policy của run.
- [x] Smoke riêng tại `experiments/baselines/baseline-reference-30x8640-v1-smoke/`: 2 cặp manifest lạnh/nóng × 5 policy, 288 bước; 10/10 summary hợp lệ, reward hữu hạn, mỗi CSV có 288 hàng; validator pass; 9.513.219 bytes. Không so sánh hoặc chấm điểm smoke.
- [x] Pilot riêng tại `experiments/baselines/baseline-reference-30x8640-v1-pilot/`: 2/2 full episode, mỗi episode 8.640 bước; runtime 840,22 và 840,20 giây; CPU 93,48%/93,26% của một lõi; peak working set 554,13/554,36 MB; RAM khả dụng tối thiểu 1.515,5 MB khi chạy hai worker; output 20.029.605 bytes. Validator pass.
- [x] Ước lượng theo pilot: 150 episode ≈126.031,5 giây nếu tuần tự; lý tưởng ≈42.010,5 giây (11 giờ 40 phút) với 3 worker. Extrapolate output theo trung bình pilot ≈1.502.220.375 bytes; ổ D: còn 123.117.891.584 bytes tại lúc ghi nhận. Ước lượng storage chỉ tham khảo vì pilot chạy trên một building.
- [x] Tạo `research/baselines/run_reference.py` có resume theo đúng scenario pair, staging và promotion sau khi nhóm đủ 5 policy đã pass; `research/baselines/validate_reference.py` kiểm tra exact manifest keys, số bước, CSV, reward và source integrity.
- [x] Dry-run xác nhận đúng 30 scenario keys × 5 policy = 150 episode, không tạo cross product; giữ nguyên manifest.
- [x] Chọn 3 worker dựa trên pilot: máy 6 core/12 logical CPU, peak khoảng 554 MB mỗi evaluator và RAM khả dụng thấp nhất khoảng 1,52 GB khi chạy 2 episode.
- [x] Hoàn tất full evaluation đúng 30 scenario pair trong manifest × 5 policy = 150/150 episode; mỗi episode 8.640 bước, tổng 1.296.000 control steps; không tạo cross product.
- [x] Validator full pass: 150 summary, 0 thiếu, 0 trùng/ngoài manifest, đúng 8.640 bước mỗi episode, reward hữu hạn, frozen manifest SHA-256 đúng, starter-kit source hashes đúng và working tree sạch.
- [x] Lưu final execution status/runtime và validation JSON; kết quả nằm trong `experiments/baselines/baseline-reference-30x8640-v1/execution/`.
- **Trạng thái cuối:** runner kết thúc `completed`; 30/30 scenario group được promote, 150/150 episode hoàn tất, 0 episode lỗi trong official results. Wall time từ 2026-11-25 22:22:53 đến 2026-11-26 11:03:44 (Asia/Saigon), tổng 12 giờ 40 phút 51 giây, với 3 worker.
- **Runtime/resource thực đo:** wall time trung bình mỗi scenario group (5 policy) 4.457,7 giây; nhỏ nhất 1.975,9 giây, lớn nhất 7.294,8 giây. Từ `seconds_per_step` của evaluator, thời gian trong `tracker.step()` trung bình 869,58 giây/episode (median 894,45; min 341,24; max 1.527,01); trường này không tính policy action, ghi file hay vẽ biểu đồ. Trong polling, CPU time của evaluator tăng xấp xỉ cùng tốc độ wall time (gần một core/worker); không có telemetry CPU toàn hệ thống liên tục được lưu. Bộ nhớ evaluator quan sát khoảng 0,4–0,77 GB/process; RAM khả dụng thấp nhất quan sát khi theo dõi khoảng 1,7 GB; ổ D: còn 112,3 GB sau run. Chi tiết pilot và giới hạn đo được ghi trong execution report.
- **Deliverables:** `research/baselines/README.md`; `run_reference.py`; `validate_reference.py`; pilot/resource helpers; smoke, pilot, environment, event, log, final status, `execution/validation.json`, raw outputs và `reports/baselines/baseline-reference-30x8640-v1.md`.
- **Gián đoạn đã xử lý:** event log ghi một lần OS shutdown lúc 2026-11-25 22:21:59. Có 33 attempt chưa được promote từ lượt trước: 30 staging attempt chưa có summary và 3 attempt có 4/5 policy summaries. Tất cả được giữ nguyên trong `_staging`, không tính là episode hoàn tất hay ghi đè; lần resume sau đó hoàn tất đủ 30 scenario pair.
- **Scoring:** không chạy scorer trong P2.2; giữ scoring cho P2.3 theo phân tách trong plan.
- **Giới hạn:** chưa tính leaderboard score, không chạy benchmark diagnostic `all_off`, không train/tune model; đây là phạm vi của P2.3 trở đi.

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

### P2.3 — Official scoring and reward-component diagnostics (hoàn tất 2026-11-26)

- [x] Đọc implementation plan, experiment strategy, EDA report/inventory, P2.2 report, frozen manifest, validator output, scorer và reward implementation; xác nhận P2.2 đã hoàn tất.
- [x] Xác nhận full validator pass, manifest SHA-256 `4259282cc0d4a3d658769f41a2a48c87c5b97e006463b35b13be79bb84019cfd`, starter-kit HEAD `1fb75606d12e016463fbc63de704967c5b2bf9d5`, scorer source hash khớp manifest và starter-kit working tree sạch.
- [x] Chạy `score_leaderboard.py` cho cả năm policy với `--baselines self --expect 30`; mỗi policy có 30 scenario × 8.640 bước. Đối chiếu score scorer in 5 chữ số thập phân với `mean(abs(total_reward / 8640))` tính từ 30 summary.
- [x] Đọc reward components của cả 150 episode; xác nhận mỗi CSV có 8.640 hàng, tổng `agent_reward` và ba normalized components khớp `summary.json`; tái dựng reward per-step từ các trọng số/component, dung sai số thực 5e-6 cho giá trị từng bước.
- [x] Đối chiếu các scenario với weather preset và source CSV; trích thống kê OAT theo 30 weather windows, mỗi window 720 giờ. Không coi dữ liệu hourly là control timestep 5 phút.
- [x] Tạo bảng score theo policy, phân rã component, diagnostic theo từng scenario/building/weather station, scorer stdout, hai biểu đồ và phân tích AHU log cho các stress scenario; tất cả chỉ là chẩn đoán ngoài metric chính.
- [x] Xác nhận `transfer` là sample policy trả zero action; ở hai stress episode được kiểm tra, AHU command và airflow đều bằng 0 suốt 8.640 bước. Productivity regret chiếm gần như toàn bộ score `transfer`; không thay đổi policy.
- **Điểm scorer:** `pid_water` 0.05787; `fixed_setpoint` 0.06708; `pid` 0.07068; `bang_bang` 0.24150; `transfer` 1.10618. Thấp hơn tốt hơn. Đây là local scores trên 30 public training scenarios, không phải hidden-test/Kaggle rank.
- **Deliverables:** `research/baselines/analyze_reference.py`; `reports/baselines/baseline-reference-30x8640-v1-p2.3.md`; `reports/baselines/baseline-reference-30x8640-v1-p2.3/` chứa CSV diagnostics, scorer output, metadata và figures.
- **Validation:** 5/5 scorer calls thành công, mỗi call chấm 30/30 scenarios; 150/150 component CSV hợp lệ; formula và summary khớp; manifest/source hashes khớp; simulator, scorer, controller và manifest không bị sửa.
- **Giới hạn:** station/building aggregates dùng nhóm nhỏ từ cùng training scenarios và không chứng minh generalization; normalized components không phải kWh, USD hay kg CO₂. P2.4 đối chiếu `baseline_returns.json` và ghi nhận đây là historical comparator từ source revision cũ.

### P2.4 — Reconcile measured results with shipped baseline returns (hoàn tất 2026-11-26)

- [x] Xác nhận P2.2 và P2.3 đã hoàn tất; đọc frozen manifest, validator, P2.3 scores và official scorer.
- [x] Đối chiếu đúng 30 scenario keys × 4 reference policies = 120 cặp giữa `baseline_returns.json` và measured `summary.json`; tất cả đều có horizon 8.640 bước.
- [x] Chạy scorer mặc định của starter kit cho `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`, mỗi lần với `--expect 30`; kết quả measured khớp điểm P2.3 và công thức từ result tree.
- [x] Ghi score shipped/measured và sai khác theo policy/scenario. Không có return nào khớp chính xác; measured score cao hơn reference ở cả bốn policy: `bang_bang` +0.01629, `fixed_setpoint` +0.00116, `pid` +0.00332, `pid_water` +0.00373.
- [x] Điều tra Git history: `baseline_returns.json` chỉ được thêm trong commit `3bb6c32` (2026-10-13), không được cập nhật sau đó. Starter kit hiện tại có các thay đổi ảnh hưởng trajectory/physics: occupancy tracker fix ở `9567419`, energy-balanced boiler ở `1a2ec6b`, airflow-weighted return mixing ở `1fb7560`.
- **Kết luận sai khác:** reference file là historical comparator từ code-era cũ, không phải expected exact output của source hiện tại. Commit occupancy tracker mô tả rõ code cũ query population bằng VAV IDs, tạo fictitious population và tiêu thụ random draws. Các thay đổi sau đó giải thích hợp lý độ lệch; task này không chạy lại code cũ để phân bổ mức ảnh hưởng riêng cho từng commit.
- **Deliverables:** `research/baselines/reconcile_reference_returns.py`; `reports/baselines/baseline-reference-30x8640-v1-p2.4.md`; `reports/baselines/baseline-reference-30x8640-v1-p2.4/` có comparison CSV 120 dòng, policy summary, scorer stdout và metadata; master report `reports/baselines/baseline-reference-30x8640-v1.md` đã được hoàn thiện.
- **Validation:** 4/4 scorer calls pass 30/30; scenario keys khớp; measured scores khớp P2.3; manifest, scorer, `baseline_returns.json`, evaluator source hashes khớp frozen provenance; starter-kit working tree sạch.
- **Giới hạn:** không dùng hidden-test data; không sửa `baseline_returns.json`, manifest, scorer, simulator hay controller; không rerun simulator hoặc tune policy. Sai khác được giải thích bằng provenance/source history, nhưng chưa replay các source revision cũ để định lượng riêng tác động từng thay đổi.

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

### P3.1 — Metadata-driven observation field accessor (hoàn tất 2026-11-27)

- [x] Tạo `ObservationFieldMap` từ `building_meta_data["observation_field_names"]`; giữ nguyên thứ tự runtime và ánh xạ tên sang index.
- [x] Field bắt buộc bị thiếu báo `ObservationFieldError` có tên field; field optional có thể trả `None` qua `required=False`.
- [x] Từ chối metadata thiếu/rỗng/trùng field name và observation sai shape; giá trị NaN/Inf của field được đọc bị từ chối rõ ràng.
- [x] Thêm unit tests cho mapping, required/optional field, metadata lỗi, đọc value, shape và NaN/Inf.
- **Files:** `starter-kit/smart_buildings/baselines/policy_features.py`; `starter-kit/smart_buildings/baselines/policy_features_test.py`.
- **Kiểm thử:** `python -m pytest smart_buildings/baselines/policy_features_test.py -q` — 12 passed với Python 3.10.11.
- **Tương thích runtime:** import và kiểm tra metadata inventory thật dưới Python 3.12.13 / NumPy 2.0.2; khớp field count/observation shape 283 và 703 của hai scenario P1.2. Môi trường Python 3.12 hiện có NumPy nhưng thiếu pytest, nên chưa chạy pytest tại interpreter đó; không cài dependency mới.
- Không thay đổi simulator, policy baseline, observation source hoặc file dữ liệu. `ObservationFieldMap.value()` trả giá trị observation hiện có, không tự đổi normalization/đơn vị; xử lý normalization nằm ngoài P3.1.

### P3.2 — Per-zone temperature and deadband features (hoàn tất 2026-11-27)

- [x] Thêm `ZoneFeatureExtractor`, tự tìm các VAV từ field names và tạo output theo số zone trong metadata; không gán số zone cố định.
- [x] Lấy nhiệt độ, heating setpoint và cooling setpoint theo tên field; chuyển từng giá trị về Kelvin bằng normalization metadata tương ứng.
- [x] Giữ các giá trị observation-normalized và Kelvin với tên riêng; tính heating shortfall, cooling excess, deadband distance bằng Kelvin và chuẩn hóa sai lệch theo sample std của zone-temperature sensor.
- [x] Trả về `is_in_deadband`, normalized `num_occupants` và comfort flags ở cấp building; `comfort_urgent` là OR của cờ comfort hiện tại/sắp tới khi dữ liệu có đủ. Không gán occupancy toàn building cho từng zone; số người vật lý không thể khôi phục vì policy metadata không cung cấp occupancy normalization constant.
- [x] Kiểm thử nhiều zone với heating/cooling/in-band, field-specific normalization, variance fallback, field required, context optional, setpoint đảo và std không hợp lệ.
- **Files:** cập nhật `starter-kit/smart_buildings/baselines/policy_features.py` và `starter-kit/smart_buildings/baselines/policy_features_test.py`.
- **Kiểm thử:** `python -m pytest smart_buildings/baselines/policy_features_test.py -q` — 18 passed với Python 3.10.11.
- **Tương thích metadata runtime:** Python 3.12.13 / NumPy 2.0.2 khởi tạo extractor thành công từ inventory P1.2 cho `building_train_8 / atlanta_1` (283 fields) và `building_train_2 / atlanta_3` (703 fields). Đây là kiểm tra schema/metadata, không phải simulator rollout.
- **Giới hạn:** hai field setpoint zone không có normalization entry trong inventory hiện tại; theo `StandardScoreObservationNormalizer`, field thiếu entry dùng identity (mean 0, std 1), nên observation setpoint được giữ như Kelvin. Occupancy được giữ trong observation space vì normalization constant không nằm trong participant metadata.
- Không sửa simulator, baseline/controller hay source data; không chạy benchmark hoặc huấn luyện.

### P3.3 — AHU demand aggregation (hoàn tất 2026-11-27)

- [x] Thêm `AHUDemandAggregator`, chuẩn hóa reference `room_N`/`VAV_N` từ `ahu_zone_assignments`, phát hiện zone bị gán trùng, thiếu feature hoặc chưa được gán.
- [x] Trả một record cho mỗi AHU trong mapping runtime; tính mean, max và P90 của heating error/cooling error bằng Kelvin.
- [x] Tính thêm weighted mean tùy chọn bằng `VAV_*_supply_air_flowrate_setpoint`, được simulator ánh xạ tới `max_air_flow_rate`; giải mã bằng normalization metadata và dùng làm trọng số năng lực airflow tương đối. Weighted mean là `None` nếu weight thiếu, âm hoặc tổng bằng 0.
- [x] Không sử dụng occupancy làm weight vì chỉ có tín hiệu normalized cấp building; không dùng area vì metadata hiện tại không cung cấp weight area theo VAV.
- [x] Thêm unit tests cho topology variable-size, mean/max/P90, weighted mean, flow-weight normalization, weight không hợp lệ và lỗi mapping.
- **Files:** cập nhật `starter-kit/smart_buildings/baselines/policy_features.py` và `starter-kit/smart_buildings/baselines/policy_features_test.py`.
- **Kiểm thử:** `python -m pytest smart_buildings/baselines/policy_features_test.py -q` — 23 passed với Python 3.10.11.
- **Tương thích metadata runtime:** Python 3.12.13 / NumPy 2.0.2 xác nhận extractor và aggregator nhận metadata P1.2, mapping field/topology khớp cho `building_train_8 / atlanta_1` (3 AHU, 30 zone) và `building_train_2 / atlanta_3` (9 AHU, 85 zone). Không chạy simulator rollout.
- **Giới hạn:** flow-capacity-weighted mean là một phép tổng hợp thử nghiệm; field là capacity setpoint, không phải measured airflow hay occupancy. Chưa có benchmark để chọn phương pháp tổng hợp tốt nhất.
- Không sửa simulator, baseline/controller hay source data; không chạy benchmark hoặc huấn luyện.

### P3.4 — Temporal, comfort và outdoor-air features (hoàn tất 2026-11-27)

- [x] Thêm `TemporalFeatureExtractor`; tự phát hiện các cặp `hod_sin/cos` và `dow_sin/cos` theo phase index có trong runtime schema, không cố định số lượng phase.
- [x] Giữ các giá trị cyclic như được cung cấp trong observation; kiểm tra cặp sin/cos không bị thiếu một phía.
- [x] Đọc `comfort_mode_now/soon` tùy chọn và tạo `comfort_urgent` theo quy tắc hiện có; thiếu cả hai thì urgency là unknown (`None`).
- [x] Phát hiện OAT sensor theo AHU; giữ giá trị normalized và đổi sang Kelvin bằng normalization metadata; tính mean giữa sensor hiện có và delta giữa hai lần gọi extractor liên tiếp. `reset()` xóa lịch sử episode; nếu schema không có OAT sensor thì các output OAT/delta là `None`.
- [x] Kiểm tra timezone qua `pytz` và giờ schedule trong `[0, 24)`; timezone/schedule chỉ dùng để validate metadata, không được đưa vào feature, tránh biến thành building/location feature.
- [x] Thêm unit tests cho cycle pair động, OAT denormalization/trend/reset, optional fields, pair lỗi, timezone và schedule không hợp lệ.
- **Files:** cập nhật `starter-kit/smart_buildings/baselines/policy_features.py` và `policy_features_test.py`.
- **Validation runtime thật:** Python 3.12.13 / NumPy 2.0.2 / pytz 2025.2 khởi tạo feature từ P1.2 inventory và scenario config của cả hai cấu hình: 283 fields, 30 zone, 3 AHU và 12 hod/dow pairs ở cấu hình nhỏ; 703 fields, 85 zone, 9 AHU và 12 hod/dow pairs ở cấu hình lớn. Số lượng được khám phá từ metadata/config hiện có.
- **Giới hạn:** OAT delta là chênh lệch giữa hai lần `extract()`; caller phải gọi mỗi policy step và gọi `reset()` ở ranh giới episode để dùng nhất quán. Không chạy simulator rollout để xác minh trajectory/time scaling.

### P3.5 — Variable-size topology và action-slot integration checks (hoàn tất 2026-11-27)

- [x] Thêm `zone_ids`/`ahu_ids` properties, đều lấy từ schema hoặc assignment mapping hiện hành.
- [x] Kiểm thử trực tiếp hai scenario ít/nhiều zone trong `reports/eda/interface_inventory.json`; xác nhận tập VAV trùng với tập zone sau khi chuẩn hóa assignment `room_N`/`VAV_N` và AHU keys khớp mapping.
- [x] Kiểm tra action layout thực tế: mọi continuous/discrete index đều xuất hiện đúng một lần, không thiếu/duplicate/out-of-range; mỗi VAV có đúng hai actuator `supply_air_damper_percentage_command` và `reheat_valve_percentage_command`.
- **Kiểm thử cuối:** `python -m pytest smart_buildings/baselines/policy_features_test.py -q` — 30 passed với Python 3.10.11. Python 3.12.13 environment dùng cho runtime metadata không có pytest; import/runtime validation đã chạy riêng bằng environment đó, không cài thêm package.
- **Deliverables:** `starter-kit/smart_buildings/baselines/policy_features.py`; `starter-kit/smart_buildings/baselines/policy_features_test.py`.
- **Giới hạn:** integration check xác thực interface inventory P1.2 đã lưu, không thực hiện rollout và không đánh giá chất lượng điều khiển.
- Không sửa simulator, baseline/controller, manifest, observation/source data; không chạy benchmark hoặc huấn luyện.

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

### P4.1–P4.5 — Hybrid controller và full public comparison (deliverables hoàn tất 2026-11-29)

- [x] **P4.1:** policy đăng ký runtime với mode idle/heating/cooling, có state nhỏ và ánh xạ action theo metadata; giữ nguyên policy `transfer`.
- [x] **P4.2:** AHU supply temperature, pressure, recirculation và run commands theo aggregated zone demand và outdoor condition.
- [x] **P4.3:** zone VAV damper/reheat độc lập; HWS chạy theo nhu cầu reheat. Tests đã cover cấu hình 30-zone/3-AHU và 85-zone/9-AHU.
- [x] **P4.4:** chạy 5 ablation variants (binary reheat, max/p90 aggregation, no hysteresis, predictive-on) trên hai public full-horizon scenario; lưu bảng ở `reports/controllers/hybrid-p4-v1-ablations.md` và `.csv`. Không chọn config từ subset hai case; predictive vẫn tắt.
- [x] **P4.5:** đóng băng manifest `experiments/controllers/hybrid-p4-v1/manifest.json` (SHA-256 `451c1c9cbedf0f987c4bfa1c5a942349a2a59d8ae39de765ca77ab32b79ae9ed`), chạy đúng 30 cặp trong `training_set.yaml`, mỗi episode 8.640 bước. Không dùng cross product/hidden test.
- **Lệnh run/resume:** trong Python 3.12.13 env theo manifest, `python research/controllers/run_hybrid.py --manifest experiments/controllers/hybrid-p4-v1/manifest.json --run-dir experiments/controllers/hybrid-p4-v1 --workers 1`. Runner tự gọi scorer khi đủ 30 episode pass validation.
- [x] Chạy official scorer theo metric cùng 30 scenario: hybrid `0.04653`; `pid_water` `0.05787`; `fixed_setpoint` `0.06708`; `pid` `0.07068`; `bang_bang` `0.24150`. Thấp hơn là tốt hơn; hybrid thấp hơn best reference `pid_water` 19.6% trên public set.
- [x] Tạo report và per-scenario metrics có thể tái tạo bằng `python research/controllers/analyze_hybrid_full_run.py`: `reports/controllers/hybrid-p4-v1.md`, `reports/controllers/hybrid-p4-v1-scenarios.csv`.
- [x] Kết quả run: status `completed`; validator `passed`; 30/30 summary, 0 thiếu, 0 duplicate, 0 lỗi validation; mỗi output CSV có 8.640 row, reward hữu hạn và tổng reward khớp summary; output `386,347,562` bytes.
- [x] Reproducibility/source checks: starter-kit HEAD `1fb75606d12e016463fbc63de704967c5b2bf9d5`, branch `codex/local-dev`; frozen manifest và measured P2 baseline returns hash khớp; source hashes trước/sau run pass, simulator không bị sửa.
- [x] Test: từ `starter-kit/`, `python -m pytest smart_buildings/baselines/hybrid_policy_test.py smart_buildings/baselines/policy_features_test.py -q` → 42 passed. Từ project root, `python -m pytest research/controllers/test_analyze_hybrid_full_run.py -q` → 5 passed. `py_compile` cho runner/evaluator/report/test pass với official Python 3.12.13.
- [x] Runtime/output: cumulative successful episode runtime `24,237.7s` (`6.73h`); 30 episode có median `813.7s`; lần resume cuối kéo dài `83.0 phút`. Hai attempt trước kết thúc trước summary (exit codes `1073807364`, `3221226091`), không được promote; runner resume và kết thúc với đủ 30/30.
- [x] **M4 acceptance gate đã đóng — PASS:** run `hybrid-m4-grouped-holdout-v1` dùng protocol đóng băng trước khi chạy. P4/P5/reference chạy đủ 54/54 episode × 8.640 bước. P4 mean `0.05663933` vs PID `0.06986153` trên 6 leave-building pairs (cải thiện `18.93%`), và `0.05655744` vs `0.06329480` trên 12 leave-weather pairs (cải thiện `10.64%`). P5 mean lần lượt `0.05326507` và `0.04844235`, thấp hơn P4 ở cả hai cohort. Chi tiết/hash/artifacts: `reports/controllers/hybrid-m4-grouped-holdout-v1.md`.
- **Rủi ro/giới hạn:** score tổng thể không đồng nghĩa thắng ở mọi building/climate; finalist binary vẫn có score `0.26866` ở `building_train_1/fairbanks_1`. Screening hai scenario chỉ dùng xếp hạng; quyết định cuối dựa trên 30 full-horizon scenario pairs. Transfer proxy không đủ để ước lượng generalization rộng.
- **Kết quả P5 và M4:** P5 giữ config `reheat_mode=binary` đã khóa; M4 cho thấy P4 vẫn đạt comparator gate trên cả hai nhóm holdout, còn P5 tốt hơn P4 về cohort mean. Không dùng kết quả M4 để retune.

## Phase 5 — Parameter Optimization

1. **Mục tiêu:** lựa chọn gains, deadbands, pressure/temperature reset, valve slopes và lịch bằng validation group-safe, có thể tái lập.
2. **Kiến thức nền:** search spaces, validation leakage, deterministic experiment tracking, multi-scenario objective.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P5.1 | Tách tunable parameters khỏi policy và đóng băng baseline, search ranges, folds, seed, metric. | `configs/controllers/hybrid-p5-v1.yaml`; `configs/validation_folds_v1.yaml` và hash sidecar. | P4 |
   | P5.2 | Chạy seeded one-factor search; screening đủ horizon rồi chạy finalists trên toàn bộ public pairs. | `research/controllers/tune_controller.py`; `trials.jsonl`, `trials.csv`, screen/finalist results. | P5.1 |
   | P5.3 | Ghi config, hashes, folds, steps, commands, runtime, score và per-scenario status. | `experiments/tuning/hybrid-p5-v1/manifest.json`, event log, run artifacts. | P5.2 |
   | P5.4 | Chọn theo official equal-weight metric, khóa config và chạy một generated-building/weather proxy độc lập. | `configs/controllers/hybrid-p5-v1-selected.yaml`; `reports/tuning/hybrid-p5-v1.md`; transfer result. | P5.2–P5.3 |

4. **Files cần đọc:** scorer, experiment manifest, policy parameters, split plan trong `experiment_strategy.md`.
5. **Files tạo/sửa:** `configs/controllers/hybrid-p5-v1.yaml`; `configs/controllers/hybrid-p5-v1-selected.yaml`; `configs/validation_folds_v1.yaml`; `research/controllers/prepare_validation_folds.py`; `research/controllers/tune_controller.py`; `research/controllers/test_tune_controller.py`; `experiments/tuning/hybrid-p5-v1/`; `reports/tuning/hybrid-p5-v1.md`; `.gitignore` giữ raw rollout trees ở local.
6. **Thực thi:** runner dùng seed `123`, 9 one-factor trials, 2 full-horizon screening pairs, tối đa 2 finalists trên toàn bộ 30 public pairs; official scorer và transfer stage lưu command/status/provenance cùng run artifacts.
7. **Output:** P5 chọn `trial-01-reheat_mode-binary`; official score `0.04311` trên 30 pairs so với P4 `0.04653414`; generated proxy `building_0500/minneapolis_1` đạt score `0.15956192` ở 8.640 bước.
8. **Kiểm tra đã chạy:** 4 test P5 mới; 42 test hybrid policy/features của starter kit; `py_compile` cho runner. Sau các thay đổi orchestration và chuẩn hóa path trên Windows, final workflow hoàn tất với 79/79 episode `validated`, mỗi episode 8.640 bước.
9. **Definition of Done P5:** search có seed và ledger; finalist so sánh trên đủ horizon với official scorer; cấu hình được khóa và có provenance; transfer proxy chạy sau khi khóa. Group score trên 30 public pairs chỉ là diagnostic, và một proxy không đóng M4 grouped-holdout gate.
10. **Dependencies:** P4 policy; P2 benchmark; split trong `experiment_strategy.md` đã freeze.
11. **Risks/common mistakes:** search quá rộng tiêu tốn CPU; tối ưu quá khớp một climate; so return giữa horizon khác; thay nhiều ý tưởng cùng lúc nên không biết nguyên nhân; dùng lại heldout quá nhiều.
12. **Effort:** High.

## Phase 6 — ML Dynamics Modeling

1. **Mục tiêu:** xác định liệu mô hình supervised dự đoán `Δ zone temperature` có đủ chính xác/transfer để hỗ trợ policy hoặc MPC.
2. **Kiến thức nền:** supervised regression, time-series leakage, multi-output/pooled model, RMSE/MAE và rollout drift.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P6.1 | **Hoàn tất.** Collector lưu transition, action, reward, schema và provenance; runner hỗ trợ resume/validate. | `research/model/collect_transitions.py`; manifest P6. | P3–P4 |
   | P6.2 | **Hoàn tất.** Thu 30/30 episode đủ 8.640 bước, gồm 15 P5 và 15 `pid_water`; không lỗi, action bounds được kiểm tra mỗi bước. | 259.200 transition; 13.953.600 zone-transition targets; coverage 6 building groups × 5 weather stations. | P6.1 |
   | P6.3 | **Hoàn tất.** So sánh persistence, Ridge và HistGradientBoosting; scaler/model chỉ fit trên fold train. | `research/model/train_dynamics.py`; `experiments/model/dynamics-p6-v1/validation_metrics.json`. | P6.2 |
   | P6.4 | **Hoàn tất; gate FAIL.** HGB thắng one-step nhưng không thắng persistence ở six-step rollout trên cả hai holdout folds. | `reports/model/dynamics_validation.md`; gate chi tiết trong `validation_metrics.json`. | P6.3 |

4. **Files cần đọc:** simulator state/action path, evaluator, feature extractor, `pyproject.toml` dependencies, validation split manifest.
5. **Files tạo/sửa:** `research/model/*`, `data/transitions/*` (nếu artifact policy cho phép), model registry tách khỏi submission code; không thêm Torch mặc định.
6. **Lệnh dự kiến:** `python research/model/collect_transitions.py --scenarios ...`; `python research/model/train_dynamics.py --model ridge --fold ...`; `python research/model/evaluate_dynamics.py --model ...`.
7. **Output:** dataset schema, coverage, model weights, held-out prediction report.
8. **Test plan:** transition alignment đúng bước; split groups disjoint; persistence baseline; model load/predict shape; unseen K/V và temperature units; rollout không NaN/Inf.
9. **Definition of Done:** model có held-out improvement so với persistence/linear baseline ở split cần thiết; sai số theo horizon được báo; nếu không đạt, ghi quyết định dừng và không kéo model vào policy.
10. **Dependencies:** P3.1–P3.4 và controller ổn định từ P4; search P5 không bắt buộc.
11. **Risks/common mistakes:** train/validation cùng trajectory; model học ID/normalization đặc thù building; offline action coverage kém; one-step RMSE thấp nhưng rollout drift lớn; dataset mất cân bằng; thêm deep learning không vì lợi ích.
12. **Effort:** High.

**Kết quả thực hiện:** P6 kết thúc với gate định trước không đạt. Free-rollout dùng future actions/weather/schedule đã quan sát và chỉ dự đoán đệ quy zone temperatures; vì vậy đây là gate thận trọng cho model, không phải phép đo MPC closed-loop. Không đưa learned dynamics vào controller.

## Phase 7 — MPC & Generalization

1. **Mục tiêu:** thử MPC trên mô hình chỉ khi P6 đạt gate; đánh giá chuyển giao đồng thời sang building mới và weather proxy chưa dùng.
2. **Kiến thức nền:** receding-horizon optimization, model error accumulation, runtime profiling, grouped OOD evaluation.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P7.1 | **Dừng theo gate.** MPC prototype/optimizer benchmark chỉ được chạy nếu P6 gate PASS. | Không tạo MPC candidate; ghi lý do và chỉ số trong `reports/generalization.md`. | P6.4 đạt gate |
   | P7.2 | **Dừng theo gate.** Không so sánh MPC khi model chưa đạt rollout gate; giữ nguyên grouped policy evidence M4/P5. | M4 full score cohorts và P6 failure table trong `reports/generalization.md`. | P5, P7.1 |
   | P7.3 | **Hoàn tất phân tích robustness hiện có.** Ghi scenario tails, generated holdout, topology/action shapes, và giới hạn P6 rollout. | `reports/generalization.md`. | P7.2 |
   | P7.4 | **STOP.** Không có bằng chứng để thêm GNN hoặc residual RL sau khi P6 gate fail. | Decision memo trong `reports/generalization.md`. | P7.2–P7.3 |

4. **Files cần đọc:** dynamics model, simulator constraints, benchmark, generated scenario assets, Kaggle runtime constraints.
5. **Files tạo/sửa:** `research/mpc/*`, generalization reports, generated scenarios tách khỏi official scenarios; chỉ policy submission được chọn mới được chép sang package submission.
6. **Lệnh dự kiến:** tạo building độc lập `python -m smart_buildings.run_floor_generator --start-seed 500 --count 5`; tạo scenarios bằng `run_scenario_generator.py --buildings ... --weathers ...`; sau đó đánh giá bằng `evaluate.py` và `score_leaderboard.py`.
7. **Output:** MPC trade-off report, runtime estimate, unseen-building/weather checks, decision record cho learned complexity.
8. **Test plan:** MPC action luôn trong spec; bounded optimizer; policy timestep runtime đo bằng full loop; generated building schemas được chấp nhận; score mọi scenario ở 8.640 bước; identity split không giao train.
9. **Definition of Done:** MPC chỉ giữ nếu cải thiện full-episode metric trên holdouts và vẫn trong runtime budget; nếu không, chọn hybrid đơn giản nhất đạt comparator. GNN/residual RL chỉ tiến khi có bằng chứng độc lập.
10. **Dependencies:** P5; P6 gate; EDA generator usage.
11. **Risks/common mistakes:** chi phí action search tăng mạnh khi V lớn; model exploitation; đánh giá trên Minneapolis nhưng gọi nó là hidden test đại diện; tune quá nhiều trên heldout; tạo building vượt compute budget.
12. **Effort:** High.

**Kết quả thực hiện:** P7 đóng bằng quyết định STOP có căn cứ: P5 vẫn là controller duy nhất được chọn. Không có MPC/GNN/residual-RL code được thêm vì điều kiện tiên quyết không đạt.

## Phase 8 — Kaggle Submission

1. **Mục tiêu:** đóng gói policy đã chốt vào Kaggle Notebook đúng code competition protocol, không phụ thuộc network và tái lập local evaluation.
2. **Kiến thức nền:** Kaggle Code Competition notebook workflow, packaging Python, reproducible outputs, resource limits.
3. **Task chính:**

   | ID | Công việc | Output / kiểm tra độc lập | Phụ thuộc |
   |---|---|---|---|
   | P8.1 | **Hoàn tất.** Xác minh competition nhận notebook policy, đọc action spec động và dùng inference server; không yêu cầu prediction CSV. | `reports/submission/interface.md`. | Rule page truy cập được |
   | P8.2 | **Hoàn tất.** Notebook tự chứa policy source đã khóa và chạy offline, không cài package hoặc gọi network. | `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb`. | P8.1, P7 |
   | P8.3 | **Hoàn tất local.** Compile 3 code cells; adapter pass 8 simulator cases với shape/bounds/finite checks. Kaggle inference server/hidden data chưa sẵn có local. | `reports/submission/notebook_validation.json`. | P8.2 |
   | P8.4 | **Hoàn tất.** Controller pass local scorer 30 × 8.640 bước, score 0.04311; tổng evaluator time local 6.09h. Người dùng nộp notebook P5 có source khớp locked policy; Kaggle ghi `Succeeded`, score 0.05893. | `reports/submission/kaggle_result.json`; `reports/submission/final_results.json`; `reports/submission/final.md`. | P8.3 |

4. **Files cần đọc:** Kaggle Rules/Code/Overview, starter-kit README, final policy, `evaluate.py`, scorer, environment lockfiles.
5. **Files tạo/sửa:** `kaggle_submission/` notebook và minimal policy package; `reports/submission/*`; không cần nhúng research datasets/output lớn nếu notebook không yêu cầu.
6. **Lệnh dự kiến:** local full evaluation/scorer như Phase 2; Kaggle notebook validation theo interface trực tiếp trên competition page. Upload/commit/submit chỉ thực hiện khi được yêu cầu cụ thể.
7. **Output:** notebook chạy không Internet, policy artifacts, local score, resource report, run instructions.
8. **Test plan:** unit/interface check; local 30-scenario end-to-end; Kaggle Notebook commit dry-run; xác nhận CPU/GPU notebook runtime ≤9 giờ, Internet disabled, output/submission interface đúng rule hiện hành.
9. **Definition of Done:** notebook pass protocol Kaggle, reproducible result tree, đủ 30 training scenario local, action spec động không hardcode, runtime có margin dưới giới hạn và limitations ghi rõ.
10. **Dependencies:** P2–P7 kết thúc; notebook interface Kaggle đã xác minh.
11. **Risks/common mistakes:** README local không phải notebook template; package import path khác Kaggle; runtime 9h bị vượt do full episodes/plots/video; vô tình cần Internet; nộp notebook sai output contract; dùng hidden leaderboard để tune.
12. **Effort:** Medium–High.

**Kết quả thực hiện:** local validation hoàn tất; submission người dùng nộp đã chạy thành công theo screenshot Kaggle, score hiển thị 0.05893. File notebook được cung cấp khớp chính xác hai source hash của policy P5. Không có Kaggle API logs hoặc per-scenario hidden-evaluation output để phân tích độc lập score.

## Task tiếp theo được đề xuất

**Không còn phase triển khai trong plan này:** Phases 1–8 đã đóng; P7 đóng bằng STOP theo gate và P8 có successful Kaggle result. Báo cáo tổng kết nằm ở `reports/full_implementation_report.md`. So sánh với PID trên cùng Kaggle evaluation sẽ là một experiment iteration mới, không phải phase còn thiếu trong plan hiện tại.
