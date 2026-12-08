# Kiểm toán repository — NeurIPS 2026 Smart Buildings

**Ngày kiểm toán:** 2026-11-20  
**Phạm vi:** chỉ đọc mã và cấu hình; không cài dependency, chạy baseline, huấn luyện, chạy thử simulator hoặc sửa source code.  
**Repository được kiểm toán:** [smart-buildings-2026/starter-kit](https://github.com/smart-buildings-2026/starter-kit), nhánh `main`, commit `1fb75606d12e016463fbc63de704967c5b2bf9d5` (commit message `Mix return air by airflow, not floor area (#3)`).

## Tình trạng workspace

`D:\Work\Machine learning` ban đầu trống và không phải Git checkout; tìm kiếm trong `D:\Work` cũng không thấy bản starter kit khác. Vì vậy, các phát hiện dưới đây đến từ bản clone chỉ đọc tại `D:\Temp\smart-buildings-starter-kit-audit-20261120`, không phải một bản source có sẵn trong workspace. Ba tài liệu kế hoạch được lưu tại `D:\Work\Machine learning\docs\`. Không có source code nào bị sửa.

Các link mã nguồn bên dưới trỏ đến repository chính thức. Repository Setup đã hoàn tất ngày 2026-11-21; checkout local được ghim vào đúng commit đã kiểm toán, thay vì giả định `main` mới nhất vẫn giữ nguyên.

## 1. Cấu trúc thực tế

```text
starter-kit/
├── README.md
├── pyproject.toml, environment.yml, uv.lock, Dockerfile
├── score_leaderboard.py
├── baseline_returns.json
├── check_scales.py
└── smart_buildings/
    ├── training_set.yaml
    ├── buildings/                 # 6 YAML tòa nhà dùng trong training set
    ├── weather/                   # 48 preset YAML + 6 CSV trạm thời tiết
    ├── training_scenarios/        # 30 cặp đã materialize thành config.gin/YAML + NPY
    ├── baselines/                 # 6 policy Python
    ├── evaluate.py
    ├── run_environment.py
    ├── run_floor_generator.py
    ├── run_scenario_generator.py
    └── smart_control/
        ├── environment/
        ├── reward/
        ├── simulator/
        ├── models/
        ├── proto/
        └── utils/
```

### Các đường dẫn đã kiểm tra

| Yêu cầu | Đường dẫn thực tế | Kết quả |
|---|---|---|
| README | [`README.md`](https://github.com/smart-buildings-2026/starter-kit/blob/main/README.md) | Có |
| Training manifest | [`smart_buildings/training_set.yaml`](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/training_set.yaml) | Có; đây là danh sách cặp, không phải cross product |
| Building definitions | [`smart_buildings/buildings/`](https://github.com/smart-buildings-2026/starter-kit/tree/main/smart_buildings/buildings) | Có; sáu YAML trong training set |
| Weather inputs | [`smart_buildings/weather/`](https://github.com/smart-buildings-2026/starter-kit/tree/main/smart_buildings/weather) | Có; preset YAML và CSV theo trạm |
| Materialized scenarios | [`smart_buildings/training_scenarios/`](https://github.com/smart-buildings-2026/starter-kit/tree/main/smart_buildings/training_scenarios) | Có; mỗi scenario có `config.gin`, `config.yaml`, `floor_plan.npy`, `zone_map.npy` |
| Environment inspector | [`smart_buildings/run_environment.py`](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/run_environment.py) | Có; in action spec và metadata, sau đó có thể chạy rollout ngắn |
| Evaluator | [`smart_buildings/evaluate.py`](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/evaluate.py) | Có; policy registry là `POLICY_MAP` |
| Baseline template | [`smart_buildings/baselines/transfer_policy.py`](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/baselines/transfer_policy.py) | Có; `TransferPolicy` trả action zero |
| Local scorer | [`score_leaderboard.py`](https://github.com/smart-buildings-2026/starter-kit/blob/main/score_leaderboard.py) | Có ở repository root |
| Reference returns | [`baseline_returns.json`](https://github.com/smart-buildings-2026/starter-kit/blob/main/baseline_returns.json) | Có ở repository root; dữ liệu 30 scenario, horizon 8.640 bước |

Các file bổ sung cần đọc để hiểu contract: `smart_buildings/smart_control/environment/hybrid_action_environment.py`, `environment/environment.py`, `utils/observation_normalizer.py`, `utils/bounded_action_normalizer.py`, `reward/setpoint_energy_carbon_regret.py`, các controller trong `baselines/`, và `training_scenarios/*/*/config.gin`.

`pyproject.toml` yêu cầu Python `>=3.12` và pin các dependency chính; `scikit-learn` được khai báo sẵn. PyTorch chỉ là optional extra `learned`; source nói baseline hiện tại không cần Torch. Chưa cài hoặc kiểm tra môi trường dependency trong lượt planning này.

## 2. Scenario và dữ liệu

### Training scenarios

`training_set.yaml` liệt kê **30 cặp**: sáu tòa nhà, mỗi tòa nhà đi cùng một strip ở từng trong năm trạm, không dùng lại cùng strip. Không phải phép nhân chéo 6 × 40. Các cặp đã có sẵn trong `training_scenarios/`:

| Building | Atlanta | Denver | Fairbanks | Phoenix | Singapore |
|---|---|---|---|---|---|
| `building_train_1` | `atlanta_2` | `denver_7` | `fairbanks_1` | `phoenix_5` | `singapore_8` |
| `building_train_2` | `atlanta_3` | `denver_8` | `fairbanks_2` | `phoenix_6` | `singapore_1` |
| `building_train_4` | `atlanta_5` | `denver_2` | `fairbanks_4` | `phoenix_8` | `singapore_3` |
| `building_train_5` | `atlanta_6` | `denver_3` | `fairbanks_5` | `phoenix_1` | `singapore_4` |
| `building_train_7` | `atlanta_8` | `denver_5` | `fairbanks_7` | `phoenix_3` | `singapore_6` |
| `building_train_8` | `atlanta_1` | `denver_6` | `fairbanks_8` | `phoenix_4` | `singapore_7` |

Mỗi episode là 30 ngày, timestep 5 phút, 8.640 bước. README xác nhận chấm điểm từ bước đầu tiên, không có warm-up. Các strip dựa trên thời tiết ghi nhận theo giờ năm 2023. `run_scenario_generator.py` mặc định tái tạo đúng manifest; khi chỉ định `--buildings` hoặc `--weathers`, generator tạo cross product.

### Building schema

Có sáu YAML: `building_train_1`, `_2`, `_4`, `_5`, `_7`, `_8`. Schema có `name`, `seed`, `floor_plan` (width, height, số tầng, kích thước phòng, hình dạng), `ahu` (số AHU tối thiểu, giới hạn zone/AHU), `simulation` (mốc bắt đầu, số ngày, occupants/zone), và `materials` (các thuộc tính nhiệt của vỏ/tường/khối nhiệt). Mỗi tòa nhà có cấu hình vật liệu riêng.

Từ danh sách phòng trong `config.gin` của scenario và công thức action trong code, số zone/AHU/action được xác định như sau. Số action là suy ra từ cấu hình (chưa chạy runtime inspector trong lượt kiểm toán này):

| Building | Zone/VAV `V` | AHU `K` | Discrete `K+1` | Continuous `3K+2+2V` |
|---|---:|---:|---:|---:|
| `building_train_1` | 39 | 4 | 5 | 92 |
| `building_train_2` | 85 | 9 | 10 | 199 |
| `building_train_4` | 54 | 6 | 7 | 128 |
| `building_train_5` | 79 | 8 | 9 | 184 |
| `building_train_7` | 36 | 4 | 5 | 86 |
| `building_train_8` | 30 | 3 | 4 | 71 |

Mỗi phòng được generator gắn một VAV. Số zone/AHU khác nhau đáng kể; code policy phải lấy mapping từ metadata, không suy ra index từ ID hoặc kích thước cố định.

### Weather schema

`smart_buildings/weather/` có 48 preset YAML (8 strip cho mỗi một trong sáu trạm) và sáu CSV trạm: Atlanta, Denver, Fairbanks, Minneapolis, Phoenix, Singapore. Preset YAML chứa `name`, `weather_csv`, `convection_coefficient`, `start_timestamp`; CSV chứa trường thời gian và thời tiết gồm `Time`, `StationName`, `Location`, `TempC`, `DewPointC`, `WindspeedKmph`, `Humidity`, `TempF` (cột index không tên đứng đầu trong file đã kiểm tra). Training manifest chỉ dùng năm trạm Atlanta, Denver, Fairbanks, Phoenix, Singapore; Minneapolis có trong generator input nhưng không có scenario training được ship.

Các weather strip có tên `<station>_<n>`. Không được dùng strip/station name làm tín hiệu policy; policy nhận thời tiết hiện tại qua observation, không nhận nhãn climate.

## 3. Observation và normalization

Observation là `float32` một chiều và thay đổi chiều theo scenario. Docstring trong `transfer_policy.py` ghi 352 cho `building_train_1` và 271 cho `building_train_8`; lượt runtime P1.2 tại commit đã pin đo được 283 trường cho `building_train_8 / atlanta_1`. Vì vậy giá trị 271 trong docstring không khớp runtime hiện tại; `building_train_1` chưa được chạy lại trong P1.2. Dùng `observation_field_names` runtime làm nguồn sự thật và không hardcode chiều observation.

Các nhóm trường trong `environment.py` và metadata:

- Mỗi VAV/zone: nhiệt độ không khí, heating/cooling setpoint hiện hành, vị trí damper, vị trí reheat valve và airflow setpoint/telemetry.
- Mỗi AHU: nhiệt độ cấp và setpoint, static pressure và setpoint, airflow/flow setpoint, outside-air measurement, recirculation, cooling-request count, run status.
- Hot-water system: nhiệt độ nước/setpoint và pressure-related fields tương ứng với thiết bị.
- Cấp building: occupancy đã chuẩn hóa, cờ comfort mode hiện tại/sắp tới, outside-air temperature, và đặc trưng thời gian.
- Thời gian: feature tuần hoàn `hod_*` và `dow_*` (sin/cos theo các chu kỳ); không đưa tháng hoặc station ID vào policy.

`StandardScoreObservationNormalizer` chuẩn hóa measurement theo `(x - sample_mean) / sqrt(sample_variance)` bằng cấu hình của measurement. Measurement không có hằng số được giữ identity qua mean 0, variance 1. Các feature occupancy và thời gian có xử lý riêng trong environment; evaluator đặt occupancy normalization constant thành 125. Metadata cung cấp `observation_field_names` và `observation_normalization_metadata`, nên policy nên ánh xạ theo tên trường và chỉ denormalize khi logic cần đơn vị vật lý.

`create_building_meta_data()` trong `evaluate.py` còn cung cấp action index map, `ahu_zone_assignments`, `zone_temp_indices`, `floor_plan`, `zone_map`, số tầng, lịch comfort/eco, timezone/holidays, cùng normalization metadata. Policy có thể thích nghi theo cấu trúc nhưng metadata **không** cung cấp building ID hay weather label cho policy.

## 4. Action spec, layout và giới hạn

Policy phải có constructor tương thích `Policy(building_meta_data, action_spec)` và `get_action(obs)`, trả dict gồm:

- `discrete_action`: `int32`, shape `(K + 1,)`, mỗi giá trị thuộc `{0, 1}`. Có một run command cho mỗi AHU và một cho hot-water pump/system.
- `continuous_action`: `float32`, shape `(3K + 2 + 2V,)`, mỗi giá trị trong `[-1, 1]`. Có ba setpoint/AHU, hai giá trị cho hot-water system và hai setpoint/VAV.

Trong `config.gin` hiện tại, các nhóm continuous là AHU supply-air temperature, static pressure, recirculation; hot-water temperature và differential pressure; VAV damper và reheat. AHU actions được interleave theo từng unit trong `device_action_tuples`; water actions tiếp sau, zone actions sau đó. Không coi vector là các block cố định: phải dùng `temp_indices`, `pressure_indices`, `recirculation_indices`, `water_indices`, `zone_action_indices`, `ahu_zone_assignments` và `action_spec`.

Action normalizer ánh xạ tuyến tính từ `[-1, 1]` sang native range. Các range trong scenario config đã kiểm tra gồm supply-air temperature 285–305 K, hot-water temperature 310–350 K, static pressure 0–2.000 Pa, differential pressure 0–20 bar theo thuộc tính pump của simulator, và các vị trí 0–1. `action_normalization_metadata`/normalizer runtime là nguồn chính xác cho policy. Hành động ngoài normalized bounds bị từ chối; không dựa vào việc environment sẽ tự clip mọi đầu ra.

Simulator áp dụng các ràng buộc khi AHU đang chạy: damper tối thiểu 10%, static pressure tối thiểu 200 Pa, recirculation tối đa 70%. Action zero có nghĩa là **điểm giữa range**, không phải off (ví dụ percentage 50%, pressure midpoint). Discrete zero mới có nghĩa là off. AHU chỉ làm mát; heating do VAV reheat coils từ hot-water loop. Supply-air temperature có thể không còn tác dụng khi mixed air đã lạnh hơn setpoint; ở thời tiết rất lạnh, water temperature và zone reheat là các actuator quan trọng hơn.

## 5. Reward và leaderboard metric

Reward function thực tế là `SetpointEnergyCarbonRegretFunction` trong `smart_control/reward/setpoint_energy_carbon_regret.py`, cấu hình trọng số 0.6 productivity/comfort, 0.2 energy cost, 0.2 carbon. Với trọng số mặc định có tổng bằng 1:

```text
r_t = 0.6 * normalized_productivity_regret
      - 0.2 * normalized_energy_cost
      - 0.2 * normalized_carbon_emission
```

Productivity được tính theo occupancy của zone và comfort band; penalty theo độ lệch có đoạn tuyến tính đến `productivity_deviation_ref` (5 K trong cấu hình đã kiểm tra), sau đó tăng quadratic và không bị chặn. Hai thành phần energy/carbon được chuẩn hóa bằng maximum-rate denominators nhưng tiêu thụ thực không bị clip ở denominator. Vì thế reward có thể âm dưới -1; reward không dương.

`score_leaderboard.py` tính mean absolute error của mean per-step reward theo từng scenario đối với target 0; tương đương trung bình `abs(total_reward / 8640)` trên các scenario hợp lệ. Thấp hơn là tốt hơn. Mỗi cặp (building, weather) được cân bằng như nhau; grouping theo climate/building chỉ là diagnostics. Scorer từ chối so sánh kết quả ngắn hơn 8.640 bước với file baseline chuẩn, vì episode ngắn cho return ít âm hơn.

`baseline_returns.json` chứa return tham chiếu của bốn baseline trên 30 training scenarios, horizon 8.640. Các baseline **không** tham gia công thức metric. `all_off` chạy được nhưng bị loại khỏi tập reference. Không chạy lại baseline hay tính điểm benchmark trong lượt kiểm toán này; không có score nào được tạo ra ở đây.

## 6. Baseline controllers

Registry hiện hành là `POLICY_MAP` trong `evaluate.py`:

| Key | Cách hoạt động theo source |
|---|---|
| `transfer` | Template `TransferPolicy`; trả zero liên tục và zero discrete ở mọi bước. Hợp lệ về shape nhưng zero continuous là midpoint, không phải “tắt”. |
| `bang_bang` | Dựa nhiệt độ trung bình zone cho từng AHU, chọn comfort/eco band theo lịch; bật/tắt AHU theo trạng thái band, dùng effort/setpoint cực trị và cấp action chung xuống zone. |
| `fixed_setpoint` | Kế thừa PID nhưng giữ comfort band cả ngày, không dùng setback eco. |
| `pid` | Điều khiển phân tán theo AHU với PID trên nhiệt độ trung bình; pressure/fan effort thay đổi theo mức sai lệch; damper theo sai lệch từng zone, reheat binary và water system bật theo nhu cầu. |
| `pid_water` | `PIDWaterResetPolicy` trong `pid_plus.py`: PID với economizer/reheat modulating và hot-water reset theo shortfall cùng mức bão hòa của AHU. Không phải policy ML. |
| `all_off` | Tắt thiết bị và đặt các giá trị continuous về phía thấp; dùng như tham chiếu “không điều hòa”, không nằm trong bốn baseline của scorer. |

Tập được scorer dùng là `bang_bang`, `fixed_setpoint`, `pid`, `pid_water`. README và docstring cảnh báo `bang_bang` yếu trong một số cold climates, `fixed_setpoint` có thể yếu trong hot climates; đây là các failure mode để kiểm chứng từ component logs chứ không phải score mới được đo trong lượt này.

## 7. Evaluation pipeline

1. `evaluate.py` tìm các `config.gin` có sẵn, hoặc có thể materialize scenario từ building/weather đầu vào.
2. Nạp `HybridActionEnvironment`, lấy `action_spec`, `field_names`, normalization constants và mapping AHU–zone.
3. Khởi tạo class trong `POLICY_MAP` qua metadata/action spec.
4. Mỗi bước gọi `get_action(obs)`; evaluator ép dtype về `float32`/`int32` và kiểm tra shape. Environment chuyển normalized action sang native units và áp dụng ràng buộc simulator.
5. `SimulationTracker` ghi reward, occupancy, nhiệt độ zone và AHU telemetry. `evaluate.py` xuất theo scenario/policy `summary.json`, `timeseries.csv`, `reward_components.csv`, `ahu_log.csv` và charts. Video là tùy chọn.
6. `score_leaderboard.py` đọc `summary.json`, kiểm tra số bước, đối chiếu các cặp baseline key và tính metric. Dùng `--expect 30` để nhận cảnh báo khi chưa đủ scenario.

Các lệnh chính theo README:

```bash
python -m smart_buildings.run_environment --building building_train_1 --weather fairbanks_1
python -m smart_buildings.evaluate --policies transfer
python -m smart_buildings.evaluate --policies pid pid_water --buildings building_train_1 --weathers fairbanks_1
python score_leaderboard.py smart_buildings/results --policy transfer --expect 30
```

`--steps 288` phù hợp smoke test một ngày, không phải kết quả so sánh. Mặc định 8.640 bước mới khớp file reference.

## 8. Submission requirements

Theo [Kaggle competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview), submission phải qua Kaggle Notebook; giới hạn runtime là CPU Notebook ≤9 giờ hoặc GPU Notebook ≤9 giờ; Internet bị tắt khi chạy. External data miễn phí/công khai, kể cả pretrained model, được phép theo phần Code Requirements của overview. Starter kit quy định interface policy local nhưng không chứa `.ipynb` submission template.

Competition overview mô tả evaluation trên các building/weather scenario chưa thấy; README starter kit nêu evaluation dùng held-out buildings và weather strips chưa ship. Hướng dẫn transfer trong `transfer_policy.py` nói policy không nhận building ID, weather label, tháng hoặc station name; policy phải dựa vào metadata cấu trúc và sensor/time observation. Không được khai thác hidden-test identity/labels.

**Chưa xác minh được:** trang Rules/Code của Kaggle không trả nội dung đọc được qua web ở lượt kiểm toán; vì vậy exact notebook input/output contract và quy trình commit/submit vẫn cần đối chiếu trực tiếp trên Kaggle trước Phase 8. Không có notebook mẫu ở starter-kit checkout.

## 9. Phát hiện đã xác minh và điểm cần giữ mở

| Mục | Trạng thái | Ghi chú |
|---|---|---|
| Cấu trúc, manifest, số scenario | Đã xác minh tĩnh trên commit ghi ở đầu tài liệu | 6 building, 5 station labels, 30 cặp |
| Số zone/AHU và action shapes | Đã suy ra từ config materialized và công thức của evaluator | Cần xác nhận runtime với `run_environment.py` trong P1.2 |
| Observation length | Đã xác nhận từ docstring policy cho building 1 và 8 | Các building khác chưa lấy runtime output |
| Field names và normalization path | Đã đọc source environment/normalizer/config | Feature map cụ thể nên được sinh từ metadata runtime |
| Reward/scorer | Đã đọc implementation và `score_leaderboard.py` | Chưa chạy score hoặc baseline |
| Kaggle notebook limits và metric | Đã đọc competition overview | Rules tab và notebook I/O template chưa đọc được |
| Local working repository | Ban đầu chưa có checkout | Audit ngày 2026-11-20 dùng clone tạm ở `D:\Temp`; checkout workspace được thiết lập riêng ngày 2026-11-21 như ghi bên dưới |
| Dữ liệu hidden evaluation | Không truy cập và không dùng | Không có kết quả Kaggle hidden set nào trong tài liệu này |

### Bất định cần quản lý

1. Kaggle overview hiện mô tả unseen weather stations, trong khi bộ generator local có sáu trạm nguồn (một trạm Minneapolis chưa được dùng trong training manifest) và README nói weather strips held out. Phân phối chính xác giữa “trạm chưa thấy” và “strip mới từ trạm” cần xác nhận trong tab Rules/Code; kế hoạch dùng Minneapolis như một public proxy, không gọi đó là bản sao hoàn hảo hidden test.
2. Các shape action đã suy ra bằng cấu hình; chưa chạy `run_environment.py` để đối chiếu action spec/runtime metadata của cả sáu tòa nhà.
3. Tại thời điểm kiểm toán chưa có local starter-kit checkout trong workspace. Việc này đã được xử lý trong Repository Setup ngày 2026-11-21; xem trạng thái checkout bên dưới.
4. Các giới hạn Notebook có thể thay đổi theo rule update; xác minh lại trước khi nộp.

## Repository Setup đã hoàn tất (2026-11-21)

- Checkout: `D:\Work\Machine learning\starter-kit`.
- Remote `origin`: `https://github.com/smart-buildings-2026/starter-kit.git`.
- Branch: `codex/local-dev`.
- HEAD: `1fb75606d12e016463fbc63de704967c5b2bf9d5`; working tree của checkout sạch.
- Đã xác nhận các file: `README.md`, `smart_buildings/training_set.yaml`, `smart_buildings/run_environment.py`, `smart_buildings/evaluate.py`, `smart_buildings/baselines/transfer_policy.py`, `score_leaderboard.py`, `baseline_returns.json`; các thư mục `smart_buildings/buildings/`, `smart_buildings/weather/`, `smart_buildings/training_scenarios/` cũng tồn tại.
- Checkout vẫn là repo riêng lồng trong workspace. Script dùng đường dẫn tương đối tới thư mục con `starter-kit/`; không có simulator source nào bị sửa và không có push nào lên upstream.

## Nguồn

- [Kaggle competition overview](https://www.kaggle.com/competitions/neurips-2026-smart-buildings/overview)
- [Official starter-kit README](https://github.com/smart-buildings-2026/starter-kit/blob/main/README.md)
- [Official `evaluate.py`](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/evaluate.py)
- [Official policy interface and caveats](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/baselines/transfer_policy.py)
- [Official reward implementation](https://github.com/smart-buildings-2026/starter-kit/blob/main/smart_buildings/smart_control/reward/setpoint_energy_carbon_regret.py)
- [Official leaderboard scorer](https://github.com/smart-buildings-2026/starter-kit/blob/main/score_leaderboard.py)
