# P1.1 — Reproducible Data Inventory

Inventory đọc checkout chính thức tại thư mục con starter-kit/. Script không
khởi tạo simulator, không chạy episode/benchmark và không ghi vào source tree
của starter kit.

## Chạy inventory

Từ workspace root:

~~~powershell
python research/eda/inspect_data.py
~~~

Mặc định JSON được ghi tại reports/eda/data_inventory.json. Script xác định
workspace từ vị trí file nên không phụ thuộc current working directory. Có thể
truyền đường dẫn rõ ràng:

~~~powershell
python research/eda/inspect_data.py --starter-kit-root "D:\Work\Machine learning\starter-kit" --output "D:\Work\Machine learning\reports\eda\data_inventory.json"
~~~

Script từ chối đường dẫn output nằm bên trong starter-kit/. JSON không chứa
timestamp tạo file, có Git provenance nếu lấy được và được sắp xếp ổn định để
các lần chạy trên cùng checkout cho cùng nội dung.

Mã thoát là 0 khi inventory không có issue; nếu phát hiện thiếu file, schema,
mapping hoặc cell dữ liệu, script vẫn ghi JSON nhưng trả mã 1 để báo cần xem
mục issues/data_gaps.

## Kiểm thử

Chạy riêng test của P1.1 từ workspace root:

~~~powershell
python -m pytest tests/eda/test_inspect_data.py -q
~~~

Script dùng PyYAML (đã khai báo trong starter kit); kiểm thử cần pytest.
Inventory lưu danh sách cặp trong training_set.yaml, các field YAML đã phát
hiện, header/thống kê thiếu dữ liệu của weather CSV, số tầng/số AHU trong
building YAML và ánh xạ room-to-AHU lấy từ config.gin của scenario. Theo
evaluate.py của starter kit, mỗi room được ánh xạ tới một VAV nên các room ID
trong danh sách này là zone ID cho mục đích topology.

Lượt chạy P1.1 dùng Python 3.10.11, PyYAML 6.0.3 và pytest 8.4.2. Python 3.12
có trên máy nhưng chưa có PyYAML/pytest hoặc virtualenv phù hợp; không cài thêm
dependency. Script inventory không import simulator. pyproject.toml của
starter kit yêu cầu Python >=3.12 cho môi trường chạy project chính thức; lượt
này không xác minh môi trường simulator đó.

Script kiểm tra config.gin, config.yaml, floor_plan.npy và zone_map.npy có mặt
cho từng cặp trong manifest. Nó không giải mã nội dung binary của hai file
NPY. Runtime observation fields và action_spec được kiểm chứng và xuất riêng
trong phần P1.2 bên dưới.

# P1.2 — Runtime Interface Inventory

`inspect_interface.py` dùng inventory P1.1 để chọn động building có ít zone
nhất và nhiều zone nhất trong training set. Với mỗi building, script chọn cặp
scenario đầu tiên theo thứ tự trong `training_set.yaml`, tải environment, lấy
metadata qua `create_building_meta_data()` và chạy smoke test 10 bước theo helper
của `run_environment.py`. Các giá trị observation/action được đọc từ runtime;
không có building ID hoặc kích thước vector hardcode.

## Chạy lại

Từ workspace root trong PowerShell, đặt môi trường uv bên ngoài workspace để
không tạo file môi trường trong starter-kit; `--frozen` giữ nguyên `uv.lock`:

~~~powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:TEMP 'smart-buildings-eda-env'
uv sync --project starter-kit --python 3.12 --frozen --no-install-project
uv run --project starter-kit --python 3.12 --frozen --no-sync python research/eda/inspect_interface.py
~~~

Mặc định script đọc `reports/eda/data_inventory.json` và ghi
`reports/eda/interface_inventory.json`. Có thể dùng `--steps 0` để chỉ lấy
metadata, hoặc truyền `--inventory`, `--starter-kit-root`, `--output` để đổi
đường dẫn. Output bị từ chối nếu nằm trong starter-kit/. JSON không có thời
gian chạy; hai lần chạy cùng code, dữ liệu và runtime phải cho cùng kết quả.

Script chuyển working directory sang starter-kit vì config.gin dùng các đường
dẫn tương đối theo repo. Trước khi reset/smoke-step, script đặt
`env.metrics_path = None`, sau đó so sánh Git status trước và sau để xác nhận
source tree không thay đổi. Không dùng trực tiếp CLI smoke-test nguyên bản cho
lượt kiểm tra này: ở commit đang pin, CLI gán `_metrics_path`, còn Environment
đọc `metrics_path`; helper trong script tắt đúng thuộc tính runtime trước khi
chạy smoke test.

## Kết quả P1.2

| Chọn từ inventory | Building / weather | Floors | AHU (K) | Zone (V) | Observation | Discrete action | Continuous action | Contract |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Ít zone nhất | `building_train_8 / atlanta_1` | 2 | 3 | 30 | `(283,)`, `float32` | `(4,)` | `(71,)` | Pass |
| Nhiều zone nhất | `building_train_2 / atlanta_3` | 2 | 9 | 85 | `(703,)`, `float32` | `(10,)` | `(199,)` | Pass |

Hai action spec đều có `continuous_action` dạng Box `float32` trong `[-1, 1]`
và `discrete_action` dạng Box `int32` trong `[0, 1]`. Native action ranges,
observation normalization metadata, tên từng trường observation, action index
layout và map AHU–zone đầy đủ nằm trong JSON inventory. Shape được kiểm tra từ
runtime: `K + 1` cho discrete và `3K + 2 + 2V` cho continuous. Hai smoke test
10 bước hoàn tất; đây không phải benchmark và không tạo score.

Runtime này chỉ khảo sát hai building biên để kiểm tra interface. P1.3 đã bổ
sung phân tích tĩnh floor plan/zone map, topology, lịch và weather của các
scenario trong training manifest.

## Kiểm thử inventory

Chạy test của P1.1 và P1.2 từ workspace root:

~~~powershell
python -B -m pytest tests/eda/test_inspect_interface.py tests/eda/test_inspect_data.py -q
~~~

# P1.3 — Building, topology, materials, schedule và weather EDA

## Chạy lại biểu đồ

Từ workspace root:

~~~powershell
python -B research/eda/plot_distributions.py
~~~

Runtime cần NumPy, pandas, Matplotlib và PyYAML; test cần pytest. Môi trường
đã kiểm chứng: Python 3.10.11, NumPy 2.2.6, pandas 2.3.3, Matplotlib 3.10.8,
PyYAML 6.0.3 và pytest 8.4.2.

Mặc định script đọc manifest tại `starter-kit/smart_buildings/training_set.yaml`,
đối chiếu các cặp với `reports/eda/data_inventory.json`, rồi ghi PNG và SVG vào
`reports/eda/figures/`. Có thể truyền `--starter-kit-root`, `--inventory` và
`--output-dir`; script từ chối ghi output vào trong checkout starter-kit. Script
không import simulator, không chạy episode và chỉ đọc các file source.

Output gồm `inventory_counts`, `building_maps`, `zones_per_ahu`, `floor_area`,
`material_profiles`, `weather_windows` và `setpoint_envelopes` ở cả PNG và SVG.
Mỗi figure có title, đơn vị hoặc ghi chú về đơn vị, và nguồn file.

## Cách trích dữ liệu và giới hạn

- Số building/weather strip/scenario lấy từ manifest thực tế; số weather CSV là
  số file được các scenario trong manifest tham chiếu. Không tạo cross product.
- Hai map NPY được đọc bằng `allow_pickle=False`; script xác nhận category code,
  shape và tính nhất quán giữa các weather scenario cùng building. Theo
  `floor_generator.py`, mã 0/1/2 lần lượt là interior/wall/exterior; trên zone
  map, mã 1 gồm cả cửa để chặn kết nối giữa các zone.
- Floor count và kích thước grid lấy từ building YAML/inventory. Các tầng được
  xếp trong cùng map và không có floor ID riêng cho từng cell. Modeled interior
  area tính bằng `count(zone_map == 0) × (control_volume_cm / 100)²`; giá trị này
  loại wall/door barrier cells, không phải gross floor area.
- Zone/AHU bars dùng room-to-AHU mapping trong inventory P1.1. Material cells
  ghi giá trị YAML gốc; màu chỉ thể hiện min–max tương đối theo từng field vì
  property khác nhau về unit. Không gán một unit chung cho heatmap.
- Weather figure dùng từng cửa sổ `[start, end)` và số ngày từ scenario
  `config.yaml`. Timestamp diễn giải theo UTC như `ReplayWeatherController`;
  `TempC` được dùng khi có, nếu chỉ có `TempF` thì đổi sang °C. `Humidity` là
  relative humidity theo phần trăm. Các điểm là dữ liệu CSV hourly, không phải
  bước mô phỏng 5 phút.
- Setpoint figure lấy cấu hình comfort/eco và timezone từ scenario YAML, đổi K
  sang °C. Đây là setpoint đã cấu hình, không phải setpoint runtime đã đo.

Với starter-kit đang pin, manifest có 6 building, 30 weather strips, 5 CSV
weather input và 30 scenario. Mỗi scenario có cửa sổ 720 dòng hourly. Hai map
được xác nhận giống nhau giữa các weather scenario thuộc cùng building. Bộ
setpoint config giống nhau trong 30 scenario hiện có.

## Kiểm thử P1.3

Chạy toàn bộ kiểm thử EDA từ workspace root:

~~~powershell
python -B -m pytest tests/eda -q
~~~

Test P1.3 dùng manifest, inventory, YAML, CSV và NPY thực tế trong workspace;
kiểm tra count, topology/area, weather windows, đủ file PNG/SVG và giới hạn
output path. Lượt hoàn tất P1.3: 17 tests passed.
